from __future__ import annotations

from ...const import DEFAULT_ENTRY_ID

from homeassistant.components.sensor import SensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.device_registry import ChildDeviceInfo, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from ...const import DOMAIN, ENTITY_PREFIX, YAML_ENTRY_ID
from ...coordinator import ComfortDataUpdateCoordinator


def area_device_info(
    hass: HomeAssistant, entry_id: str, area_name: str, area_slug: str
) -> DeviceInfo | ChildDeviceInfo:
    """Return device information for an area device.

    Shared by the area sensors and the per-area threshold numbers, so
    both register on the same child device. YAML entities have no config
    entry parent, so retain their standalone device information.
    """
    identifiers = {(DOMAIN, f"{entry_id}_{area_slug}")}
    if entry_id == YAML_ENTRY_ID:
        return DeviceInfo(
            identifiers=identifiers,
            translation_key="area_device",
            translation_placeholders={"area_name": area_name},
            manufacturer="Comfort Assistant",
            model="Area Comfort Engine",
            suggested_area=area_name,
        )

    parent_device_id = dr.async_get_device_id_by_identifier(
        hass,
        (DOMAIN, f"{entry_id}_indoor"),
        config_entry_id=entry_id,
    )
    return ChildDeviceInfo(
        identifiers=identifiers,
        parent_device_id=parent_device_id,
        suggested_area=area_name,
        translation_key="area_device",
        translation_placeholders={"area_name": area_name},
    )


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
        entry_id: str = DEFAULT_ENTRY_ID,
    ) -> None:
        super().__init__(coordinator)
        self._area_id = area_id
        self._area_name = area_name
        self._area_slug = area_slug
        self._sensor_type = sensor_type
        self._entry_id = entry_id
        self._attr_translation_key = sensor_type
        self._attr_unique_id = f"{entry_id}_{area_slug}_{sensor_type}"
        self._attr_suggested_object_id = f"{ENTITY_PREFIX}_{area_slug}_{sensor_type}"
        self.entity_id = f"sensor.{self._attr_suggested_object_id}"

    @property
    def device_info(self):
        """Return device information for the room/area device."""
        return area_device_info(
            self.hass, self._entry_id, self._area_name, self._area_slug
        )

    @property
    def area_id(self) -> str:
        return self._area_id

    @property
    def area_data(self):
        if not self.coordinator.data:
            return None
        return self.coordinator.data.get(self._area_id)

    def measurement_trend_attributes(self, metric: str) -> dict[str, float | None]:
        """Return configured change and average-rate attributes for a measurement."""
        data = self.area_data
        if not data:
            return {}
        attributes = {}
        for window in self.coordinator.trend_windows:
            key = f"{metric}_{window}m"
            attributes[f"change_{window}m"] = data.measurement_changes.get(key)
            attributes[f"trend_{window}m"] = data.measurement_trends.get(key)
        return attributes
