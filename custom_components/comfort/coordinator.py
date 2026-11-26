from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.util import dt as dt_util
from homeassistant.util import slugify
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from .const import (
    CONF_AREA_ID,
    CONF_OUTDOOR_HUMIDITY_SENSOR,
    CONF_OUTDOOR_TEMPERATURE_SENSOR,
    CONF_CO2_SENSOR,
    CONF_COOLING_SENSOR,
    CONF_DEHUMIDIFICATION_SENSOR,
    CONF_HEATING_SENSOR,
    CONF_HUMIDITY_SENSOR,
    CONF_INTERNAL,
    CONF_INTERNAL_AREAS,
    CONF_OVERRIDES,
    CONF_OUTDOOR,
    CONF_OUTDOOR_WEATHER_ENTITY,
    CONF_PRESENCE_SENSOR,
    CONF_TEMPERATURE_SENSOR,
    CONF_THRESHOLDS,
    CONF_TREND_WINDOWS,
    CONF_WINDOW_SENSOR,
    DEFAULT_THRESHOLDS,
    DEFAULT_TREND_WINDOWS,
    DEFAULT_WEATHER_ENTITY,
    DOMAIN,
)
from .helpers import async_get_target_areas, validate_outdoor_sensors
from .engine import (
    AreaAlerts,
    AreaAdvice,
    Level,
    MoldRisk,
    Ventilation,
    WindowAdvice,
    evaluate,
    EngineState,
    ScoreLevel,
    ExpectedInputs,
    OutdoorConditions,
    AreaEvaluation,
    PillarResult,
    SafetyResult,
)
from .engine.adapter import (
    build_snapshot,
    build_config,
    parse_float,
    parse_hvac_sensor_state,
)

_LOGGER = logging.getLogger(__name__)
TREND_SAMPLE_INTERVAL = timedelta(seconds=60)


@dataclass
class AreaComfortData:
    area_id: str
    area_name: str
    area_slug: str
    outdoor_temperature_entity_id: str | None = None
    outdoor_humidity_entity_id: str | None = None
    temperature_entity_id: str | None = None
    humidity_entity_id: str | None = None
    co2_sensor_entity_id: str | None = None
    presence_sensor_entity_id: str | None = None
    window_sensor_entity_id: str | None = None
    heating_sensor_entity_id: str | None = None
    cooling_sensor_entity_id: str | None = None
    dehumidification_sensor_entity_id: str | None = None
    temperature: float | None = None
    temperature_delta: float | None = None
    temperature_status: str = "unknown"
    humidity: float | None = None
    outdoor_temperature: float | None = None
    outdoor_humidity: float | None = None
    humidity_absolute: float | None = None
    humidity_absolute_delta: float | None = None
    humidity_status: str = "unknown"
    dew_point: float | None = None
    co2_ppm: float | None = None
    measurement_changes: dict[str, float | None] = field(default_factory=dict)
    measurement_trends: dict[str, float | None] = field(default_factory=dict)
    co2_status: str = "unknown"
    presence_detected: bool | None = None
    window_open: bool | None = None
    heating_on: bool | None = None
    cooling_on: bool | None = None
    dehumidification_on: bool | None = None
    ventilation_advice: str = "unknown"
    mold_risk: str = "low"
    alerts: AreaAlerts = field(
        default_factory=lambda: AreaAlerts(
            temperature=Level.OK,
            humidity=Level.OK,
            mold_risk=MoldRisk.OK,
            ventilation=Ventilation.OK,
        )
    )
    advice: AreaAdvice = field(
        default_factory=lambda: AreaAdvice(window_advice=WindowAdvice.OK)
    )
    evaluation: AreaEvaluation | None = None
    score: int | None = None
    level: str | None = None
    confidence: float | None = None
    suggested_action: str | None = None
    issues: list[str] = field(default_factory=list)
    thermal: PillarResult | None = None
    humidity_pillar: PillarResult | None = None
    air_quality: PillarResult | None = None
    safety: SafetyResult | None = None


class ComfortDataUpdateCoordinator(DataUpdateCoordinator[dict[str, AreaComfortData]]):
    """Centralized coordinator for comfort calculations across all areas.

    ``config`` is the merged view of ``config_entry.data`` (structural
    configuration) and ``config_entry.options`` (thresholds/overrides).
    """

    def __init__(
        self, hass: HomeAssistant, config: dict, storage_key: str = "comfort"
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(seconds=60),
        )
        self.config = dict(config)
        outdoor_conf = self.config.get(CONF_OUTDOOR, {})
        self._outdoor_temperature_sensor, self._outdoor_humidity_sensor = (
            validate_outdoor_sensors(outdoor_conf)
        )
        self._weather_entity = outdoor_conf.get(
            CONF_OUTDOOR_WEATHER_ENTITY, DEFAULT_WEATHER_ENTITY
        )
        self._unsub_trackers: list = []
        self._areas_data: dict[str, AreaComfortData] = {}
        self._engine_states: dict[str, EngineState] = {}
        self._measurement_history: dict[
            str, dict[str, list[tuple[datetime, float]]]
        ] = {}
        self._history_store: Store[dict[str, Any]] = Store(
            hass, 1, f"{DOMAIN}_{storage_key}_history"
        )
        self.trend_windows: tuple[int, ...] = ()
        self.set_trend_windows(self.config)

    def set_trend_windows(self, config: dict) -> None:
        """Apply configured trend windows, clearing samples if they changed."""
        windows = tuple(
            int(window)
            for window in config.get(CONF_TREND_WINDOWS, DEFAULT_TREND_WINDOWS)
        )
        if len(windows) != 3 or not windows[0] < windows[1] < windows[2]:
            windows = DEFAULT_TREND_WINDOWS
        if windows != self.trend_windows:
            self._measurement_history.clear()
            self.trend_windows = windows

    def _update_measurement_trends(
        self,
        area_data: AreaComfortData,
        measured_at: datetime,
        values: dict[str, float | None],
    ) -> None:
        """Track a short in-memory history and calculate configured window deltas."""
        area_history = self._measurement_history.setdefault(area_data.area_id, {})
        retention = timedelta(minutes=max(self.trend_windows)) + (
            TREND_SAMPLE_INTERVAL * 2
        )
        retention_cutoff = measured_at - retention
        area_data.measurement_changes = {}
        area_data.measurement_trends = {}

        for metric, value in values.items():
            history = area_history.setdefault(metric, [])
            history[:] = [
                (at, sample) for at, sample in history if at >= retention_cutoff
            ]
            if value is None:
                for window in self.trend_windows:
                    suffix = f"{metric}_{window}m"
                    area_data.measurement_changes[suffix] = None
                    area_data.measurement_trends[suffix] = None
                continue

            for window in self.trend_windows:
                suffix = f"{metric}_{window}m"
                cutoff = measured_at - timedelta(minutes=window)
                reference = next(
                    ((at, sample) for at, sample in reversed(history) if at <= cutoff),
                    None,
                )
                if reference is None:
                    area_data.measurement_changes[suffix] = None
                    area_data.measurement_trends[suffix] = None
                    continue
                elapsed_minutes = (measured_at - reference[0]).total_seconds() / 60
                change = value - reference[1]
                area_data.measurement_changes[suffix] = round(change, 2)
                area_data.measurement_trends[suffix] = (
                    round(change / elapsed_minutes, 4) if elapsed_minutes else None
                )
            if not history or history[-1][0] < measured_at:
                history.append((measured_at, value))

    async def async_setup(self) -> None:
        """Initialize areas and set up state change listeners."""
        await self._async_restore_history()
        await self._async_update_areas()
        self._setup_listeners()
        # Route the initial computation through the standard refresh
        # path so the base class assigns data and notifies listeners.
        await self.async_refresh()

    async def _async_restore_history(self) -> None:
        """Restore measurement samples and accumulated engine state."""
        saved = await self._history_store.async_load()
        if not isinstance(saved, dict):
            return
        now = dt_util.utcnow()
        cutoff = now - timedelta(minutes=max(self.trend_windows) + 2)
        for area_id, metrics in saved.get("measurements", {}).items():
            if not isinstance(metrics, dict):
                continue
            restored = {}
            for metric, samples in metrics.items():
                valid = []
                for sample in samples if isinstance(samples, list) else []:
                    try:
                        at = dt_util.parse_datetime(sample[0])
                        value = float(sample[1])
                    except (TypeError, ValueError, IndexError):
                        continue
                    if at is not None and cutoff <= at <= now:
                        valid.append((at, value))
                if valid:
                    restored[metric] = sorted(valid, key=lambda item: item[0])
            if restored:
                self._measurement_history[area_id] = restored
        for area_id, raw in saved.get("engine", {}).items():
            if not isinstance(raw, dict):
                continue
            try:
                self._engine_states[area_id] = EngineState(
                    mold_exposure=float(raw.get("mold_exposure", 0)),
                    mold_risk=(
                        MoldRisk(raw["mold_risk"]) if raw.get("mold_risk") else None
                    ),
                    co2_ema=raw.get("co2_ema"),
                    smoothed_score=raw.get("smoothed_score"),
                    level=ScoreLevel(raw["level"]) if raw.get("level") else None,
                    last_evaluated_at=(
                        dt_util.parse_datetime(raw["last_evaluated_at"])
                        if raw.get("last_evaluated_at")
                        else None
                    ),
                )
            except (TypeError, ValueError):
                continue

    def _async_save_history(self) -> None:
        """Schedule persistence of the rolling measurement and engine state."""
        measurements = {
            area_id: {
                metric: [[at.isoformat(), value] for at, value in samples]
                for metric, samples in metrics.items()
            }
            for area_id, metrics in self._measurement_history.items()
        }
        engine = {
            area_id: {
                "mold_exposure": state.mold_exposure,
                "mold_risk": state.mold_risk.value if state.mold_risk else None,
                "co2_ema": state.co2_ema,
                "smoothed_score": state.smoothed_score,
                "level": state.level.value if state.level else None,
                "last_evaluated_at": state.last_evaluated_at.isoformat()
                if state.last_evaluated_at
                else None,
            }
            for area_id, state in self._engine_states.items()
        }
        self._history_store.async_delay_save(
            lambda: {"measurements": measurements, "engine": engine}, 2
        )

    async def async_reset_history(self) -> None:
        """Clear all persisted and in-memory history, then refresh entities."""
        self._measurement_history.clear()
        self._engine_states.clear()
        await self._history_store.async_remove()
        await self.async_refresh()

    async def _async_update_areas(self) -> None:
        """Populate target areas from Area Registry."""
        single_area_id = self.config.get(CONF_AREA_ID)
        area_reg = ar.async_get(self.hass)

        self._areas_data = {}
        if single_area_id:
            area = area_reg.async_get_area(single_area_id)
            if area:
                area_slug = slugify(area.name)
                self._areas_data[area.id] = AreaComfortData(
                    area_id=area.id,
                    area_name=area.name,
                    area_slug=area_slug,
                    temperature_entity_id=getattr(area, "temperature_entity_id", None),
                    humidity_entity_id=getattr(area, "humidity_entity_id", None),
                )
        else:
            internal_conf = self.config.get(CONF_INTERNAL, {})
            area_names = internal_conf.get(CONF_INTERNAL_AREAS)
            target_areas = async_get_target_areas(self.hass, area_names)

            for area, sensors in target_areas:
                area_slug = slugify(area.name)
                self._areas_data[area.id] = AreaComfortData(
                    area_id=area.id,
                    area_name=area.name,
                    area_slug=area_slug,
                    # Configured sensor, else the sensor assigned to the
                    # area in the area registry; no implicit fallback.
                    outdoor_temperature_entity_id=sensors.get(
                        CONF_OUTDOOR_TEMPERATURE_SENSOR
                    ),
                    outdoor_humidity_entity_id=sensors.get(
                        CONF_OUTDOOR_HUMIDITY_SENSOR
                    ),
                    temperature_entity_id=sensors.get(CONF_TEMPERATURE_SENSOR)
                    or getattr(area, "temperature_entity_id", None),
                    humidity_entity_id=sensors.get(CONF_HUMIDITY_SENSOR)
                    or getattr(area, "humidity_entity_id", None),
                    window_sensor_entity_id=sensors.get(CONF_WINDOW_SENSOR),
                    heating_sensor_entity_id=sensors.get(CONF_HEATING_SENSOR),
                    cooling_sensor_entity_id=sensors.get(CONF_COOLING_SENSOR),
                    dehumidification_sensor_entity_id=sensors.get(
                        CONF_DEHUMIDIFICATION_SENSOR
                    ),
                    co2_sensor_entity_id=sensors.get(CONF_CO2_SENSOR),
                    presence_sensor_entity_id=sensors.get(CONF_PRESENCE_SENSOR),
                )

    def _setup_listeners(self) -> None:
        """Set up state change listeners for external and internal sensors."""
        if self._unsub_trackers:
            for unsub in self._unsub_trackers:
                unsub()
            self._unsub_trackers = []

        entities_to_track = []
        if self._outdoor_temperature_sensor:
            entities_to_track.append(self._outdoor_temperature_sensor)
        if self._outdoor_humidity_sensor:
            entities_to_track.append(self._outdoor_humidity_sensor)
        if self._weather_entity:
            entities_to_track.append(self._weather_entity)

        for area_data in self._areas_data.values():
            if area_data.outdoor_temperature_entity_id:
                entities_to_track.append(area_data.outdoor_temperature_entity_id)
            if area_data.outdoor_humidity_entity_id:
                entities_to_track.append(area_data.outdoor_humidity_entity_id)
            if area_data.temperature_entity_id:
                entities_to_track.append(area_data.temperature_entity_id)
            if area_data.humidity_entity_id:
                entities_to_track.append(area_data.humidity_entity_id)
            if area_data.co2_sensor_entity_id:
                entities_to_track.append(area_data.co2_sensor_entity_id)
            if area_data.presence_sensor_entity_id:
                entities_to_track.append(area_data.presence_sensor_entity_id)
            if area_data.window_sensor_entity_id:
                entities_to_track.append(area_data.window_sensor_entity_id)
            if area_data.heating_sensor_entity_id:
                entities_to_track.append(area_data.heating_sensor_entity_id)
            if area_data.cooling_sensor_entity_id:
                entities_to_track.append(area_data.cooling_sensor_entity_id)
            if area_data.dehumidification_sensor_entity_id:
                entities_to_track.append(area_data.dehumidification_sensor_entity_id)

        if entities_to_track:
            self._unsub_trackers.append(
                async_track_state_change_event(
                    self.hass, entities_to_track, self._handle_state_change
                )
            )

    @callback
    def _handle_state_change(self, event) -> None:
        """Handle state changes and trigger a debounced refresh.

        ``async_request_refresh`` coalesces bursts of state changes into
        one immediate refresh plus at most one trailing refresh after the
        debounce cooldown, instead of recalculating for every event.
        """
        self.hass.async_create_task(self.async_request_refresh())

    async def async_shutdown(self) -> None:
        """Stop state listeners and scheduled refreshes.

        Called when the config entry is unloaded: without this, a
        reloaded entry would leave the retired coordinator listening for
        state changes (and recalculating) forever.
        """
        if self._unsub_trackers:
            for unsub in self._unsub_trackers:
                unsub()
            self._unsub_trackers = []
        await super().async_shutdown()

    def get_outdoor_values(self) -> tuple[float | None, float | None]:
        """Get outdoor temperature and humidity.

        Public so entities can expose outdoor values (e.g. the group
        temperature delta attribute) without scraping entity ids.
        """
        outdoor_temperature = None
        outdoor_humidity = None

        if self._outdoor_temperature_sensor:
            state = self.hass.states.get(self._outdoor_temperature_sensor)
            if state and state.state not in ("unknown", "unavailable"):
                try:
                    outdoor_temperature = float(state.state)
                except (ValueError, TypeError):
                    pass

        if self._outdoor_humidity_sensor:
            state = self.hass.states.get(self._outdoor_humidity_sensor)
            if state and state.state not in ("unknown", "unavailable"):
                try:
                    outdoor_humidity = float(state.state)
                except (ValueError, TypeError):
                    pass

        if outdoor_temperature is None or outdoor_humidity is None:
            weather_state = self.hass.states.get(self._weather_entity)
            if weather_state and weather_state.state not in ("unknown", "unavailable"):
                try:
                    if outdoor_temperature is None:
                        temp_val = weather_state.attributes.get("temperature")
                        if temp_val is not None:
                            outdoor_temperature = float(temp_val)
                    if outdoor_humidity is None:
                        hum_val = weather_state.attributes.get("humidity")
                        if hum_val is not None:
                            outdoor_humidity = float(hum_val)
                except (ValueError, TypeError, AttributeError):
                    pass

        return outdoor_temperature, outdoor_humidity

    def _read_area_outdoor_values(
        self, area_data: AreaComfortData
    ) -> tuple[float | None, float | None]:
        """Read specific outdoor temperature and humidity sensors for an area."""
        outdoor_temperature = None
        outdoor_humidity = None

        if area_data.outdoor_temperature_entity_id:
            state = self.hass.states.get(area_data.outdoor_temperature_entity_id)
            if state and state.state not in ("unknown", "unavailable"):
                try:
                    outdoor_temperature = float(state.state)
                except (ValueError, TypeError):
                    pass

        if area_data.outdoor_humidity_entity_id:
            state = self.hass.states.get(area_data.outdoor_humidity_entity_id)
            if state and state.state not in ("unknown", "unavailable"):
                try:
                    outdoor_humidity = float(state.state)
                except (ValueError, TypeError):
                    pass

        return outdoor_temperature, outdoor_humidity

    def get_effective_threshold(self, area_id: str, category: str, key: str) -> float:
        """Return the effective threshold for an area.

        Per-area overrides take precedence over the global thresholds,
        which fall back to the built-in defaults. Public so the per-area
        number entities expose the same value the engine evaluates with.
        """
        thresholds = self.config.get(CONF_THRESHOLDS, {})
        default = DEFAULT_THRESHOLDS[category][key]
        override = (
            self.config.get(CONF_OVERRIDES, {})
            .get(area_id, {})
            .get(category, {})
            .get(key)
        )
        if override is not None:
            return float(override)
        return float(thresholds.get(category, {}).get(key, default))

    async def _async_update_data(self) -> dict[str, AreaComfortData]:
        """Calculate comfort data for all areas using the deterministic engine evaluation pipeline."""
        outdoor_temperature, outdoor_humidity = self.get_outdoor_values()
        outdoor = OutdoorConditions(
            temperature=outdoor_temperature, humidity=outdoor_humidity
        )

        thresholds = self.config.get(CONF_THRESHOLDS, {})
        measured_at = dt_util.utcnow()

        for area_data in self._areas_data.values():
            area_id = area_data.area_id

            # Per-area outdoor override: configured sensors take precedence
            # over the global outdoor values (a sensor physically closer to
            # the area instead of a distant or averaged reference).
            area_outdoor = outdoor
            if (
                area_data.outdoor_temperature_entity_id
                or area_data.outdoor_humidity_entity_id
            ):
                area_outdoor_temperature, area_outdoor_humidity = (
                    self._read_area_outdoor_values(area_data)
                )
                area_outdoor = OutdoorConditions(
                    temperature=area_outdoor_temperature
                    if area_data.outdoor_temperature_entity_id
                    else outdoor.temperature,
                    humidity=area_outdoor_humidity
                    if area_data.outdoor_humidity_entity_id
                    else outdoor.humidity,
                )

            area_data.outdoor_temperature = area_outdoor.temperature
            area_data.outdoor_humidity = area_outdoor.humidity

            temp = None
            if area_data.temperature_entity_id:
                state = self.hass.states.get(area_data.temperature_entity_id)
                if state and state.state not in ("unknown", "unavailable"):
                    try:
                        temp = float(state.state)
                    except (ValueError, TypeError):
                        pass

            humidity = None
            if area_data.humidity_entity_id:
                state = self.hass.states.get(area_data.humidity_entity_id)
                if state and state.state not in ("unknown", "unavailable"):
                    try:
                        humidity = float(state.state)
                    except (ValueError, TypeError):
                        pass

            window_raw = None
            window_last_changed = None
            window_open = None
            if area_data.window_sensor_entity_id:
                state = self.hass.states.get(area_data.window_sensor_entity_id)
                if state and state.state not in ("unknown", "unavailable"):
                    window_raw = state.state
                    window_open = state.state in ("on", "open", "true", "1")
                    if window_open and state.last_changed:
                        window_last_changed = state.last_changed
            area_data.window_open = window_open

            heating_raw = None
            heating_on = None
            if area_data.heating_sensor_entity_id:
                state = self.hass.states.get(area_data.heating_sensor_entity_id)
                if state and state.state not in ("unknown", "unavailable"):
                    heating_raw = state.state
                    heating_on = parse_hvac_sensor_state(
                        area_data.heating_sensor_entity_id,
                        state.state,
                        "heat",
                        state.attributes.get("hvac_action"),
                    )
            area_data.heating_on = heating_on

            cooling_raw = None
            cooling_on = None
            if area_data.cooling_sensor_entity_id:
                state = self.hass.states.get(area_data.cooling_sensor_entity_id)
                if state and state.state not in ("unknown", "unavailable"):
                    cooling_raw = state.state
                    cooling_on = parse_hvac_sensor_state(
                        area_data.cooling_sensor_entity_id,
                        state.state,
                        "cool",
                        state.attributes.get("hvac_action"),
                    )
            area_data.cooling_on = cooling_on

            dehumidification_raw = None
            dehumidification_on = None
            if area_data.dehumidification_sensor_entity_id:
                state = self.hass.states.get(
                    area_data.dehumidification_sensor_entity_id
                )
                if state and state.state not in ("unknown", "unavailable"):
                    dehumidification_raw = state.state
                    dehumidification_on = parse_hvac_sensor_state(
                        area_data.dehumidification_sensor_entity_id,
                        state.state,
                        "dry",
                        state.attributes.get("hvac_action"),
                    )
            area_data.dehumidification_on = dehumidification_on

            co2_raw = None
            if area_data.co2_sensor_entity_id:
                state = self.hass.states.get(area_data.co2_sensor_entity_id)
                if state and state.state not in ("unknown", "unavailable"):
                    co2_raw = state.state
            area_data.co2_ppm = parse_float(co2_raw)
            self._update_measurement_trends(
                area_data,
                measured_at,
                {
                    "temperature": temp,
                    "humidity": humidity,
                    "co2": area_data.co2_ppm,
                },
            )

            presence_raw = None
            if area_data.presence_sensor_entity_id:
                state = self.hass.states.get(area_data.presence_sensor_entity_id)
                if state and state.state not in ("unknown", "unavailable"):
                    presence_raw = state.state
            # Legacy semantics for the exposed flag: any readable state that
            # is not an "on" token counts as not detected (never None), while
            # an unread sensor stays None. The engine snapshot still parses
            # via parse_bool (unknown for "home"), which is equivalent for
            # its only presence use (D12: presence is True or not).
            area_data.presence_detected = (
                presence_raw in ("on", "true", "1")
                if presence_raw is not None
                else None
            )

            expected = ExpectedInputs(
                temperature=bool(area_data.temperature_entity_id),
                humidity=bool(area_data.humidity_entity_id),
                co2=bool(area_data.co2_sensor_entity_id),
                outdoor=bool(
                    self._outdoor_temperature_sensor and self._outdoor_humidity_sensor
                ),
            )

            config = build_config(
                thresholds,
                self.config.get(CONF_OVERRIDES),
                area_id,
                expected,
            )

            snapshot = build_snapshot(
                measured_at=measured_at,
                outdoor=area_outdoor,
                temperature_raw=temp,
                humidity_raw=humidity,
                co2_raw=co2_raw,
                presence_raw=presence_raw,
                window_raw=window_raw,
                window_last_changed=window_last_changed,
                heating_raw=heating_raw,
                cooling_raw=cooling_raw,
                dehumidification_raw=dehumidification_raw,
            )

            prior_state = self._engine_states.get(area_id)
            evaluation = evaluate(snapshot, config, prior_state)
            self._engine_states[area_id] = evaluation.state

            # Populate AreaComfortData from evaluation
            area_data.temperature = snapshot.temperature
            area_data.humidity = snapshot.humidity
            area_data.temperature_delta = evaluation.temperature_delta
            area_data.temperature_status = evaluation.temperature_status
            area_data.humidity_status = evaluation.humidity_status
            area_data.humidity_absolute = evaluation.absolute_humidity
            area_data.humidity_absolute_delta = evaluation.humidity_absolute_delta
            area_data.dew_point = evaluation.dew_point
            # Legacy vocabulary: an area without a CO2 source sensor is
            # "not_configured" (a configuration-derived concept the engine
            # cannot produce: for a missing reading it reports "unknown").
            if area_data.co2_sensor_entity_id:
                area_data.co2_status = evaluation.co2_status
            else:
                area_data.co2_status = "not_configured"
            area_data.ventilation_advice = evaluation.ventilation_advice
            area_data.mold_risk = evaluation.safety.mold_risk.value
            area_data.alerts = evaluation.alerts
            area_data.advice = evaluation.advice
            area_data.evaluation = evaluation
            area_data.score = evaluation.score
            area_data.level = evaluation.level
            area_data.confidence = evaluation.confidence
            area_data.suggested_action = evaluation.suggested_action
            area_data.issues = evaluation.issues
            area_data.thermal = evaluation.thermal
            area_data.humidity_pillar = evaluation.humidity
            area_data.air_quality = evaluation.air_quality
            area_data.safety = evaluation.safety

        self._async_save_history()
        return self._areas_data


async def async_get_shared_coordinator(
    hass: HomeAssistant, entry_id: str, domain_config: dict
) -> ComfortDataUpdateCoordinator:
    """Return the coordinator shared by the platforms of an entry.

    Integration setup creates and stores one coordinator per entry in
    ``hass.data`` and both platforms retrieve it from there. Retrieval
    is safe (returns None) when nothing is stored; the fallback then
    creates a local coordinator, for platform setups that run outside
    integration setup.
    """
    coordinator = hass.data.get(DOMAIN, {}).get(entry_id, {}).get("coordinator")
    if coordinator is None:
        coordinator = ComfortDataUpdateCoordinator(hass, domain_config)
        await coordinator.async_setup()
    return coordinator
