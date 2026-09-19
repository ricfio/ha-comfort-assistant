from __future__ import annotations

from homeassistant.components.sensor import SensorEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.event import async_track_state_change_event

from ..const import DOMAIN
from ..psychrometrics import calculate_absolute_humidity, calculate_dew_point


class ComfortOutdoorSensor(SensorEntity):
    _attr_should_poll = False
    _attr_has_entity_name = True

    def __init__(
        self,
        hass: HomeAssistant,
        sensor_type: str,
        outdoor_temperature_sensor: str | None = None,
        outdoor_humidity_sensor: str | None = None,
        entry_id: str = "comfort",
    ) -> None:
        self.hass = hass
        self.sensor_type = sensor_type
        self._outdoor_temperature_sensor = outdoor_temperature_sensor
        self._outdoor_humidity_sensor = outdoor_humidity_sensor
        self._entry_id = entry_id
        self._unsub = None

        if sensor_type == "temperature":
            self._attr_unique_id = f"{entry_id}_outdoor_temperature"
            self._attr_device_class = "temperature"
            self._attr_native_unit_of_measurement = "°C"
            self._attr_icon = "mdi:thermometer"
        elif sensor_type == "relative_humidity":
            self._attr_unique_id = f"{entry_id}_outdoor_relative_humidity"
            self._attr_device_class = "humidity"
            self._attr_native_unit_of_measurement = "%"
            self._attr_icon = "mdi:water-percent"
        elif sensor_type == "absolute_humidity":
            self._attr_unique_id = f"{entry_id}_outdoor_absolute_humidity"
            self._attr_native_unit_of_measurement = "g/m³"
            self._attr_icon = "mdi:water-opacity"
            self._attr_entity_category = EntityCategory.DIAGNOSTIC
        elif sensor_type == "dew_point":
            self._attr_unique_id = f"{entry_id}_outdoor_dew_point"
            self._attr_device_class = "temperature"
            self._attr_native_unit_of_measurement = "°C"
            self._attr_icon = "mdi:thermometer-water"
            self._attr_entity_category = EntityCategory.DIAGNOSTIC

        self._attr_translation_key = f"outdoor_{sensor_type}"
        self._attr_suggested_object_id = f"comfort_outdoor_{sensor_type}"
        self.entity_id = f"sensor.comfort_outdoor_{sensor_type}"

    @property
    def device_info(self):
        """Return device information for the outdoor weather/sensors device."""
        return {
            "identifiers": {(DOMAIN, f"{self._entry_id}_outdoor")},
            "name": "Outdoor Comfort",
            "manufacturer": "Comfort Assistant",
            "model": "Outdoor Comfort Engine",
            "via_device": None,
        }

    @property
    def native_value(self):
        if self.sensor_type == "temperature":
            if self._outdoor_temperature_sensor:
                state = self.hass.states.get(self._outdoor_temperature_sensor)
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
            if self._outdoor_humidity_sensor:
                state = self.hass.states.get(self._outdoor_humidity_sensor)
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

        elif self.sensor_type in ("absolute_humidity", "dew_point"):
            outdoor_temperature = None
            if self._outdoor_temperature_sensor:
                state = self.hass.states.get(self._outdoor_temperature_sensor)
                if state and state.state not in ("unknown", "unavailable"):
                    try:
                        outdoor_temperature = float(state.state)
                    except (ValueError, TypeError):
                        pass

            outdoor_humidity = None
            if self._outdoor_humidity_sensor:
                state = self.hass.states.get(self._outdoor_humidity_sensor)
                if state and state.state not in ("unknown", "unavailable"):
                    try:
                        outdoor_humidity = float(state.state)
                    except (ValueError, TypeError):
                        pass

            if outdoor_temperature is None or outdoor_humidity is None:
                weather_state = self.hass.states.get("weather.forecast_home")
                if weather_state and weather_state.state not in (
                    "unknown",
                    "unavailable",
                ):
                    try:
                        if outdoor_temperature is None:
                            outdoor_temperature = float(weather_state.attributes.get("temperature"))
                        if outdoor_humidity is None:
                            outdoor_humidity = float(weather_state.attributes.get("humidity"))
                    except (ValueError, TypeError, AttributeError):
                        pass

            if outdoor_temperature is not None and outdoor_humidity is not None:
                if self.sensor_type == "absolute_humidity":
                    return calculate_absolute_humidity(outdoor_temperature, outdoor_humidity)
                else:
                    return calculate_dew_point(outdoor_temperature, outdoor_humidity)
            return None

        return None

    async def async_added_to_hass(self) -> None:
        entities_to_track = ["weather.forecast_home"]
        if self._outdoor_temperature_sensor:
            entities_to_track.append(self._outdoor_temperature_sensor)
        if self._outdoor_humidity_sensor:
            entities_to_track.append(self._outdoor_humidity_sensor)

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
