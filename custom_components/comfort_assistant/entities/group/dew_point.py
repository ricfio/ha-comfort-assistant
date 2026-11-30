from __future__ import annotations

from ...const import DEFAULT_ENTRY_ID

from ...coordinator import ComfortDataUpdateCoordinator
from ..metrics import DewPointMetricMixin
from .base import ComfortGroupSensorBase


class ComfortGroupDewPointSensor(DewPointMetricMixin, ComfortGroupSensorBase):  # type: ignore[misc]
    """Group aggregated dew point sensor (DRY reusable metric)."""

    _data_field = "dew_point"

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
            "dew_point",
            entry_id=entry_id,
            entry_title=entry_title,
        )
