from __future__ import annotations

from homeassistant.const import EntityCategory


class TemperatureMetricMixin:
    """Mixin for temperature metrics."""
    _attr_device_class = "temperature"
    _attr_native_unit_of_measurement = "°C"


class RelativeHumidityMetricMixin:
    """Mixin for relative humidity metrics."""
    _attr_device_class = "humidity"
    _attr_native_unit_of_measurement = "%"
    _attr_icon = "mdi:water-percent"


class AbsoluteHumidityMetricMixin:
    """Reusable mixin for absolute humidity metrics (g/m³)."""
    _attr_native_unit_of_measurement = "g/m³"
    _attr_icon = "mdi:water-opacity"
    _attr_entity_category = EntityCategory.DIAGNOSTIC


class DewPointMetricMixin:
    """Reusable mixin for dew point metrics (°C)."""
    _attr_device_class = "temperature"
    _attr_native_unit_of_measurement = "°C"
    _attr_icon = "mdi:thermometer-water"
    _attr_entity_category = EntityCategory.DIAGNOSTIC
