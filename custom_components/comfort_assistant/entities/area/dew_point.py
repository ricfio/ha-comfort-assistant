from __future__ import annotations

from ...const import DEFAULT_ENTRY_ID

from ...coordinator import ComfortDataUpdateCoordinator
from ..metrics import DewPointMetricMixin
from .base import ComfortAreaBaseSensor


class ComfortAreaDewPointSensor(DewPointMetricMixin, ComfortAreaBaseSensor):  # type: ignore[misc]
    """Area dew point diagnostic sensor (DRY reusable metric)."""

    def __init__(
        self,
        coordinator: ComfortDataUpdateCoordinator,
        area_id: str,
        area_name: str,
        area_slug: str,
        entry_id: str = DEFAULT_ENTRY_ID,
    ) -> None:
        super().__init__(
            coordinator, area_id, area_name, area_slug, "dew_point", entry_id=entry_id
        )

    @property
    def native_value(self):
        data = self.area_data
        return data.dew_point if data else None
