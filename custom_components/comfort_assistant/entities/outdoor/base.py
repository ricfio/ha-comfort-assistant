from __future__ import annotations

from ...const import DEFAULT_ENTRY_ID

from collections.abc import Callable

from homeassistant.components.sensor import SensorEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.event import async_track_state_change_event

from ...const import DOMAIN, ENTITY_PREFIX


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
        weather_entity: str | None = None,
        entry_id: str = DEFAULT_ENTRY_ID,
    ) -> None:
        self.hass = hass
        self._sensor_type = sensor_type
        self._outdoor_temperature_sensor = outdoor_temperature_sensor
        self._outdoor_humidity_sensor = outdoor_humidity_sensor
        self._weather_entity = weather_entity
        self._entry_id = entry_id
        self._unsub: Callable[[], None] | None = None

        self._attr_translation_key = f"outdoor_{sensor_type}"
        self._attr_unique_id = f"{entry_id}_outdoor_{sensor_type}"
        self._attr_suggested_object_id = f"{ENTITY_PREFIX}_outdoor_{sensor_type}"
        self.entity_id = f"sensor.{self._attr_suggested_object_id}"

    @property
    def device_info(self):
        """Return device information for the outdoor weather/sensors device."""
        return {
            "identifiers": {(DOMAIN, f"{self._entry_id}_outdoor")},
            "translation_key": "outdoor_device",
            "manufacturer": "Comfort Assistant",
            "model": "Outdoor Comfort Engine",
        }

    def _get_outdoor_temperature(self) -> float | None:
        if self._outdoor_temperature_sensor:
            state = self.hass.states.get(self._outdoor_temperature_sensor)
            if state and state.state not in ("unknown", "unavailable"):
                try:
                    return float(state.state)
                except (ValueError, TypeError):
                    pass

        if self._weather_entity:
            weather_state = self.hass.states.get(self._weather_entity)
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

        if self._weather_entity:
            weather_state = self.hass.states.get(self._weather_entity)
            if weather_state and weather_state.state not in ("unknown", "unavailable"):
                try:
                    hum_val = weather_state.attributes.get("humidity")
                    if hum_val is not None:
                        return float(hum_val)
                except (ValueError, TypeError, AttributeError):
                    pass
        return None

    async def async_added_to_hass(self) -> None:
        entities_to_track = []
        if self._weather_entity:
            entities_to_track.append(self._weather_entity)
        if self._outdoor_temperature_sensor:
            entities_to_track.append(self._outdoor_temperature_sensor)
        if self._outdoor_humidity_sensor:
            entities_to_track.append(self._outdoor_humidity_sensor)

        if entities_to_track:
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
