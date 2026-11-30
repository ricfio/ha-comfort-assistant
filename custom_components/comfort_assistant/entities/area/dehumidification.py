from __future__ import annotations

from ...const import DEFAULT_ENTRY_ID

from ...coordinator import ComfortDataUpdateCoordinator
from .base import ComfortAreaBaseSensor


class ComfortAreaDehumidificationSensor(ComfortAreaBaseSensor):
    """Area dehumidification sensor showing dehumidification on/off status and source entity."""

    _attr_icon = "mdi:air-humidifier"

    def __init__(
        self,
        coordinator: ComfortDataUpdateCoordinator,
        area_id: str,
        area_name: str,
        area_slug: str,
        entry_id: str = DEFAULT_ENTRY_ID,
    ) -> None:
        super().__init__(
            coordinator,
            area_id,
            area_name,
            area_slug,
            "dehumidification",
            entry_id=entry_id,
        )

    @property
    def native_value(self):
        data = self.area_data
        if not data:
            return None
        if not data.dehumidification_sensor_entity_id:
            return "not_configured"
        if data.dehumidification_on is True:
            return "on"
        if data.dehumidification_on is False:
            return "off"
        return "unknown"

    @property
    def extra_state_attributes(self):
        data = self.area_data
        if not data:
            return {}
        return {
            "dehumidification_on": data.dehumidification_on,
            "source_entity": data.dehumidification_sensor_entity_id,
        }
