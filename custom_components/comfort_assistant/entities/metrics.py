from __future__ import annotations

from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.const import EntityCategory


class TemperatureMetricMixin:
    """Mixin for temperature metrics."""

    _attr_device_class: SensorDeviceClass | None = SensorDeviceClass.TEMPERATURE
    _attr_state_class: SensorStateClass | None = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement: str | None = "°C"


class HumidityMetricMixin:
    """Mixin for humidity metrics."""

    _attr_device_class: SensorDeviceClass | None = SensorDeviceClass.HUMIDITY
    _attr_state_class: SensorStateClass | None = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement: str | None = "%"
    _attr_icon: str | None = "mdi:water-percent"


class AbsoluteHumidityMetricMixin:
    """Reusable mixin for absolute humidity metrics (g/m³)."""

    _attr_native_unit_of_measurement: str | None = "g/m³"
    _attr_icon: str | None = "mdi:water-opacity"
    _attr_entity_category: EntityCategory | None = EntityCategory.DIAGNOSTIC


class DewPointMetricMixin:
    """Reusable mixin for dew point metrics (°C)."""

    _attr_device_class: SensorDeviceClass | None = SensorDeviceClass.TEMPERATURE
    _attr_native_unit_of_measurement: str | None = "°C"
    _attr_icon: str | None = "mdi:thermometer-water"
    _attr_entity_category: EntityCategory | None = EntityCategory.DIAGNOSTIC
