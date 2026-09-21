from __future__ import annotations

from homeassistant.core import HomeAssistant

from ...engine import evaluate_temperature_status
from ..metrics import TemperatureMetricMixin
from .base import ComfortGroupSensorBase


class ComfortGroupTemperatureSensor(TemperatureMetricMixin, ComfortGroupSensorBase):  # type: ignore[misc]
    """Group aggregated temperature sensor with comfort status and outdoor delta."""

    _attr_icon = "mdi:home-thermometer"

    def __init__(
        self,
        hass: HomeAssistant,
        area_slugs: list[str],
        entry_id: str = "comfort",
        entry_title: str = "Home",
    ) -> None:
        super().__init__(
            hass, area_slugs, "temperature", entry_id=entry_id, entry_title=entry_title
        )

    @property
    def extra_state_attributes(self):
        val = self.native_value
        if val is not None:
            status = evaluate_temperature_status(val)
            color_map = {
                "cold": "blue",
                "comfortable": "green",
                "hot": "red",
                "unknown": "grey",
            }
            hex_map = {
                "cold": "#3498db",
                "comfortable": "#2ecc71",
                "hot": "#e74c3c",
                "unknown": "#95a5a6",
            }
            outdoor_state = self.hass.states.get("sensor.comfort_outdoor_temperature")
            outdoor_temperature = None
            if outdoor_state and outdoor_state.state not in ("unknown", "unavailable"):
                try:
                    outdoor_temperature = float(outdoor_state.state)
                except (ValueError, TypeError):
                    pass
            return {
                "status": status,
                "color": color_map.get(status, "grey"),
                "hex_color": hex_map.get(status, "#95a5a6"),
                "outdoor_temperature": outdoor_temperature,
                "temperature_delta_outdoor": round(val - outdoor_temperature, 2)
                if outdoor_temperature is not None
                else None,
            }
        return {}
