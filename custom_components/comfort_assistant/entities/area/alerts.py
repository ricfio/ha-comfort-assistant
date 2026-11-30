from __future__ import annotations

from ...const import DEFAULT_ENTRY_ID

from homeassistant.const import EntityCategory
from homeassistant.components.sensor import SensorStateClass

from ...coordinator import ComfortDataUpdateCoordinator
from ...engine import AreaAlerts
from .base import ComfortAreaBaseSensor


class ComfortAreaAlertsSensor(ComfortAreaBaseSensor):
    """Area alerts summary sensor with count native value and dimension status attributes."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(
        self,
        coordinator: ComfortDataUpdateCoordinator,
        area_id: str,
        area_name: str,
        area_slug: str,
        entry_id: str = DEFAULT_ENTRY_ID,
    ) -> None:
        super().__init__(
            coordinator, area_id, area_name, area_slug, "alerts", entry_id=entry_id
        )

    @property
    def native_value(self) -> int:
        data = self.area_data
        if not data or not isinstance(data.alerts, AreaAlerts):
            return 0
        return data.alerts.count

    @property
    def icon(self) -> str:
        data = self.area_data
        if data and isinstance(data.alerts, AreaAlerts) and data.alerts.count > 0:
            return "mdi:alert-circle"
        return "mdi:alert-circle-check"

    @property
    def extra_state_attributes(self) -> dict[str, str]:
        data = self.area_data
        if not data or not isinstance(data.alerts, AreaAlerts):
            return {
                "temperature": "unknown",
                "humidity": "unknown",
                "mold_risk": "unknown",
                "ventilation": "unknown",
            }
        return {
            "temperature": data.alerts.temperature.value,
            "humidity": data.alerts.humidity.value,
            "mold_risk": data.alerts.mold_risk.value,
            "ventilation": data.alerts.ventilation.value,
        }
