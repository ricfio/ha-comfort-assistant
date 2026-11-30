from __future__ import annotations

from ...const import DEFAULT_ENTRY_ID

from ...coordinator import ComfortDataUpdateCoordinator
from .base import ComfortAreaBaseSensor


class ComfortAreaHeatingSensor(ComfortAreaBaseSensor):
    """Area heating sensor showing heating on/off status and source entity."""

    _attr_icon = "mdi:radiator"

    def __init__(
        self,
        coordinator: ComfortDataUpdateCoordinator,
        area_id: str,
        area_name: str,
        area_slug: str,
        entry_id: str = DEFAULT_ENTRY_ID,
    ) -> None:
        super().__init__(
            coordinator, area_id, area_name, area_slug, "heating", entry_id=entry_id
        )

    @property
    def native_value(self):
        data = self.area_data
        if not data:
            return None
        if not data.heating_sensor_entity_id:
            return "not_configured"
        if data.heating_on is True:
            return "on"
        if data.heating_on is False:
            return "off"
        return "unknown"

    @property
    def extra_state_attributes(self):
        data = self.area_data
        if not data:
            return {}
        return {
            "heating_on": data.heating_on,
            "source_entity": data.heating_sensor_entity_id,
        }
