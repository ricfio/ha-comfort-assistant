from __future__ import annotations

from ...coordinator import ComfortDataUpdateCoordinator
from ...helpers import format_value
from ...psychrometrics import calculate_absolute_humidity
from ..metrics import RelativeHumidityMetricMixin
from .base import ComfortAreaBaseSensor


class ComfortIndoorHumiditySensor(
    RelativeHumidityMetricMixin, ComfortAreaBaseSensor
):
    """Area indoor humidity sensor with indoor/outdoor RH and AH, delta, and dew point attributes."""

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

        ext_abs = None
        if data.outdoor_temperature is not None and data.outdoor_humidity is not None:
            ext_abs = calculate_absolute_humidity(
                data.outdoor_temperature, data.outdoor_humidity
            )
        elif data.humidity_absolute is not None and data.humidity_absolute_delta is not None:
            ext_abs = round(data.humidity_absolute - data.humidity_absolute_delta, 2)

        humidity_pillar = getattr(data, "humidity_pillar", None)
        if not humidity_pillar and data.evaluation:
            humidity_pillar = data.evaluation.humidity

        return {
            "humidity_indoor": data.humidity,
            "humidity_outdoor": data.outdoor_humidity,
            "absolute_humidity_indoor": data.humidity_absolute,
            "absolute_humidity_outdoor": ext_abs,
            "absolute_humidity_delta": format_value(
                data.humidity_absolute_delta, suffix=" g/m³", sign=True
            )
            if data.humidity_absolute_delta is not None
            else None,
            "absolute_humidity_delta_raw": data.humidity_absolute_delta,
            "temperature_indoor": data.temperature,
            "temperature_outdoor": data.outdoor_temperature,
            "dew_point_indoor": data.dew_point,
            "ventilation_effective": data.ventilation_advice == "ventilate",
            "status": status,
            "color": color_map.get(status, "grey"),
            "hex_color": hex_color_map.get(status, "#95a5a6"),
            "source_entity": data.humidity_entity_id,
            "score": humidity_pillar.score if humidity_pillar else None,
            "available": humidity_pillar.available if humidity_pillar else False,
            "details": humidity_pillar.details if humidity_pillar else None,
        }
