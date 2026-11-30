from __future__ import annotations

from ...const import DEFAULT_ENTRY_ID

from homeassistant.const import EntityCategory
from homeassistant.components.sensor import SensorStateClass

from ...coordinator import ComfortDataUpdateCoordinator
from ...engine import AreaAlerts
from .base import ComfortGroupSensorBase


class ComfortGroupAlertsSensor(ComfortGroupSensorBase):
    """Group alerts summary sensor with total count native value and per-area count attributes."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_state_class = SensorStateClass.MEASUREMENT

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
            "alerts",
            entry_id=entry_id,
            entry_title=entry_title,
        )

    @property
    def native_value(self) -> int:
        data = self.coordinator.data
        if not data:
            return 0
        total = 0
        for area_id in self._area_ids:
            area_data = data.get(area_id)
            if area_data is None:
                continue
            alerts = getattr(area_data, "alerts", None)
            if isinstance(alerts, AreaAlerts):
                total += alerts.count
        return total

    @property
    def icon(self) -> str:
        if self.native_value > 0:
            return "mdi:alert-circle"
        return "mdi:alert-circle-check"

    @property
    def extra_state_attributes(self) -> dict[str, int]:
        data = self.coordinator.data
        if not data:
            return {}
        attributes: dict[str, int] = {}
        for area_id in self._area_ids:
            area_data = data.get(area_id)
            if area_data is None:
                continue
            alerts = getattr(area_data, "alerts", None)
            if isinstance(alerts, AreaAlerts):
                attributes[area_data.area_slug] = alerts.count
        return attributes
