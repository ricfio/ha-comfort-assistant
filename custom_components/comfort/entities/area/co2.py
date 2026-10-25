from __future__ import annotations

from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.const import CONCENTRATION_PARTS_PER_MILLION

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
        entry_id: str = "comfort",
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
        return CONCENTRATION_PARTS_PER_MILLION if self._co2_configured else None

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
        color_map = {
            "optimal": "green",
            "acceptable": "amber",
            "high": "orange",
            "critical": "red",
            "not_configured": "grey",
            "unknown": "grey",
        }
        hex_color_map = {
            "optimal": "#2ecc71",
            "acceptable": "#f39c12",
            "high": "#e67e22",
            "critical": "#e74c3c",
            "not_configured": "#95a5a6",
            "unknown": "#95a5a6",
        }
        return {
            "co2_ppm": data.co2_ppm,
            "source_entity": data.co2_sensor_entity_id,
            "co2_status": status,
            "status": status,
            "color": color_map.get(status, "grey"),
            "hex_color": hex_color_map.get(status, "#95a5a6"),
        }
