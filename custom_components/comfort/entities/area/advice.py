from __future__ import annotations

from homeassistant.components.sensor import SensorStateClass
from homeassistant.const import EntityCategory

from ...coordinator import ComfortDataUpdateCoordinator
from ...engine import AreaAdvice, WindowAdvice
from .base import ComfortAreaBaseSensor


class ComfortAreaAdviceSensor(ComfortAreaBaseSensor):
    """Area advice summary sensor with count native value and window_advice attribute."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(
        self,
        coordinator: ComfortDataUpdateCoordinator,
        area_id: str,
        area_name: str,
        area_slug: str,
        entry_id: str = "comfort",
    ) -> None:
        super().__init__(
            coordinator, area_id, area_name, area_slug, "advice", entry_id=entry_id
        )

    @property
    def native_value(self) -> int | None:
        data = self.area_data
        if not data or not isinstance(data.advice, AreaAdvice):
            return None
        return data.advice.count

    @property
    def icon(self) -> str:
        data = self.area_data
        if data and isinstance(data.advice, AreaAdvice):
            advice = data.advice.window_advice
            if advice == WindowAdvice.CLOSE:
                return "mdi:window-closed-variant"
            elif advice == WindowAdvice.OPEN:
                return "mdi:window-open-variant"
            elif advice == WindowAdvice.OK:
                return "mdi:check-circle-outline"
        return "mdi:help-circle-outline"

    @property
    def extra_state_attributes(self) -> dict[str, str]:
        data = self.area_data
        if not data or not isinstance(data.advice, AreaAdvice):
            return {"window_advice": "unknown"}
        return {"window_advice": data.advice.window_advice.value}
