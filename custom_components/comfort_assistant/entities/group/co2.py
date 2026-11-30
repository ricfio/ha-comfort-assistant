from __future__ import annotations

from ...const import DEFAULT_ENTRY_ID

from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.const import UnitOfRatio

from ...coordinator import ComfortDataUpdateCoordinator
from .base import ComfortGroupSensorBase


class ComfortGroupCo2Sensor(ComfortGroupSensorBase):
    """Home CO₂ sensor averaging configured per-area CO₂ readings."""

    _attr_device_class = SensorDeviceClass.CO2
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UnitOfRatio.PARTS_PER_MILLION
    _attr_icon = "mdi:molecule-co2"
    _data_field = "co2_ppm"

    def __init__(
        self,
        coordinator: ComfortDataUpdateCoordinator,
        area_ids: list[str],
        entry_id: str = DEFAULT_ENTRY_ID,
        entry_title: str = "Home",
    ) -> None:
        super().__init__(
            coordinator,
            area_ids,
            "co2",
            entry_id=entry_id,
            entry_title=entry_title,
        )
