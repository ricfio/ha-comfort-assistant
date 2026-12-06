from __future__ import annotations

from types import SimpleNamespace

import pytest
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.util import slugify

from custom_components.comfort_assistant.const import (
    CONF_OUTDOOR,
    CONF_OUTDOOR_HUMIDITY_SENSOR,
    CONF_OUTDOOR_TEMPERATURE_SENSOR,
)
from custom_components.comfort_assistant.coordinator import (
    AreaComfortData,
    ComfortDataUpdateCoordinator,
)
from custom_components.comfort_assistant.engine.types import PillarResult
from custom_components.comfort_assistant.entities import (
    TemperatureMetricMixin,
    HumidityMetricMixin,
    AbsoluteHumidityMetricMixin,
    DewPointMetricMixin,
    ComfortOutdoorTemperatureSensor,
    ComfortOutdoorHumiditySensor,
    ComfortOutdoorAbsoluteHumiditySensor,
    ComfortOutdoorDewPointSensor,
    ComfortGroupTemperatureSensor,
    ComfortGroupHumiditySensor,
    ComfortGroupAbsoluteHumiditySensor,
    ComfortGroupDewPointSensor,
    ComfortGroupCo2Sensor,
    ComfortAreaCo2Sensor,
    ComfortAreaTemperatureSensor,
    ComfortIndoorHumiditySensor,
)


class DummyTempEntity(TemperatureMetricMixin):
    pass


class DummyHumEntity(HumidityMetricMixin):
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
        ComfortOutdoorHumiditySensor,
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
    humidity = ComfortOutdoorHumiditySensor(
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
    humidity = ComfortOutdoorHumiditySensor(hass)

    assert temperature.native_value is None
    assert humidity.native_value is None


def _area_data(area_id: str, name: str, **values) -> AreaComfortData:
    """Build coordinator area data with the given metric values."""
    return AreaComfortData(
        area_id=area_id,
        area_name=name,
        area_slug=slugify(name),
        **values,
    )


async def test_group_sensors_average_coordinator_data(hass: HomeAssistant):
    """Group sensors average the per-area values held by the coordinator."""
    coordinator = ComfortDataUpdateCoordinator(hass, {})
    coordinator.data = {
        "living_room": _area_data(
            "living_room",
            "Living Room",
            temperature=21.5,
            humidity=50.0,
            humidity_absolute=9.9,
            dew_point=10.6,
        ),
        "bedroom": _area_data(
            "bedroom",
            "Bedroom",
            temperature=19.0,
            humidity=60.0,
            humidity_absolute=9.7,
            dew_point=11.0,
        ),
    }
    coordinator.data["living_room"].co2_ppm = 800.0
    coordinator.data["bedroom"].co2_ppm = 1200.0
    area_ids = ["living_room", "bedroom"]

    temperature = ComfortGroupTemperatureSensor(coordinator, area_ids)
    humidity = ComfortGroupHumiditySensor(coordinator, area_ids)
    absolute_humidity = ComfortGroupAbsoluteHumiditySensor(coordinator, area_ids)
    dew_point = ComfortGroupDewPointSensor(coordinator, area_ids)
    co2 = ComfortGroupCo2Sensor(coordinator, area_ids)

    assert temperature.native_value == 20.25
    assert humidity.native_value == 55.0
    assert absolute_humidity.native_value == 9.8
    assert dew_point.native_value == 10.8
    assert co2.native_value == 1000.0


async def test_group_sensors_skip_areas_without_data(hass: HomeAssistant):
    """Areas without a value are skipped; no values at all means unknown."""
    coordinator = ComfortDataUpdateCoordinator(hass, {})
    coordinator.data = {
        "living_room": _area_data("living_room", "Living Room"),
        "bedroom": _area_data("bedroom", "Bedroom"),
    }

    temperature = ComfortGroupTemperatureSensor(coordinator, ["living_room", "bedroom"])
    humidity = ComfortGroupHumiditySensor(coordinator, ["living_room", "bedroom"])
    # Neither area has data: the aggregation stays unknown.
    assert temperature.native_value is None
    assert humidity.native_value is None

    # One area reporting is enough for a one-area average.
    coordinator.data["bedroom"].temperature = 19.0
    coordinator.data["bedroom"].humidity = 55.0
    assert temperature.native_value == 19.0
    assert humidity.native_value == 55.0


async def test_group_sensor_ignores_unknown_area_ids(hass: HomeAssistant):
    """Area ids missing from the coordinator data are ignored."""
    coordinator = ComfortDataUpdateCoordinator(hass, {})
    coordinator.data = {
        "living_room": _area_data("living_room", "Living Room", temperature=21.5)
    }

    temperature = ComfortGroupTemperatureSensor(
        coordinator, ["living_room", "ghost_area"]
    )
    assert temperature.native_value == 21.5

    # No coordinator data at all (before the first refresh): unknown.
    empty = ComfortGroupTemperatureSensor(coordinator, ["living_room", "ghost_area"])
    coordinator.data = None
    assert empty.native_value is None


async def test_group_temperature_attributes_read_coordinator_outdoor(
    hass: HomeAssistant, mock_states
):
    """The outdoor delta attribute comes from the coordinator, not from scraping the outdoor entity."""
    mock_states("sensor.outdoor_temperature", "15.0")
    mock_states("sensor.outdoor_humidity", "60.0")
    # The old implementation scraped this very entity id: it must stay unread.
    mock_states("sensor.comfort_outdoor_temperature", "99.0")

    coordinator = ComfortDataUpdateCoordinator(
        hass,
        {
            CONF_OUTDOOR: {
                CONF_OUTDOOR_TEMPERATURE_SENSOR: "sensor.outdoor_temperature",
                CONF_OUTDOOR_HUMIDITY_SENSOR: "sensor.outdoor_humidity",
            }
        },
    )
    coordinator.data = {
        "living_room": _area_data(
            "living_room", "Living Room", temperature=21.5, humidity=50.0
        )
    }

    temperature = ComfortGroupTemperatureSensor(coordinator, ["living_room"])
    attributes = temperature.extra_state_attributes

    assert attributes["outdoor_temperature"] == 15.0
    assert attributes["temperature_delta_outdoor"] == 6.5
    assert attributes["status"] == "comfortable"


async def test_indoor_humidity_sensor(hass: HomeAssistant):
    """Test indoor humidity sensor state and attributes."""
    coordinator = ComfortDataUpdateCoordinator(hass, {})
    coordinator.data = {
        "living_room": _area_data(
            "living_room",
            "Living Room",
            temperature=21.0,
            humidity=50.0,
            outdoor_temperature=15.0,
            outdoor_humidity=60.0,
            humidity_absolute=9.2,
            humidity_absolute_delta=1.5,
            humidity_status="comfortable",
            dew_point=10.1,
            ventilation_advice="ventilate",
            humidity_entity_id="sensor.living_room_humidity",
            humidity_pillar=PillarResult(
                score=100.0,
                available=True,
                status="comfortable",
                details={
                    "dew_point": 10.1,
                    "rh_score": 100,
                    "dp_score": 100,
                    "model": "rh_dp",
                },
            ),
        )
    }
    sensor = ComfortIndoorHumiditySensor(
        coordinator,
        "living_room",
        "Living Room",
        "living_room",
        entry_id="comfort",
    )
    assert sensor.native_value == 50.0
    attrs = sensor.extra_state_attributes
    assert attrs["delta"] == "+1.5 g/m³"
    assert attrs["dew_point"] == "10.1°C"
    assert attrs["ventilation_effective"] is True
    assert attrs["status"] == "comfortable"
    assert attrs["color"] == "green"
    assert attrs["source_entity"] == "sensor.living_room_humidity"
    assert attrs["score"] == 100.0
    assert attrs["model"] == "rh_dp"
    assert attrs["rh_score"] == 100
    assert attrs["dp_score"] == 100


async def test_area_pillar_details_are_exposed_by_specific_sensors(
    hass: HomeAssistant,
):
    """Pillar diagnostics live on their corresponding metric sensors."""
    coordinator = ComfortDataUpdateCoordinator(hass, {})
    data = _area_data(
        "living_room",
        "Living Room",
        temperature=21.0,
        temperature_status="comfortable",
        temperature_entity_id="sensor.living_room_temperature",
        co2_ppm=900.0,
        co2_status="acceptable",
        co2_sensor_entity_id="sensor.living_room_co2",
        humidity_pillar=PillarResult(
            score=88.0,
            available=True,
            status="comfortable",
            details={
                "model": "rh_dp",
                "rh_score": 90.0,
                "dp_score": 86.0,
            },
        ),
    )
    data.evaluation = SimpleNamespace(
        thermal=PillarResult(
            score=96.0,
            available=True,
            status="comfortable",
            details={"model": "pmv", "pmv": 0.1, "ppd": 5.0},
        ),
        air_quality=PillarResult(
            score=90.0,
            available=True,
            status="acceptable",
            details={
                "co2_instant": 900.0,
                "co2_ema": 850.0,
                "score_instant": 90.0,
                "score_ema": 92.0,
            },
        ),
    )
    coordinator.data = {"living_room": data}

    temperature = ComfortAreaTemperatureSensor(
        coordinator, "living_room", "Living Room", "living_room"
    )
    co2 = ComfortAreaCo2Sensor(coordinator, "living_room", "Living Room", "living_room")

    temp_attrs = temperature.extra_state_attributes
    co2_attrs = co2.extra_state_attributes
    assert temp_attrs["model"] == "pmv"
    assert temp_attrs["pmv"] == 0.1
    assert temp_attrs["ppd"] == 5.0
    assert temp_attrs["score"] == 96.0
    assert co2_attrs["score"] == 90.0
    assert co2_attrs["co2_instant"] == 900.0
    assert co2_attrs["co2_ema"] == 850.0
    assert co2_attrs["score_instant"] == 90.0
    assert co2_attrs["score_ema"] == 92.0
