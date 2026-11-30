from __future__ import annotations

from ...const import DEFAULT_ENTRY_ID

from homeassistant.core import HomeAssistant

from ..metrics import TemperatureMetricMixin
from .base import ComfortOutdoorBaseSensor


class ComfortOutdoorTemperatureSensor(TemperatureMetricMixin, ComfortOutdoorBaseSensor):  # type: ignore[misc]
    """Outdoor temperature sensor."""

    _attr_icon = "mdi:thermometer"

    def __init__(
        self,
        hass: HomeAssistant,
        outdoor_temperature_sensor: str | None = None,
        outdoor_humidity_sensor: str | None = None,
        weather_entity: str | None = None,
        entry_id: str = DEFAULT_ENTRY_ID,
    ) -> None:
        super().__init__(
            hass,
            "temperature",
            outdoor_temperature_sensor,
            outdoor_humidity_sensor,
            weather_entity,
            entry_id,
        )

    @property
    def native_value(self):
        return self._get_outdoor_temperature()
