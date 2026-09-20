from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from .const import (
    CONF_OUTDOOR,
    CONF_OUTDOOR_WEATHER_ENTITY,
    CONF_THRESHOLDS,
    CONF_AREA_ID,
    CONF_OVERRIDES,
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
    temperature: float | None = None
    humidity: float | None = None
    temperature_delta: float | None = None
    temperature_status: str = "unknown"
    humidity_status: str = "unknown"
    humidity_absolute: float | None = None
    humidity_absolute_delta: float | None = None
    dew_point: float | None = None
    window_open: bool | None = None
    ventilation_advice: str = "unknown"
    mold_risk: str = "low"
    status: str = "OK"
    actions_list: list[str] = field(default_factory=lambda: ["OK"])
    message: str = "Tutto OK nella norma"
    icon: str = "mdi:check-circle"
    alerts: dict[str, Any] = field(
        default_factory=lambda: {
            "count": 0,
            "mold_risk": False,
            "temperature_high": False,
            "temperature_low": False,
            "humidity_high": False,
            "humidity_low": False,
        }
    )
    actions: dict[str, Any] = field(
        default_factory=lambda: {
            "count": 0,
            "cooling": False,
            "heating": False,
            "open_windows": False,
            "close_windows": False,
            "dehumidification": False,
            "message": "Tutto OK nella norma",
        }
    )


class ComfortDataUpdateCoordinator(DataUpdateCoordinator[dict[str, AreaComfortData]]):
    """Centralized coordinator for comfort calculations across all areas."""

    def __init__(self, hass: HomeAssistant, config: dict) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name="comfort",
            update_interval=None,
        )
        self.config = dict(config)
        outdoor_conf = self.config.get(CONF_OUTDOOR, {})
        self._outdoor_temperature_sensor, self._outdoor_humidity_sensor = (
            validate_outdoor_sensors(outdoor_conf)
        )
        self._weather_entity = outdoor_conf.get(
            CONF_OUTDOOR_WEATHER_ENTITY, "weather.forecast_home"
        )
        self._thresholds = self.config.get(CONF_THRESHOLDS, {})
        self._unsub_trackers: list = []
        self._areas_data: dict[str, AreaComfortData] = {}

    async def async_setup(self) -> None:
        """Initialize areas and set up state change listeners."""
        await self._async_update_areas()
        self._setup_listeners()
        await self._async_update_data()

    async def _async_update_areas(self) -> None:
        """Populate target areas from Area Registry."""
        single_area_id = self.config.get(CONF_AREA_ID)
        area_reg = ar.async_get(self.hass)

        self._areas_data = {}
        if single_area_id:
            area = area_reg.async_get_area(single_area_id)
            if area:
                from homeassistant.util import slugify

                area_slug = slugify(area.name)
                self._areas_data[area.id] = AreaComfortData(
                    area_id=area.id,
                    area_name=area.name,
                    area_slug=area_slug,
                    temperature_entity_id=getattr(area, "temperature_entity_id", None)
                    or f"sensor.{area_slug}_temperature",
                    humidity_entity_id=getattr(area, "humidity_entity_id", None)
                    or f"sensor.{area_slug}_humidity",
                )
        else:
            internal_conf = self.config.get("internal", {})
            area_names = internal_conf.get("areas")
            target_areas = async_get_target_areas(self.hass, area_names)

            for area, window_sensor in target_areas:
                from homeassistant.util import slugify

                area_slug = slugify(area.name)

                self._areas_data[area.id] = AreaComfortData(
                    area_id=area.id,
                    area_name=area.name,
                    area_slug=area_slug,
                    temperature_entity_id=getattr(area, "temperature_entity_id", None)
                    or f"sensor.{area_slug}_temperature",
                    humidity_entity_id=getattr(area, "humidity_entity_id", None)
                    or f"sensor.{area_slug}_humidity",
                    window_sensor_entity_id=window_sensor,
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

        if entities_to_track:
            self._unsub_trackers.append(
                async_track_state_change_event(
                    self.hass, entities_to_track, self._handle_state_change
                )
            )

    @callback
    def _handle_state_change(self, event) -> None:
        """Handle state changes and trigger data refresh."""
        self.hass.async_create_task(self._async_update_data())

    def _get_outdoor_values(self) -> tuple[float | None, float | None]:
        """Get outdoor temperature and humidity."""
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

    async def _async_update_data(self) -> dict[str, AreaComfortData]:
        """Calculate comfort data for all areas."""
        outdoor_temperature, outdoor_humidity = self._get_outdoor_values()
        outdoor_absolute_humidity = (
            calculate_absolute_humidity(outdoor_temperature, outdoor_humidity)
            if (outdoor_temperature is not None and outdoor_humidity is not None)
            else None
        )

        temp_conf = self._thresholds.get("temperature", {})
        hum_conf = self._thresholds.get("humidity", {})
        vent_conf = self._thresholds.get("ventilation", {})
        overrides = self.config.get(CONF_OVERRIDES, {})

        vent_tol = vent_conf.get("tolerance", 1.5)
        vent_min_hum = vent_conf.get("min_humidity", 60.0)

        for area_data in self._areas_data.values():
            area_id = area_data.area_id
            room_overrides = overrides.get(area_id, {})
            room_temp_conf = room_overrides.get("temperature", temp_conf)
            room_hum_conf = room_overrides.get("humidity", hum_conf)

            min_comp_temp = room_temp_conf.get(
                "min_comfortable", temp_conf.get("min_comfortable", 18.0)
            )
            max_comp_temp = room_temp_conf.get(
                "max_comfortable", temp_conf.get("max_comfortable", 26.0)
            )
            min_crit_temp = room_temp_conf.get(
                "min_critical", temp_conf.get("min_critical", 16.0)
            )
            max_crit_temp = room_temp_conf.get(
                "max_critical", temp_conf.get("max_critical", 28.0)
            )

            min_comp_hum = room_hum_conf.get(
                "min_comfortable", hum_conf.get("min_comfortable", 40.0)
            )
            max_comp_hum = room_hum_conf.get(
                "max_comfortable", hum_conf.get("max_comfortable", 60.0)
            )
            mold_med = room_hum_conf.get(
                "mold_medium", hum_conf.get("mold_medium", 70.0)
            )
            mold_hi = room_hum_conf.get("mold_high", hum_conf.get("mold_high", 75.0))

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
            if area_data.window_sensor_entity_id:
                state = self.hass.states.get(area_data.window_sensor_entity_id)
                if state and state.state not in ("unknown", "unavailable"):
                    window_open = state.state in ("on", "open", "true", "1")
            area_data.window_open = window_open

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
            mold_risk_bool = mold_risk_val in ("medium", "high")
            temp_too_hot = temp is not None and temp > max_crit_temp
            temp_too_cold = temp is not None and temp < min_crit_temp
            hum_too_high = humidity is not None and humidity > max_comp_hum
            hum_too_low = humidity is not None and humidity < min_comp_hum

            # Actions evaluation (independent booleans)
            heating = temp is not None and temp < min_comp_temp
            cooling = temp is not None and temp > max_comp_temp
            dehumidification = (
                humidity is not None and humidity > max_comp_hum
            ) or mold_risk_bool

            open_windows = False
            close_windows = False
            if (
                abs_hum is not None
                and outdoor_absolute_humidity is not None
                and humidity is not None
            ):
                if (
                    abs_hum > (outdoor_absolute_humidity + vent_tol)
                    and humidity > vent_min_hum
                ):
                    open_windows = True
                elif outdoor_absolute_humidity > (abs_hum + vent_tol):
                    close_windows = True

            # Alerts evaluation
            window_open_alert = window_open is True and (
                heating or cooling or mold_risk_bool
            )
            if window_open is True and close_windows:
                window_open_alert = True

            alerts_list = []
            if mold_risk_bool:
                alerts_list.append("Rischio muffa")
            if temp_too_hot:
                alerts_list.append("Temperatura troppo alta")
            if temp_too_cold:
                alerts_list.append("Temperatura troppo bassa")
            if hum_too_high:
                alerts_list.append("Umidità troppo alta")
            if hum_too_low:
                alerts_list.append("Umidità troppo bassa")
            if window_open_alert:
                alerts_list.append("Finestra aperta con condizioni non ottimali")

            alerts_count = len(alerts_list)
            alerts_message = ", ".join(alerts_list) if alerts_list else "Nessun allarme"

            area_data.alerts = {
                "count": alerts_count,
                "mold_risk": mold_risk_bool,
                "temperature_high": temp_too_hot,
                "temperature_low": temp_too_cold,
                "humidity_high": hum_too_high,
                "humidity_low": hum_too_low,
                "window_open": window_open,
                "window_open_alert": window_open_alert,
                "message": alerts_message,
            }

            action_list = []
            if heating:
                action_list.append("Riscaldare")
            if cooling:
                action_list.append("Raffrescare")
            if dehumidification:
                action_list.append("Deumidificare")
            if open_windows and window_open is not True:
                action_list.append("Aprire le finestre")
            if close_windows and window_open is not False:
                action_list.append("Chiudere le finestre")

            actions_count = len(action_list)

            area_data.actions = {
                "count": actions_count,
                "cooling": cooling,
                "heating": heating,
                "open_windows": open_windows,
                "close_windows": close_windows,
                "dehumidification": dehumidification,
            }

            # Overall Status Evaluation (Priority-based single status container)
            action_priority = {
                "Verificare": 0,
                "Deumidificare": 1,
                "Riscaldare": 2,
                "Raffrescare": 3,
                "Ventilare": 4,
                "OK": 5,
            }

            has_temp = bool(area_data.temperature_entity_id)
            has_hum = bool(area_data.humidity_entity_id)
            has_unknown = False
            if has_temp and temp is None:
                has_unknown = True
            if has_hum and humidity is None:
                has_unknown = True

            status_actions = []
            if area_data.temperature_status == "cold":
                status_actions.append("Riscaldare")
            elif area_data.temperature_status == "hot":
                status_actions.append("Raffrescare")

            if (
                mold_risk_val in ("medium", "high")
                or area_data.humidity_status == "humid"
            ):
                status_actions.append("Deumidificare")

            if vent_advice == "ventilate":
                status_actions.append("Ventilare")

            if not status_actions:
                status_actions.append("OK")

            if has_unknown:
                primary = "Verificare"
                actions_list_status = ["Verificare"]
            else:
                valid_actions = [
                    act
                    for act in [
                        "Deumidificare",
                        "Riscaldare",
                        "Raffrescare",
                        "Ventilare",
                        "OK",
                    ]
                    if act in status_actions
                ]
                if not valid_actions:
                    primary = "OK"
                    actions_list_status = ["OK"]
                else:
                    valid_actions.sort(key=lambda a: action_priority.get(a, 99))
                    primary = valid_actions[0]
                    actions_list_status = valid_actions

            if primary == "OK":
                status_message = "Tutto OK nella norma"
                status_icon = "mdi:check-circle"
            elif primary == "Verificare":
                status_message = "Verificare sensori o dati mancanti"
                status_icon = "mdi:alert-circle"
            else:
                status_message = f"Azione consigliata: {primary}"
                if primary == "Riscaldare":
                    status_icon = "mdi:fire"
                elif primary == "Raffrescare":
                    status_icon = "mdi:snowflake"
                elif primary == "Deumidificare":
                    status_icon = "mdi:water-percent"
                elif primary == "Ventilare":
                    status_icon = "mdi:window-open"
                else:
                    status_icon = "mdi:home-assistant"

            area_data.status = primary
            area_data.actions_list = actions_list_status
            area_data.message = status_message
            area_data.icon = status_icon

        self.data = self._areas_data
        self.async_set_updated_data(self.data)
        return self.data
