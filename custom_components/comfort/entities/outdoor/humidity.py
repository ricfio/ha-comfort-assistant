from __future__ import annotations

from homeassistant.core import HomeAssistant

from ..metrics import RelativeHumidityMetricMixin
from .base import ComfortOutdoorBaseSensor


class ComfortOutdoorRelativeHumiditySensor(  # type: ignore[misc]
    RelativeHumidityMetricMixin, ComfortOutdoorBaseSensor
):
    """Outdoor relative humidity sensor."""

    def __init__(
        self,
        hass: HomeAssistant,
        outdoor_temperature_sensor: str | None = None,
        outdoor_humidity_sensor: str | None = None,
        weather_entity: str | None = None,
        entry_id: str = "comfort",
    ) -> None:
        super().__init__(
            hass,
            "relative_humidity",
            outdoor_temperature_sensor,
            outdoor_humidity_sensor,
            weather_entity,
            entry_id,
        )

    @property
    def native_value(self):
        return self._get_outdoor_humidity()
