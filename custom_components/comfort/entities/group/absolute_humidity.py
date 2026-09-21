from __future__ import annotations

from homeassistant.core import HomeAssistant

from ..metrics import AbsoluteHumidityMetricMixin
from .base import ComfortGroupSensorBase


class ComfortGroupAbsoluteHumiditySensor(
    AbsoluteHumidityMetricMixin, ComfortGroupSensorBase
):
    """Group aggregated absolute humidity sensor (DRY reusable metric)."""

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
            "absolute_humidity",
            entry_id=entry_id,
            entry_title=entry_title,
        )
