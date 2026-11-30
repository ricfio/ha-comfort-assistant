from __future__ import annotations

from ...const import DEFAULT_ENTRY_ID

from ...coordinator import ComfortDataUpdateCoordinator
from ..metrics import AbsoluteHumidityMetricMixin
from .base import ComfortGroupSensorBase


class ComfortGroupAbsoluteHumiditySensor(
    AbsoluteHumidityMetricMixin, ComfortGroupSensorBase
):
    """Group aggregated absolute humidity sensor (DRY reusable metric)."""

    _data_field = "humidity_absolute"

    def __init__(
        self,
        coordinator: ComfortDataUpdateCoordinator,
        area_ids: list[str],
        entry_id: str = DEFAULT_ENTRY_ID,
        entry_title: str = "Home",
    ) -> None:
        super().__init__(
            coordinator,
            area_ids,
            "absolute_humidity",
            entry_id=entry_id,
            entry_title=entry_title,
        )
