from __future__ import annotations

from ...const import DEFAULT_ENTRY_ID

from ...coordinator import ComfortDataUpdateCoordinator
from .base import ComfortAreaBaseSensor


class ComfortAreaPresenceSensor(ComfortAreaBaseSensor):
    """Area presence sensor showing presence detected/clear status and source entity."""

    _attr_icon = "mdi:motion-sensor"

    def __init__(
        self,
        coordinator: ComfortDataUpdateCoordinator,
        area_id: str,
        area_name: str,
        area_slug: str,
        entry_id: str = DEFAULT_ENTRY_ID,
    ) -> None:
        super().__init__(
            coordinator, area_id, area_name, area_slug, "presence", entry_id=entry_id
        )

    @property
    def native_value(self):
        data = self.area_data
        if not data:
            return None
        if not data.presence_sensor_entity_id:
            return "not_configured"
        if data.presence_detected is True:
            return "detected"
        if data.presence_detected is False:
            return "clear"
        return "unknown"

    @property
    def extra_state_attributes(self):
        data = self.area_data
        if not data:
            return {}
        return {
            "presence_detected": data.presence_detected,
            "source_entity": data.presence_sensor_entity_id,
        }
