from __future__ import annotations

from homeassistant.components.sensor import SensorEntity
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from ...const import DOMAIN
from ...coordinator import ComfortDataUpdateCoordinator


class ComfortAreaBaseSensor(
    CoordinatorEntity[ComfortDataUpdateCoordinator], SensorEntity
):
    """Base class for area-level comfort sensors using centralized coordinator."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: ComfortDataUpdateCoordinator,
        area_id: str,
        area_name: str,
        area_slug: str,
        sensor_type: str,
        entry_id: str = "comfort",
    ) -> None:
        super().__init__(coordinator)
        self._area_id = area_id
        self._area_name = area_name
        self._area_slug = area_slug
        self._sensor_type = sensor_type
        self._entry_id = entry_id
        self._attr_translation_key = sensor_type
        self._attr_unique_id = f"{entry_id}_{area_slug}_{sensor_type}"
        self._attr_suggested_object_id = f"{DOMAIN}_{area_slug}_{sensor_type}"
        self.entity_id = f"sensor.{self._attr_suggested_object_id}"

    @property
    def device_info(self):
        """Return device information for the room/area device."""
        return {
            "identifiers": {(DOMAIN, f"{self._entry_id}_{self._area_slug}")},
            "name": f"Area {self._area_name} Comfort",
            "manufacturer": "Comfort Assistant",
            "model": "Area Comfort Engine",
            "via_device": (DOMAIN, f"{self._entry_id}_indoor"),
            "suggested_area": self._area_name,
        }

    @property
    def area_id(self) -> str:
        return self._area_id

    @property
    def area_data(self):
        if not self.coordinator.data:
            return None
        return self.coordinator.data.get(self._area_id)
