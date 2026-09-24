from __future__ import annotations

from collections.abc import Callable

from homeassistant.components.sensor import SensorEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.event import async_track_state_change_event

from ...const import DOMAIN


class ComfortBaseGroupSensor(SensorEntity):
    """Base class for Comfort Assistant group sensors."""

    _attr_has_entity_name = True

    @property
    def device_info(self):
        """Return device information for the Comfort Assistant."""
        return {
            "identifiers": {(DOMAIN, self._entry_id)},
            "name": "Indoor Comfort",
            "manufacturer": "Comfort Assistant",
            "model": "Group Comfort Engine",
        }


class ComfortGroupSensorBase(ComfortBaseGroupSensor):
    """Base class for home/group aggregated sensors."""

    _attr_should_poll = False

    def __init__(
        self,
        hass: HomeAssistant,
        area_slugs: list[str],
        sensor_type: str,
        entry_id: str = "comfort",
        entry_title: str = "Home",
    ) -> None:
        self.hass = hass
        self._area_slugs = area_slugs
        self.sensor_type = sensor_type
        self._entry_id = entry_id
        self._entry_title = entry_title
        self._unsub: Callable[[], None] | None = None
        self._attr_unique_id = f"{entry_id}_home_{sensor_type}"
        self._attr_translation_key = f"home_{sensor_type}"
        self._attr_suggested_object_id = f"comfort_home_{sensor_type}"
        self.entity_id = f"sensor.comfort_home_{sensor_type}"

    @property
    def native_value(self):
        values = []
        for slug in self._area_slugs:
            entity_id = f"sensor.comfort_{slug}_{self.sensor_type}"
            state = self.hass.states.get(entity_id)
            if state and state.state not in ("unknown", "unavailable"):
                try:
                    values.append(float(state.state))
                except (ValueError, TypeError):
                    pass
        if not values:
            return None
        return round(sum(values) / len(values), 2)

    async def async_added_to_hass(self) -> None:
        entities_to_track = [
            f"sensor.comfort_{slug}_{self.sensor_type}" for slug in self._area_slugs
        ]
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
