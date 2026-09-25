from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import timedelta

from homeassistant.core import HomeAssistant, callback
from homeassistant.util import dt as dt_util
from homeassistant.util import slugify
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from .const import (
    CONF_AREA_ID,
    CONF_CO2_SENSOR,
    CONF_COOLING_SENSOR,
    CONF_DEHUMIDIFICATION_SENSOR,
    CONF_HEATING_SENSOR,
    CONF_HUMIDITY,
    CONF_HUMIDITY_SENSOR,
    CONF_INTERNAL,
    CONF_INTERNAL_AREAS,
    CONF_MAX_COMFORTABLE,
    CONF_MAX_OPEN_DURATION,
    CONF_MIN_COMFORTABLE,
    CONF_MIN_HUMIDITY,
    CONF_MOLD_HIGH,
    CONF_MOLD_MEDIUM,
    CONF_OVERRIDES,
    CONF_OUTDOOR,
    CONF_OUTDOOR_WEATHER_ENTITY,
    CONF_PRESENCE_SENSOR,
    CONF_TEMP,
    CONF_TEMPERATURE_SENSOR,
    CONF_THRESHOLDS,
    CONF_TOLERANCE,
    CONF_VENTILATION,
    CONF_WINDOW,
    CONF_WINDOW_SENSOR,
    DEFAULT_THRESHOLDS,
    DEFAULT_WEATHER_ENTITY,
    DOMAIN,
)
from .helpers import async_get_target_areas, validate_outdoor_sensors
from .psychrometrics import (
    calculate_absolute_humidity,
    calculate_dew_point,
)
from .engine import (
    evaluate_temperature_status,
    evaluate_humidity_status,
    evaluate_mold_risk,
    evaluate_ventilation_advice,
    evaluate_area_alerts,
    evaluate_area_advice,
    evaluate_co2_status,
    AreaAlerts,
    AreaAdvice,
    Level,
    MoldRisk,
    Ventilation,
    WindowState,
    WindowAdvice,
    HeatingState,
    CoolingState,
    DehumidificationState,
)

_LOGGER = logging.getLogger(__name__)


@dataclass
class AreaComfortData:
    area_id: str
    area_name: str
    area_slug: str
    temperature_entity_id: str | None = None
    humidity_entity_id: str | None = None
    window_sensor_entity_id: str | None = None
    heating_sensor_entity_id: str | None = None
    cooling_sensor_entity_id: str | None = None
    dehumidification_sensor_entity_id: str | None = None
    co2_sensor_entity_id: str | None = None
    presence_sensor_entity_id: str | None = None
    temperature: float | None = None
    humidity: float | None = None
    temperature_delta: float | None = None
    temperature_status: str = "unknown"
    humidity_status: str = "unknown"
    humidity_absolute: float | None = None
    humidity_absolute_delta: float | None = None
    dew_point: float | None = None
    window_open: bool | None = None
    heating_on: bool | None = None
    cooling_on: bool | None = None
    dehumidification_on: bool | None = None
    co2_ppm: float | None = None
    co2_status: str = "unknown"
    presence_detected: bool | None = None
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


class ComfortDataUpdateCoordinator(DataUpdateCoordinator[dict[str, AreaComfortData]]):
    """Centralized coordinator for comfort calculations across all areas.

    ``config`` is the merged view of ``config_entry.data`` (structural
    configuration) and ``config_entry.options`` (thresholds/overrides).
    """

    def __init__(self, hass: HomeAssistant, config: dict) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=None,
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

    async def async_setup(self) -> None:
        """Initialize areas and set up state change listeners."""
        await self._async_update_areas()
        self._setup_listeners()
        # Route the initial computation through the standard refresh
        # path so the base class assigns data and notifies listeners.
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
            if area_data.temperature_entity_id:
                entities_to_track.append(area_data.temperature_entity_id)
            if area_data.humidity_entity_id:
                entities_to_track.append(area_data.humidity_entity_id)
            if area_data.window_sensor_entity_id:
                entities_to_track.append(area_data.window_sensor_entity_id)
            if area_data.heating_sensor_entity_id:
                entities_to_track.append(area_data.heating_sensor_entity_id)
            if area_data.cooling_sensor_entity_id:
                entities_to_track.append(area_data.cooling_sensor_entity_id)
            if area_data.dehumidification_sensor_entity_id:
                entities_to_track.append(area_data.dehumidification_sensor_entity_id)
            if area_data.co2_sensor_entity_id:
                entities_to_track.append(area_data.co2_sensor_entity_id)
            if area_data.presence_sensor_entity_id:
                entities_to_track.append(area_data.presence_sensor_entity_id)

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
        """Calculate comfort data for all areas."""
        outdoor_temperature, outdoor_humidity = self.get_outdoor_values()
        outdoor_absolute_humidity = (
            calculate_absolute_humidity(outdoor_temperature, outdoor_humidity)
            if (outdoor_temperature is not None and outdoor_humidity is not None)
            else None
        )

        # Global thresholds (config entry options) with built-in defaults.
        thresholds = self.config.get(CONF_THRESHOLDS, {})
        vent_conf = {
            **DEFAULT_THRESHOLDS[CONF_VENTILATION],
            **thresholds.get(CONF_VENTILATION, {}),
        }
        window_conf = {
            **DEFAULT_THRESHOLDS[CONF_WINDOW],
            **thresholds.get(CONF_WINDOW, {}),
        }
        max_open_duration = timedelta(seconds=window_conf[CONF_MAX_OPEN_DURATION])
        vent_tol = vent_conf[CONF_TOLERANCE]
        vent_min_hum = vent_conf[CONF_MIN_HUMIDITY]

        for area_data in self._areas_data.values():
            area_id = area_data.area_id
            # Per-area overrides take precedence over the global
            # thresholds, which fall back to the defaults: one
            # resolution, shared with the per-area number entities.
            min_comp_temp = self.get_effective_threshold(
                area_id, CONF_TEMP, CONF_MIN_COMFORTABLE
            )
            max_comp_temp = self.get_effective_threshold(
                area_id, CONF_TEMP, CONF_MAX_COMFORTABLE
            )
            min_comp_hum = self.get_effective_threshold(
                area_id, CONF_HUMIDITY, CONF_MIN_COMFORTABLE
            )
            max_comp_hum = self.get_effective_threshold(
                area_id, CONF_HUMIDITY, CONF_MAX_COMFORTABLE
            )
            mold_med = self.get_effective_threshold(
                area_id, CONF_HUMIDITY, CONF_MOLD_MEDIUM
            )
            mold_hi = self.get_effective_threshold(
                area_id, CONF_HUMIDITY, CONF_MOLD_HIGH
            )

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

            window_open = None
            window_state = WindowState.UNKNOWN
            window_open_duration = None
            if area_data.window_sensor_entity_id:
                state = self.hass.states.get(area_data.window_sensor_entity_id)
                if state and state.state not in ("unknown", "unavailable"):
                    is_open = state.state in ("on", "open", "true", "1")
                    window_open = is_open
                    window_state = WindowState.OPEN if is_open else WindowState.CLOSED
                    if is_open and state.last_changed:
                        window_open_duration = dt_util.utcnow() - state.last_changed
            area_data.window_open = window_open

            heating_state = HeatingState.UNKNOWN
            heating_on = None
            if area_data.heating_sensor_entity_id:
                state = self.hass.states.get(area_data.heating_sensor_entity_id)
                if state and state.state not in ("unknown", "unavailable"):
                    is_on = state.state in ("on", "true", "1")
                    heating_on = is_on
                    heating_state = HeatingState.ON if is_on else HeatingState.OFF
            area_data.heating_on = heating_on

            cooling_state = CoolingState.UNKNOWN
            cooling_on = None
            if area_data.cooling_sensor_entity_id:
                state = self.hass.states.get(area_data.cooling_sensor_entity_id)
                if state and state.state not in ("unknown", "unavailable"):
                    is_on = state.state in ("on", "true", "1")
                    cooling_on = is_on
                    cooling_state = CoolingState.ON if is_on else CoolingState.OFF
            area_data.cooling_on = cooling_on

            dehumidification_state = DehumidificationState.UNKNOWN
            dehumidification_on = None
            if area_data.dehumidification_sensor_entity_id:
                state = self.hass.states.get(
                    area_data.dehumidification_sensor_entity_id
                )
                if state and state.state not in ("unknown", "unavailable"):
                    is_on = state.state in ("on", "true", "1")
                    dehumidification_on = is_on
                    dehumidification_state = (
                        DehumidificationState.ON if is_on else DehumidificationState.OFF
                    )
            area_data.dehumidification_on = dehumidification_on

            co2_ppm = None
            co2_status = "not_configured"
            if area_data.co2_sensor_entity_id:
                state = self.hass.states.get(area_data.co2_sensor_entity_id)
                if state and state.state not in ("unknown", "unavailable"):
                    try:
                        co2_ppm = float(state.state)
                        co2_status = evaluate_co2_status(co2_ppm)
                    except (ValueError, TypeError):
                        co2_status = "unknown"
                else:
                    co2_status = "unknown"
            area_data.co2_ppm = co2_ppm
            area_data.co2_status = co2_status

            presence_detected = None
            if area_data.presence_sensor_entity_id:
                state = self.hass.states.get(area_data.presence_sensor_entity_id)
                if state and state.state not in ("unknown", "unavailable"):
                    presence_detected = state.state in ("on", "true", "1")
            area_data.presence_detected = presence_detected

            area_data.temperature = temp
            area_data.humidity = humidity

            # Temperature delta vs outdoor
            if temp is not None and outdoor_temperature is not None:
                area_data.temperature_delta = round(temp - outdoor_temperature, 2)
            else:
                area_data.temperature_delta = None

            # Temperature status
            if temp is not None:
                area_data.temperature_status = evaluate_temperature_status(
                    temp, min_comp_temp, max_comp_temp
                )
            else:
                area_data.temperature_status = "unknown"

            # Humidity status
            if humidity is not None:
                area_data.humidity_status = evaluate_humidity_status(
                    humidity, min_comp_hum, max_comp_hum
                )
            else:
                area_data.humidity_status = "unknown"

            # Absolute humidity & dew point
            abs_hum = None
            if temp is not None and humidity is not None:
                abs_hum = calculate_absolute_humidity(temp, humidity)
                area_data.humidity_absolute = abs_hum
                area_data.dew_point = calculate_dew_point(temp, humidity)
            else:
                area_data.humidity_absolute = None
                area_data.dew_point = None

            # Absolute humidity delta vs outdoor
            if abs_hum is not None and outdoor_absolute_humidity is not None:
                area_data.humidity_absolute_delta = round(
                    abs_hum - outdoor_absolute_humidity, 2
                )
            else:
                area_data.humidity_absolute_delta = None

            # Ventilation advice evaluation
            vent_advice = (
                evaluate_ventilation_advice(
                    temp, humidity, outdoor_temperature, outdoor_humidity, vent_tol
                )
                if (temp is not None and humidity is not None)
                else "unknown"
            )
            area_data.ventilation_advice = vent_advice

            # Risk & threshold evaluations
            mold_risk_val = (
                evaluate_mold_risk(humidity, mold_med, mold_hi)
                if humidity is not None
                else "low"
            )
            area_data.mold_risk = mold_risk_val

            # Alerts evaluation
            prev_mold = (
                area_data.alerts.mold_risk
                if isinstance(area_data.alerts, AreaAlerts)
                else None
            )
            area_data.alerts = evaluate_area_alerts(
                temp=temp,
                humidity=humidity,
                ext_temp=outdoor_temperature,
                ext_hum=outdoor_humidity,
                min_comfortable_temp=min_comp_temp,
                max_comfortable_temp=max_comp_temp,
                min_comfortable_hum=min_comp_hum,
                max_comfortable_hum=max_comp_hum,
                mold_medium=mold_med,
                mold_high=mold_hi,
                vent_tolerance=vent_tol,
                vent_min_hum=vent_min_hum,
                previous_mold_risk=prev_mold,
                co2_ppm=co2_ppm,
            )

            # Advice evaluation
            vent_val = (
                area_data.alerts.ventilation
                if isinstance(area_data.alerts, AreaAlerts)
                else Ventilation.UNKNOWN
            )
            area_data.advice = evaluate_area_advice(
                ventilation=vent_val,
                window_state=window_state,
                window_open_duration=window_open_duration,
                max_open_duration=max_open_duration,
                temp=temp,
                humidity=humidity,
                min_comfortable_temp=min_comp_temp,
                max_comfortable_temp=max_comp_temp,
                max_comfortable_hum=max_comp_hum,
                mold_risk=area_data.alerts.mold_risk,
                heating_state=heating_state,
                cooling_state=cooling_state,
                dehumidification_state=dehumidification_state,
                co2_ppm=co2_ppm,
            )

        # The base class assigns the returned data and notifies the
        # listeners once; calling async_set_updated_data here as well
        # would notify them twice per refresh.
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
