from __future__ import annotations

from ...const import DEFAULT_ENTRY_ID

from ...coordinator import ComfortDataUpdateCoordinator
from ...helpers import format_value
from ..metrics import AbsoluteHumidityMetricMixin
from .base import ComfortAreaBaseSensor


class ComfortAreaAbsoluteHumiditySensor(
    AbsoluteHumidityMetricMixin, ComfortAreaBaseSensor
):
    """Area absolute humidity diagnostic sensor with delta attribute (DRY reusable metric)."""

    def __init__(
        self,
        coordinator: ComfortDataUpdateCoordinator,
        area_id: str,
        area_name: str,
        area_slug: str,
        entry_id: str = DEFAULT_ENTRY_ID,
    ) -> None:
        super().__init__(
            coordinator,
            area_id,
            area_name,
            area_slug,
            "absolute_humidity",
            entry_id=entry_id,
        )

    @property
    def native_value(self):
        data = self.area_data
        return data.humidity_absolute if data else None

    @property
    def extra_state_attributes(self):
        data = self.area_data
        if not data:
            return {}
        return {
            "delta": format_value(
                data.humidity_absolute_delta, suffix=" g/m³", sign=True
            ),
        }
