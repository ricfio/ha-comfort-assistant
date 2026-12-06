from __future__ import annotations

from ...const import DEFAULT_ENTRY_ID

from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.const import UnitOfRatio

from ...coordinator import ComfortDataUpdateCoordinator
from .base import ComfortAreaBaseSensor


class ComfortAreaCo2Sensor(ComfortAreaBaseSensor):
    """Area CO2 sensor showing CO2 concentration in ppm and status."""

    _attr_icon = "mdi:molecule-co2"

    def __init__(
        self,
        coordinator: ComfortDataUpdateCoordinator,
        area_id: str,
        area_name: str,
        area_slug: str,
        entry_id: str = DEFAULT_ENTRY_ID,
    ) -> None:
        super().__init__(
            coordinator, area_id, area_name, area_slug, "co2", entry_id=entry_id
        )

    @property
    def _co2_configured(self) -> bool:
        """Return True when a CO2 source sensor is configured for the area."""
        data = self.area_data
        return bool(data and data.co2_sensor_entity_id)

    @property
    def device_class(self) -> SensorDeviceClass | None:
        """Return the CO2 device class only when a source sensor is configured."""
        return SensorDeviceClass.CO2 if self._co2_configured else None

    @property
    def state_class(self) -> SensorStateClass | None:
        """Return the measurement state class only when a source sensor is configured."""
        return SensorStateClass.MEASUREMENT if self._co2_configured else None

    @property
    def native_unit_of_measurement(self) -> str | None:
        """Return ppm only when a source sensor is configured."""
        return UnitOfRatio.PARTS_PER_MILLION if self._co2_configured else None

    @property
    def native_value(self):
        data = self.area_data
        if not data:
            return None
        if not data.co2_sensor_entity_id:
            return "not_configured"
        return data.co2_ppm

    @property
    def extra_state_attributes(self):
        data = self.area_data
        if not data:
            return {}
        status = data.co2_status
        air_quality_pillar = data.evaluation.air_quality if data.evaluation else None
        color_map = {
            "optimal": "green",
            "acceptable": "amber",
            "high": "orange",
            "critical": "red",
            "not_configured": "grey",
            "unknown": "grey",
        }
        return {
            "source_entity": data.co2_sensor_entity_id,
            "color": color_map.get(status, "grey"),
            "status": status,
            "score": air_quality_pillar.score if air_quality_pillar else None,
            "co2_instant": (
                air_quality_pillar.details.get("co2_instant")
                if air_quality_pillar
                else None
            ),
            "co2_ema": (
                air_quality_pillar.details.get("co2_ema")
                if air_quality_pillar
                else None
            ),
            "score_instant": (
                air_quality_pillar.details.get("score_instant")
                if air_quality_pillar
                else None
            ),
            "score_ema": (
                air_quality_pillar.details.get("score_ema")
                if air_quality_pillar
                else None
            ),
            **self.measurement_trend_attributes("co2"),
        }
