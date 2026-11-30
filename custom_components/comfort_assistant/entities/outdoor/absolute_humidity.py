from __future__ import annotations

from ...const import DEFAULT_ENTRY_ID

from homeassistant.core import HomeAssistant

from ...psychrometrics import calculate_absolute_humidity
from ..metrics import AbsoluteHumidityMetricMixin
from .base import ComfortOutdoorBaseSensor


class ComfortOutdoorAbsoluteHumiditySensor(
    AbsoluteHumidityMetricMixin, ComfortOutdoorBaseSensor
):
    """Outdoor absolute humidity sensor (reusable DRY metric)."""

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
            "absolute_humidity",
            outdoor_temperature_sensor,
            outdoor_humidity_sensor,
            weather_entity,
            entry_id,
        )

    @property
    def native_value(self):
        temp = self._get_outdoor_temperature()
        hum = self._get_outdoor_humidity()
        if temp is not None and hum is not None:
            return calculate_absolute_humidity(temp, hum)
        return None
