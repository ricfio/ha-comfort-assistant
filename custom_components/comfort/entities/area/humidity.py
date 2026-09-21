from __future__ import annotations

from ...coordinator import ComfortDataUpdateCoordinator
from ..metrics import RelativeHumidityMetricMixin
from .base import ComfortAreaBaseSensor


class ComfortAreaHumiditySensor(RelativeHumidityMetricMixin, ComfortAreaBaseSensor):  # type: ignore[misc]
    """Area relative humidity sensor with status and color attributes."""

    def __init__(
        self,
        coordinator: ComfortDataUpdateCoordinator,
        area_id: str,
        area_name: str,
        area_slug: str,
        entry_id: str = "comfort",
    ) -> None:
        super().__init__(
            coordinator,
            area_id,
            area_name,
            area_slug,
            "relative_humidity",
            entry_id=entry_id,
        )

    @property
    def native_value(self):
        data = self.area_data
        return data.humidity if data else None

    @property
    def extra_state_attributes(self):
        data = self.area_data
        if not data:
            return {}
        status = data.humidity_status
        color_map = {
            "dry": "amber",
            "comfortable": "green",
            "humid": "blue",
            "unknown": "grey",
        }
        hex_color_map = {
            "dry": "#f39c12",
            "comfortable": "#2ecc71",
            "humid": "#3498db",
            "unknown": "#95a5a6",
        }
        return {
            "status": status,
            "color": color_map.get(status, "grey"),
            "hex_color": hex_color_map.get(status, "#95a5a6"),
            "source_entity": data.humidity_entity_id,
        }
