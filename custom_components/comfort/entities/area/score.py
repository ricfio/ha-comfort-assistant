from __future__ import annotations

from homeassistant.components.sensor import SensorStateClass

from ...coordinator import ComfortDataUpdateCoordinator
from .base import ComfortAreaBaseSensor


class ComfortAreaScoreSensor(ComfortAreaBaseSensor):
    """Area comfort score sensor with 0-100 native value, level, pillars, and safety attributes."""

    _attr_icon = "mdi:gauge"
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
            coordinator, area_id, area_name, area_slug, "score", entry_id=entry_id
        )

    @property
    def native_value(self) -> int | None:
        data = self.area_data
        if not data:
            return None
        return data.score

    @property
    def extra_state_attributes(self) -> dict:
        data = self.area_data
        if not data or not data.evaluation:
            return {}
        ev = data.evaluation
        return {
            "level": ev.level.value,
            "score_raw": ev.score_raw,
            "confidence": ev.confidence,
            "thermal": {
                "score": ev.thermal.score,
                "available": ev.thermal.available,
                "status": ev.thermal.status,
                "details": ev.thermal.details,
            },
            "humidity": {
                "score": ev.humidity.score,
                "available": ev.humidity.available,
                "status": ev.humidity.status,
                "details": ev.humidity.details,
            },
            "air_quality": {
                "score": ev.air_quality.score,
                "available": ev.air_quality.available,
                "status": ev.air_quality.status,
                "details": ev.air_quality.details,
            },
            "safety": {
                "mold_risk": ev.safety.mold_risk.value
                if hasattr(ev.safety.mold_risk, "value")
                else str(ev.safety.mold_risk),
                "mold_exposure": ev.safety.mold_exposure,
                "condensation_margin": ev.safety.condensation_margin,
                "applied_cap": ev.safety.applied_cap,
            },
            "issues": ev.issues,
            "suggested_action": ev.suggested_action,
        }
