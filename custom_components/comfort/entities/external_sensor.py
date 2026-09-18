from __future__ import annotations

from homeassistant.components.sensor import SensorEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.event import async_track_state_change_event

from ..const import DOMAIN
from ..psychrometrics import calculate_absolute_humidity


class ComfortExternalSensor(SensorEntity):
    _attr_should_poll = False
    _attr_has_entity_name = True

    def __init__(
        self,
        hass: HomeAssistant,
        sensor_type: str,
        ext_temp_sensor: str | None = None,
        ext_hum_sensor: str | None = None,
        entry_id: str = "comfort",
        entry_title: str = "Home",
    ) -> None:
        self.hass = hass
        self.sensor_type = sensor_type
        self._ext_temp_sensor = ext_temp_sensor
        self._ext_hum_sensor = ext_hum_sensor
        self._entry_id = entry_id
        self._entry_title = entry_title
        self._unsub = None

        if sensor_type == "temperature":
            self._attr_unique_id = f"{entry_id}_external_temperature"
            self._attr_device_class = "temperature"
            self._attr_native_unit_of_measurement = "°C"
            self._attr_icon = "mdi:thermometer"
        elif sensor_type == "relative_humidity":
            self._attr_unique_id = f"{entry_id}_external_relative_humidity"
            self._attr_device_class = "humidity"
            self._attr_native_unit_of_measurement = "%"
            self._attr_icon = "mdi:water-percent"
        elif sensor_type == "absolute_humidity":
            self._attr_unique_id = f"{entry_id}_external_absolute_humidity"
            self._attr_native_unit_of_measurement = "g/m³"
            self._attr_icon = "mdi:water-opacity"

        self._attr_translation_key = f"external_{sensor_type}"
        self._attr_suggested_object_id = f"comfort_external_{sensor_type}"
        self.entity_id = f"sensor.comfort_external_{sensor_type}"

    @property
    def device_info(self):
        """Return device information for the main Comfort Assistant device."""
        return {
            "identifiers": {(DOMAIN, self._entry_id)},
            "name": f"{self._entry_title} Comfort Assistant",
            "manufacturer": "Comfort Assistant",
            "model": "External Comfort Engine",
        }


    @property
    def native_value(self):
        if self.sensor_type == "temperature":
            if self._ext_temp_sensor:
                state = self.hass.states.get(self._ext_temp_sensor)
                if state and state.state not in ("unknown", "unavailable"):
                    try:
                        return float(state.state)
                    except (ValueError, TypeError):
                        pass

            weather_state = self.hass.states.get("weather.forecast_home")
            if weather_state and weather_state.state not in ("unknown", "unavailable"):
                try:
                    return float(weather_state.attributes.get("temperature"))
                except (ValueError, TypeError, AttributeError):
                    pass
            return None

        elif self.sensor_type == "relative_humidity":
            if self._ext_hum_sensor:
                state = self.hass.states.get(self._ext_hum_sensor)
                if state and state.state not in ("unknown", "unavailable"):
                    try:
                        return float(state.state)
                    except (ValueError, TypeError):
                        pass

            weather_state = self.hass.states.get("weather.forecast_home")
            if weather_state and weather_state.state not in ("unknown", "unavailable"):
                try:
                    return float(weather_state.attributes.get("humidity"))
                except (ValueError, TypeError, AttributeError):
                    pass
            return None

        elif self.sensor_type == "absolute_humidity":
            ext_T = None
            if self._ext_temp_sensor:
                st = self.hass.states.get(self._ext_temp_sensor)
                if st and st.state not in ("unknown", "unavailable"):
                    try:
                        ext_T = float(st.state)
                    except (ValueError, TypeError):
                        pass

            ext_RH = None
            if self._ext_hum_sensor:
                sh = self.hass.states.get(self._ext_hum_sensor)
                if sh and sh.state not in ("unknown", "unavailable"):
                    try:
                        ext_RH = float(sh.state)
                    except (ValueError, TypeError):
                        pass

            if ext_T is None or ext_RH is None:
                weather_state = self.hass.states.get("weather.forecast_home")
                if weather_state and weather_state.state not in (
                    "unknown",
                    "unavailable",
                ):
                    try:
                        if ext_T is None:
                            ext_T = float(weather_state.attributes.get("temperature"))
                        if ext_RH is None:
                            ext_RH = float(weather_state.attributes.get("humidity"))
                    except (ValueError, TypeError, AttributeError):
                        pass

            if ext_T is not None and ext_RH is not None:
                return calculate_absolute_humidity(ext_T, ext_RH)
            return None

        return None

    async def async_added_to_hass(self) -> None:
        entities_to_track = ["weather.forecast_home"]
        if self._ext_temp_sensor:
            entities_to_track.append(self._ext_temp_sensor)
        if self._ext_hum_sensor:
            entities_to_track.append(self._ext_hum_sensor)

        self._unsub = async_track_state_change_event(
            self.hass, entities_to_track, self._state_changed
        )
        self.async_write_ha_state()

    async def async_will_remove_from_hass(self) -> None:
        if self._unsub:
            self._unsub()
            self._unsub = None

    @callback
    def _state_changed(self, event) -> None:
        self.async_write_ha_state()
