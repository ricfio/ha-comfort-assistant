from __future__ import annotations

from ...coordinator import ComfortDataUpdateCoordinator
from .base import ComfortAreaBaseSensor


class ComfortAreaActionsSensor(ComfortAreaBaseSensor):
    """Area actions summary sensor with independent boolean action flags and message."""

    def __init__(
        self,
        coordinator: ComfortDataUpdateCoordinator,
        area_id: str,
        area_name: str,
        area_slug: str,
        entry_id: str = "comfort",
    ) -> None:
        super().__init__(
            coordinator, area_id, area_name, area_slug, "actions", entry_id=entry_id
        )

    @property
    def native_value(self):
        data = self.area_data
        return data.status if data else "unknown"

    @property
    def icon(self):
        data = self.area_data
        return data.icon if data else "mdi:head-lightbulb-outline"

    @property
    def extra_state_attributes(self):
        data = self.area_data
        if not data or not data.actions:
            return {}
        attrs = dict(data.actions)
        attrs.pop("message", None)
        return attrs
