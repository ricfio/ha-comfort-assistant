from __future__ import annotations

import pytest
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant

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


async def test_outdoor_sensors_fall_back_to_configured_weather(
    hass: HomeAssistant, mock_states
):
    """Outdoor sensors read the configured weather entity, never a hardcoded one."""
    mock_states(
        "weather.configured_home", "cloudy", {"temperature": 12.5, "humidity": 70.0}
    )
    # The built-in default must be ignored when a weather entity is configured.
    mock_states(
        "weather.forecast_home", "sunny", {"temperature": 99.0, "humidity": 99.0}
    )

    temperature = ComfortOutdoorTemperatureSensor(
        hass, weather_entity="weather.configured_home"
    )
    humidity = ComfortOutdoorRelativeHumiditySensor(
        hass, weather_entity="weather.configured_home"
    )
    dew_point = ComfortOutdoorDewPointSensor(
        hass, weather_entity="weather.configured_home"
    )

    assert temperature.native_value == 12.5
    assert humidity.native_value == 70.0
    assert dew_point.native_value is not None


async def test_outdoor_configured_sensors_win_over_weather(
    hass: HomeAssistant, mock_states
):
    """Dedicated outdoor sensors take precedence over the weather entity."""
    mock_states("sensor.outdoor_temperature", "15.0")
    mock_states("sensor.outdoor_humidity", "55.0")
    mock_states(
        "weather.configured_home", "cloudy", {"temperature": 12.5, "humidity": 70.0}
    )

    temperature = ComfortOutdoorTemperatureSensor(
        hass,
        "sensor.outdoor_temperature",
        "sensor.outdoor_humidity",
        weather_entity="weather.configured_home",
    )

    assert temperature.native_value == 15.0


async def test_outdoor_sensors_without_weather_have_no_fallback(
    hass: HomeAssistant, mock_states
):
    """Without a weather entity there is no weather fallback.

    The default weather entity is applied at setup time only; the entity
    read methods must not fall back to any hardcoded entity id.
    """
    mock_states(
        "weather.forecast_home", "sunny", {"temperature": 99.0, "humidity": 99.0}
    )

    temperature = ComfortOutdoorTemperatureSensor(hass)
    humidity = ComfortOutdoorRelativeHumiditySensor(hass)

    assert temperature.native_value is None
    assert humidity.native_value is None
