from __future__ import annotations

from homeassistant.components.sensor import SensorEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.event import async_track_state_change_event

from ..const import DOMAIN
from ..psychrometrics import calculate_absolute_humidity, calculate_dew_point
from .metrics import (
    TemperatureMetricMixin,
    RelativeHumidityMetricMixin,
    AbsoluteHumidityMetricMixin,
    DewPointMetricMixin,
)


class ComfortOutdoorBaseSensor(SensorEntity):
    """Base class for outdoor comfort sensors."""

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
        self._sensor_type = sensor_type
        self._outdoor_temperature_sensor = outdoor_temperature_sensor
        self._outdoor_humidity_sensor = outdoor_humidity_sensor
        self._entry_id = entry_id
        self._unsub = None

        self._attr_translation_key = f"outdoor_{sensor_type}"
        self._attr_unique_id = f"{entry_id}_outdoor_{sensor_type}"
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

    def _get_outdoor_temperature(self) -> float | None:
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
                temp_val = weather_state.attributes.get("temperature")
                if temp_val is not None:
                    return float(temp_val)
            except (ValueError, TypeError, AttributeError):
                pass
        return None

    def _get_outdoor_humidity(self) -> float | None:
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
                hum_val = weather_state.attributes.get("humidity")
                if hum_val is not None:
                    return float(hum_val)
            except (ValueError, TypeError, AttributeError):
                pass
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


class ComfortOutdoorTemperatureSensor(ComfortOutdoorBaseSensor, TemperatureMetricMixin):  # type: ignore[misc]
    """Outdoor temperature sensor."""

    _attr_icon = "mdi:thermometer"

    def __init__(
        self,
        hass: HomeAssistant,
        outdoor_temperature_sensor: str | None = None,
        outdoor_humidity_sensor: str | None = None,
        entry_id: str = "comfort",
    ) -> None:
        super().__init__(
            hass,
            "temperature",
            outdoor_temperature_sensor,
            outdoor_humidity_sensor,
            entry_id,
        )

    @property
    def native_value(self):
        return self._get_outdoor_temperature()


class ComfortOutdoorRelativeHumiditySensor(  # type: ignore[misc]
    ComfortOutdoorBaseSensor, RelativeHumidityMetricMixin
):
    """Outdoor relative humidity sensor."""

    def __init__(
        self,
        hass: HomeAssistant,
        outdoor_temperature_sensor: str | None = None,
        outdoor_humidity_sensor: str | None = None,
        entry_id: str = "comfort",
    ) -> None:
        super().__init__(
            hass,
            "relative_humidity",
            outdoor_temperature_sensor,
            outdoor_humidity_sensor,
            entry_id,
        )

    @property
    def native_value(self):
        return self._get_outdoor_humidity()


class ComfortOutdoorAbsoluteHumiditySensor(
    ComfortOutdoorBaseSensor, AbsoluteHumidityMetricMixin
):
    """Outdoor absolute humidity sensor (reusable DRY metric)."""

    def __init__(
        self,
        hass: HomeAssistant,
        outdoor_temperature_sensor: str | None = None,
        outdoor_humidity_sensor: str | None = None,
        entry_id: str = "comfort",
    ) -> None:
        super().__init__(
            hass,
            "absolute_humidity",
            outdoor_temperature_sensor,
            outdoor_humidity_sensor,
            entry_id,
        )

    @property
    def native_value(self):
        temp = self._get_outdoor_temperature()
        hum = self._get_outdoor_humidity()
        if temp is not None and hum is not None:
            return calculate_absolute_humidity(temp, hum)
        return None


class ComfortOutdoorDewPointSensor(ComfortOutdoorBaseSensor, DewPointMetricMixin):  # type: ignore[misc]
    """Outdoor dew point sensor (reusable DRY metric)."""

    def __init__(
        self,
        hass: HomeAssistant,
        outdoor_temperature_sensor: str | None = None,
        outdoor_humidity_sensor: str | None = None,
        entry_id: str = "comfort",
    ) -> None:
        super().__init__(
            hass,
            "dew_point",
            outdoor_temperature_sensor,
            outdoor_humidity_sensor,
            entry_id,
        )

    @property
    def native_value(self):
        temp = self._get_outdoor_temperature()
        hum = self._get_outdoor_humidity()
        if temp is not None and hum is not None:
            return calculate_dew_point(temp, hum)
        return None
