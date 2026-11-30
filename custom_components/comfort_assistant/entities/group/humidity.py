from __future__ import annotations

from ...const import DEFAULT_ENTRY_ID

from ...coordinator import ComfortDataUpdateCoordinator
from ...engine import evaluate_humidity_status
from ..metrics import HumidityMetricMixin
from .base import ComfortGroupSensorBase


class ComfortGroupHumiditySensor(  # type: ignore[misc]
    HumidityMetricMixin, ComfortGroupSensorBase
):
    """Group aggregated relative humidity sensor with comfort status."""

    _data_field = "humidity"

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
            "humidity",
            entry_id=entry_id,
            entry_title=entry_title,
        )

    @property
    def extra_state_attributes(self):
        val = self.native_value
        if val is not None:
            status = evaluate_humidity_status(val)
            color_map = {
                "dry": "amber",
                "comfortable": "green",
                "humid": "blue",
                "unknown": "grey",
            }
            return {
                "status": status,
                "color": color_map.get(status, "grey"),
            }
        return {}
