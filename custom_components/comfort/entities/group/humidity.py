from __future__ import annotations

from homeassistant.core import HomeAssistant

from ...engine import evaluate_humidity_status
from ..metrics import RelativeHumidityMetricMixin
from .base import ComfortGroupSensorBase


class ComfortGroupRelativeHumiditySensor(  # type: ignore[misc]
    RelativeHumidityMetricMixin, ComfortGroupSensorBase
):
    """Group aggregated relative humidity sensor with comfort status."""

    def __init__(
        self,
        hass: HomeAssistant,
        area_slugs: list[str],
        entry_id: str = "comfort",
        entry_title: str = "Home",
    ) -> None:
        super().__init__(
            hass,
            area_slugs,
            "relative_humidity",
            entry_id=entry_id,
            entry_title=entry_title,
        )

    @property
    def extra_state_attributes(self):
        val = self.native_value
        if val is not None:
            status = evaluate_humidity_status(val)
            color_map = {
                "dry": "amber",
                "comfortable": "green",
                "humid": "blue",
                "unknown": "grey",
            }
            hex_map = {
                "dry": "#f39c12",
                "comfortable": "#2ecc71",
                "humid": "#3498db",
                "unknown": "#95a5a6",
            }
            return {
                "status": status,
                "color": color_map.get(status, "grey"),
                "hex_color": hex_map.get(status, "#95a5a6"),
            }
        return {}
