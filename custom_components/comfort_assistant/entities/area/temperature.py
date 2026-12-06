from __future__ import annotations

from ...const import DEFAULT_ENTRY_ID

from ...coordinator import ComfortDataUpdateCoordinator
from ...helpers import format_value
from ..metrics import TemperatureMetricMixin
from .base import ComfortAreaBaseSensor


class ComfortAreaTemperatureSensor(TemperatureMetricMixin, ComfortAreaBaseSensor):  # type: ignore[misc]
    """Area temperature sensor with delta, status, and color attributes."""

    _attr_icon = "mdi:thermometer"

    def __init__(
        self,
        coordinator: ComfortDataUpdateCoordinator,
        area_id: str,
        area_name: str,
        area_slug: str,
        entry_id: str = DEFAULT_ENTRY_ID,
    ) -> None:
        super().__init__(
            coordinator, area_id, area_name, area_slug, "temperature", entry_id=entry_id
        )

    @property
    def native_value(self):
        data = self.area_data
        return data.temperature if data else None

    @property
    def extra_state_attributes(self):
        data = self.area_data
        if not data:
            return {}
        status = data.temperature_status
        thermal_pillar = data.evaluation.thermal if data.evaluation else None
        color_map = {
            "cold": "blue",
            "comfortable": "green",
            "hot": "red",
            "unknown": "grey",
        }
        return {
            "delta": format_value(data.temperature_delta, suffix="°C", sign=True),
            "status": status,
            "color": color_map.get(status, "grey"),
            "source_entity": data.temperature_entity_id,
            "score": thermal_pillar.score if thermal_pillar else None,
            "model": (thermal_pillar.details.get("model") if thermal_pillar else None),
            "pmv": thermal_pillar.details.get("pmv") if thermal_pillar else None,
            "ppd": thermal_pillar.details.get("ppd") if thermal_pillar else None,
            **self.measurement_trend_attributes("temperature"),
        }
