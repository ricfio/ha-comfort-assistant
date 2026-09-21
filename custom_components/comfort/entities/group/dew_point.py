from __future__ import annotations

from homeassistant.core import HomeAssistant

from ..metrics import DewPointMetricMixin
from .base import ComfortGroupSensorBase


class ComfortGroupDewPointSensor(DewPointMetricMixin, ComfortGroupSensorBase):  # type: ignore[misc]
    """Group aggregated dew point sensor (DRY reusable metric)."""

    def __init__(
        self,
        hass: HomeAssistant,
        area_slugs: list[str],
        entry_id: str = "comfort",
        entry_title: str = "Home",
    ) -> None:
        super().__init__(
            hass, area_slugs, "dew_point", entry_id=entry_id, entry_title=entry_title
        )
