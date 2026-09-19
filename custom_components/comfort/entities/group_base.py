from __future__ import annotations

from homeassistant.components.sensor import SensorEntity
from homeassistant.core import HomeAssistant

from ..const import DOMAIN

class ComfortBaseGroupSensor(SensorEntity):
    """Base class for Comfort Assistant group sensors."""

    _attr_has_entity_name = True

    @property
    def device_info(self):
        """Return device information for the Comfort Assistant."""
        return {
            "identifiers": {(DOMAIN, self._entry_id)},
            "name": f"Indoor Comfort",
            "manufacturer": "Comfort Assistant",
            "model": "Group Comfort Engine",
        }
