from __future__ import annotations

from ...const import DEFAULT_ENTRY_ID

from homeassistant.const import EntityCategory

from ...coordinator import ComfortDataUpdateCoordinator
from ...engine import (
    AreaAdvice,
    WindowAdvice,
    HeatingAdvice,
    CoolingAdvice,
    DehumidificationAdvice,
)
from .base import ComfortAreaBaseSensor


class ComfortAreaAdviceSensor(ComfortAreaBaseSensor):
    """Area advice sensor with imperative state and advice attributes."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(
        self,
        coordinator: ComfortDataUpdateCoordinator,
        area_id: str,
        area_name: str,
        area_slug: str,
        entry_id: str = DEFAULT_ENTRY_ID,
    ) -> None:
        super().__init__(
            coordinator, area_id, area_name, area_slug, "advice", entry_id=entry_id
        )

    @property
    def native_value(self) -> str | None:
        data = self.area_data
        if not data or not isinstance(data.advice, AreaAdvice):
            return None
        return data.advice.action

    @property
    def icon(self) -> str:
        data = self.area_data
        if data and isinstance(data.advice, AreaAdvice):
            if data.advice.heating == HeatingAdvice.HEATING:
                return "mdi:fire"
            if data.advice.cooling == CoolingAdvice.COOLING:
                return "mdi:snowflake"
            if data.advice.dehumidification == DehumidificationAdvice.DEHUMIDIFICATION:
                return "mdi:water-percent"
            advice = data.advice.window_advice
            if advice == WindowAdvice.CLOSE:
                return "mdi:window-closed-variant"
            elif advice == WindowAdvice.OPEN:
                return "mdi:window-open-variant"
            elif advice == WindowAdvice.OK:
                return "mdi:check-circle-outline"
        return "mdi:help-circle-outline"

    @property
    def extra_state_attributes(self) -> dict[str, str | int]:
        data = self.area_data
        if not data or not isinstance(data.advice, AreaAdvice):
            return {
                "window_advice": "unknown",
                "heating": "unknown",
                "cooling": "unknown",
                "dehumidification": "unknown",
                "ventilation": "unknown",
                "count": 0,
                "suggested_action": "unknown",
            }
        return {
            "window_advice": data.advice.window_advice.value,
            "heating": data.advice.heating.value,
            "cooling": data.advice.cooling.value,
            "dehumidification": data.advice.dehumidification.value,
            "ventilation": data.advice.ventilation.value,
            "count": data.advice.count,
            "suggested_action": data.suggested_action or "unknown",
        }
