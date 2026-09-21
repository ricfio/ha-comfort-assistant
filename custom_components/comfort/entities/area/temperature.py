from __future__ import annotations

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
        entry_id: str = "comfort",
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
        color_map = {
            "cold": "blue",
            "comfortable": "green",
            "hot": "red",
            "unknown": "grey",
        }
        hex_color_map = {
            "cold": "#3498db",
            "comfortable": "#2ecc71",
            "hot": "#e74c3c",
            "unknown": "#95a5a6",
        }
        return {
            "delta": format_value(data.temperature_delta, suffix="°C", sign=True),
            "status": status,
            "color": color_map.get(status, "grey"),
            "hex_color": hex_color_map.get(status, "#95a5a6"),
            "source_entity": data.temperature_entity_id,
        }
