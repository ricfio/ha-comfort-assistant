from __future__ import annotations

from ...const import DEFAULT_ENTRY_ID

from ...coordinator import ComfortDataUpdateCoordinator
from .base import ComfortAreaBaseSensor


class ComfortAreaWindowSensor(ComfortAreaBaseSensor):
    """Area window sensor showing window open/closed status and source entity."""

    _attr_icon = "mdi:window-open-variant"

    def __init__(
        self,
        coordinator: ComfortDataUpdateCoordinator,
        area_id: str,
        area_name: str,
        area_slug: str,
        entry_id: str = DEFAULT_ENTRY_ID,
    ) -> None:
        super().__init__(
            coordinator, area_id, area_name, area_slug, "window", entry_id=entry_id
        )

    @property
    def native_value(self):
        data = self.area_data
        if not data:
            return None
        if not data.window_sensor_entity_id:
            return "not_configured"
        if data.window_open is True:
            return "open"
        if data.window_open is False:
            return "closed"
        return "unknown"

    @property
    def extra_state_attributes(self):
        data = self.area_data
        if not data:
            return {}
        return {
            "window_open": data.window_open,
            "source_entity": data.window_sensor_entity_id,
        }
