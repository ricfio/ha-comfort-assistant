from __future__ import annotations

from homeassistant.components.sensor import SensorEntity
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from ...const import DOMAIN
from ...coordinator import ComfortDataUpdateCoordinator


class ComfortBaseGroupSensor(SensorEntity):
    """Base class for Comfort Assistant group sensors."""

    _attr_has_entity_name = True

    @property
    def device_info(self):
        """Return device information for the Indoor Comfort device."""
        return {
            "identifiers": {(DOMAIN, f"{self._entry_id}_indoor")},
            "name": "Indoor Comfort",
            "manufacturer": "Comfort Assistant",
            "model": "Group Comfort Engine",
            "via_device": (DOMAIN, self._entry_id),
        }


class ComfortGroupSensorBase(
    CoordinatorEntity[ComfortDataUpdateCoordinator], ComfortBaseGroupSensor
):
    """Base class for home/group aggregated sensors.

    Averages one metric across the monitored areas, reading the values
    computed by the shared coordinator instead of scraping the area
    entities by entity id (which breaks when an entity is renamed).
    """

    _data_field: str
    """Name of the AreaComfortData field aggregated by the sensor."""

    def __init__(
        self,
        coordinator: ComfortDataUpdateCoordinator,
        area_ids: list[str],
        sensor_type: str,
        entry_id: str = "comfort",
        entry_title: str = "Home",
    ) -> None:
        super().__init__(coordinator)
        self._area_ids = area_ids
        self.sensor_type = sensor_type
        self._entry_id = entry_id
        self._entry_title = entry_title
        self._attr_unique_id = f"{entry_id}_home_{sensor_type}"
        self._attr_translation_key = f"home_{sensor_type}"
        self._attr_suggested_object_id = f"comfort_home_{sensor_type}"
        self.entity_id = f"sensor.comfort_home_{sensor_type}"

    @property
    def native_value(self):
        data = self.coordinator.data
        if not data:
            return None
        values = []
        for area_id in self._area_ids:
            area_data = data.get(area_id)
            if area_data is None:
                continue
            value = getattr(area_data, self._data_field)
            if value is not None:
                values.append(float(value))
        if not values:
            return None
        return round(sum(values) / len(values), 2)
