from __future__ import annotations

from homeassistant.const import EntityCategory

from ...coordinator import ComfortDataUpdateCoordinator
from .base import ComfortAreaBaseSensor


class ComfortAreaAlertsSensor(ComfortAreaBaseSensor):
    """Area alerts summary sensor with boolean flag attributes and message state."""

    _attr_icon = "mdi:alert-circle"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(
        self,
        coordinator: ComfortDataUpdateCoordinator,
        area_id: str,
        area_name: str,
        area_slug: str,
        entry_id: str = "comfort",
    ) -> None:
        super().__init__(
            coordinator, area_id, area_name, area_slug, "alerts", entry_id=entry_id
        )

    @property
    def native_value(self):
        data = self.area_data
        if not data or not data.alerts:
            return "unknown"
        return data.alerts.get("message", "Nessun allarme")

    @property
    def extra_state_attributes(self):
        data = self.area_data
        if not data or not data.alerts:
            return {}
        attrs = dict(data.alerts)
        attrs.pop("message", None)
        return attrs
