from __future__ import annotations

from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.const import CONCENTRATION_PARTS_PER_MILLION

from ...coordinator import ComfortDataUpdateCoordinator
from .base import ComfortAreaBaseSensor


class ComfortAreaCo2Sensor(ComfortAreaBaseSensor):
    """Area CO2 sensor showing CO2 concentration in ppm and status."""

    _attr_device_class = SensorDeviceClass.CO2
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = CONCENTRATION_PARTS_PER_MILLION
    _attr_icon = "mdi:molecule-co2"

    def __init__(
        self,
        coordinator: ComfortDataUpdateCoordinator,
        area_id: str,
        area_name: str,
        area_slug: str,
        entry_id: str = "comfort",
    ) -> None:
        super().__init__(
            coordinator, area_id, area_name, area_slug, "co2", entry_id=entry_id
        )

    @property
    def native_value(self):
        data = self.area_data
        if not data or not data.co2_sensor_entity_id:
            return None
        return data.co2_ppm

    @property
    def extra_state_attributes(self):
        data = self.area_data
        if not data:
            return {}
        return {
            "co2_ppm": data.co2_ppm,
            "source_entity": data.co2_sensor_entity_id,
            "co2_status": data.co2_status,
        }
