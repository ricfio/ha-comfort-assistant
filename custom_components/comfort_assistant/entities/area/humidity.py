from __future__ import annotations

from ...const import DEFAULT_ENTRY_ID

from ...coordinator import ComfortDataUpdateCoordinator
from ...helpers import format_value
from ..metrics import HumidityMetricMixin
from .base import ComfortAreaBaseSensor


class ComfortIndoorHumiditySensor(  # type: ignore[misc]
    HumidityMetricMixin, ComfortAreaBaseSensor
):
    """Area indoor humidity sensor with delta, dew point, and status attributes."""

    def __init__(
        self,
        coordinator: ComfortDataUpdateCoordinator,
        area_id: str,
        area_name: str,
        area_slug: str,
        entry_id: str = DEFAULT_ENTRY_ID,
    ) -> None:
        super().__init__(
            coordinator,
            area_id,
            area_name,
            area_slug,
            "humidity",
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
        humidity_pillar = getattr(data, "humidity_pillar", None)
        if not humidity_pillar and data.evaluation:
            humidity_pillar = data.evaluation.humidity

        return {
            "delta": format_value(
                data.humidity_absolute_delta, suffix=" g/m³", sign=True
            )
            if data.humidity_absolute_delta is not None
            else None,
            "dew_point": format_value(data.dew_point, suffix="°C"),
            "ventilation_effective": data.ventilation_advice == "ventilate",
            "status": status,
            "color": color_map.get(status, "grey"),
            "source_entity": data.humidity_entity_id,
            **self.measurement_trend_attributes("humidity"),
            "score": humidity_pillar.score if humidity_pillar else None,
            "model": (
                humidity_pillar.details.get("model") if humidity_pillar else None
            ),
            "rh_score": (
                humidity_pillar.details.get("rh_score") if humidity_pillar else None
            ),
            "dp_score": (
                humidity_pillar.details.get("dp_score") if humidity_pillar else None
            ),
        }
