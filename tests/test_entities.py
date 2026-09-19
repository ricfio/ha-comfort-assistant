from __future__ import annotations

import pytest
from homeassistant.const import EntityCategory

from custom_components.comfort.entities import (
    TemperatureMetricMixin,
    RelativeHumidityMetricMixin,
    AbsoluteHumidityMetricMixin,
    DewPointMetricMixin,
    ComfortOutdoorTemperatureSensor,
    ComfortOutdoorRelativeHumiditySensor,
    ComfortOutdoorAbsoluteHumiditySensor,
    ComfortOutdoorDewPointSensor,
)


class DummyTempEntity(TemperatureMetricMixin):
    pass


class DummyHumEntity(RelativeHumidityMetricMixin):
    pass


class DummyAbsHumEntity(AbsoluteHumidityMetricMixin):
    pass


class DummyDewEntity(DewPointMetricMixin):
    pass


@pytest.mark.parametrize(
    "mixin_cls, expected_device_class, expected_unit, expected_category",
    [
        (DummyTempEntity, "temperature", "°C", None),
        (DummyHumEntity, "humidity", "%", None),
        (DummyAbsHumEntity, None, "g/m³", EntityCategory.DIAGNOSTIC),
        (DummyDewEntity, "temperature", "°C", EntityCategory.DIAGNOSTIC),
    ],
)
def test_metric_mixins(
    mixin_cls, expected_device_class, expected_unit, expected_category
):
    """Parametrized test for metric mixins attributes (device class, unit, category)."""
    obj = mixin_cls()
    assert getattr(obj, "_attr_device_class", None) == expected_device_class
    assert getattr(obj, "_attr_native_unit_of_measurement", None) == expected_unit
    assert getattr(obj, "_attr_entity_category", None) == expected_category


@pytest.mark.parametrize(
    "sensor_cls",
    [
        ComfortOutdoorTemperatureSensor,
        ComfortOutdoorRelativeHumiditySensor,
        ComfortOutdoorAbsoluteHumiditySensor,
        ComfortOutdoorDewPointSensor,
    ],
)
def test_outdoor_sensors_unique_id(sensor_cls):
    """Test outdoor sensors unique_id structure."""
    hass = None
    sensor = sensor_cls(
        hass, "sensor.ext_temp", "sensor.ext_hum", entry_id="test_entry"
    )
    assert sensor.unique_id is not None
    assert "test_entry" in sensor.unique_id
