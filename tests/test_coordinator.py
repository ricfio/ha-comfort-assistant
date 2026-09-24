from __future__ import annotations

from homeassistant.core import HomeAssistant

from custom_components.comfort.coordinator import ComfortDataUpdateCoordinator
from custom_components.comfort.engine import AreaAlerts, Level


async def test_coordinator_setup_and_update(
    hass: HomeAssistant, mock_config_entry, mock_area_registry, mock_states
):
    """Test coordinator setup and calculations update with mocked states."""
    mock_states("sensor.living_room_temperature", "21.5")
    mock_states("sensor.living_room_humidity", "50.0")
    mock_states("sensor.bedroom_temperature", "19.0")
    mock_states("sensor.bedroom_humidity", "55.0")
    mock_states("sensor.outdoor_temperature", "21.5")
    mock_states("sensor.outdoor_humidity", "50.0")

    coordinator = ComfortDataUpdateCoordinator(
        hass, {**mock_config_entry.data, **mock_config_entry.options}
    )
    await coordinator.async_setup()

    data = coordinator.data
    assert "living_room" in data
    assert "bedroom" in data

    living = data["living_room"]
    assert living.temperature == 21.5
    assert living.humidity == 50.0
    assert living.temperature_status == "comfortable"
    assert living.humidity_status == "comfortable"
    assert living.humidity_absolute is not None
    assert living.dew_point is not None

    bedroom = data["bedroom"]
    assert bedroom.temperature == 19.0
    assert bedroom.humidity == 55.0
    assert bedroom.temperature_status == "comfortable"
    assert bedroom.humidity_status == "comfortable"


async def test_coordinator_window_sensor(
    hass: HomeAssistant, mock_config_entry, mock_area_registry, mock_states
):
    """Test coordinator behavior with optional window sensor per area."""
    mock_states("sensor.living_room_temperature", "14.0")
    mock_states("sensor.living_room_humidity", "50.0")
    mock_states("binary_sensor.living_room_window", "on")
    mock_states("sensor.outdoor_temperature", "10.0")
    mock_states("sensor.outdoor_humidity", "50.0")

    config = {**mock_config_entry.data, **mock_config_entry.options}
    config["internal"] = {
        "areas": [
            {
                "area_id": "living_room",
                "window_sensor": "binary_sensor.living_room_window",
            }
        ]
    }

    coordinator = ComfortDataUpdateCoordinator(hass, config)
    await coordinator.async_setup()

    data = coordinator.data
    assert "living_room" in data
    living = data["living_room"]
    assert living.window_open is True
    assert isinstance(living.alerts, AreaAlerts)
    assert living.alerts.temperature == Level.LOW


async def test_area_window_sensor_entity(
    hass: HomeAssistant, mock_config_entry, mock_area_registry, mock_states
):
    """Test ComfortAreaWindowSensor entity values and attributes."""
    mock_states("sensor.living_room_temperature", "20.0")
    mock_states("sensor.living_room_humidity", "50.0")
    mock_states("binary_sensor.living_room_window", "off")
    mock_states("sensor.outdoor_temperature", "20.0")
    mock_states("sensor.outdoor_humidity", "50.0")

    config = {**mock_config_entry.data, **mock_config_entry.options}
    config["internal"] = {
        "areas": [
            {
                "area_id": "living_room",
                "window_sensor": "binary_sensor.living_room_window",
            },
            "bedroom",
        ]
    }

    coordinator = ComfortDataUpdateCoordinator(hass, config)
    await coordinator.async_setup()

    from custom_components.comfort.entities import ComfortAreaWindowSensor

    sensor_living = ComfortAreaWindowSensor(
        coordinator, "living_room", "Living Room", "living_room", "comfort"
    )
    assert sensor_living.native_value == "closed"
    assert sensor_living.extra_state_attributes["window_open"] is False
    assert (
        sensor_living.extra_state_attributes["source_entity"]
        == "binary_sensor.living_room_window"
    )

    sensor_bedroom = ComfortAreaWindowSensor(
        coordinator, "bedroom", "Bedroom", "bedroom", "comfort"
    )
    assert sensor_bedroom.native_value == "not_configured"
    assert sensor_bedroom.extra_state_attributes["source_entity"] is None


async def test_area_advice_sensor_entity(
    hass: HomeAssistant, mock_config_entry, mock_area_registry, mock_states
):
    """Test ComfortAreaAdviceSensor entity values and attributes."""
    mock_states("sensor.living_room_temperature", "22.0")
    mock_states("sensor.living_room_humidity", "50.0")
    mock_states("binary_sensor.living_room_window", "off")
    mock_states("sensor.outdoor_temperature", "22.0")
    mock_states("sensor.outdoor_humidity", "50.0")

    config = {**mock_config_entry.data, **mock_config_entry.options}
    config["internal"] = {
        "areas": [
            {
                "area_id": "living_room",
                "window_sensor": "binary_sensor.living_room_window",
            }
        ]
    }

    coordinator = ComfortDataUpdateCoordinator(hass, config)
    await coordinator.async_setup()

    from custom_components.comfort.entities import ComfortAreaAdviceSensor

    sensor = ComfortAreaAdviceSensor(
        coordinator, "living_room", "Living Room", "living_room", "comfort"
    )
    assert sensor.native_value == "none"
    assert sensor.extra_state_attributes["count"] == 0
    assert sensor.extra_state_attributes["window_advice"] == "ok"
    assert sensor.extra_state_attributes["heating"] == "ok"
    assert sensor.extra_state_attributes["cooling"] == "ok"
    assert sensor.extra_state_attributes["dehumidification"] == "ok"
    assert sensor.extra_state_attributes["ventilation"] == "ok"
    assert sensor.icon == "mdi:check-circle-outline"


async def test_area_heating_cooling_dehumidification_sensor_entities(
    hass: HomeAssistant, mock_config_entry, mock_area_registry, mock_states
):
    """Test ComfortAreaHeatingSensor, ComfortAreaCoolingSensor, and ComfortAreaDehumidificationSensor entity values and attributes."""
    mock_states("sensor.living_room_temperature", "20.0")
    mock_states("sensor.living_room_humidity", "50.0")
    mock_states("binary_sensor.living_room_heating", "on")
    mock_states("binary_sensor.living_room_cooling", "off")
    mock_states("binary_sensor.living_room_dehumidification", "on")
    mock_states("sensor.outdoor_temperature", "20.0")
    mock_states("sensor.outdoor_humidity", "50.0")

    config = {**mock_config_entry.data, **mock_config_entry.options}
    config["internal"] = {
        "areas": [
            {
                "area_id": "living_room",
                "heating_sensor": "binary_sensor.living_room_heating",
                "cooling_sensor": "binary_sensor.living_room_cooling",
                "dehumidification_sensor": "binary_sensor.living_room_dehumidification",
            }
        ]
    }

    coordinator = ComfortDataUpdateCoordinator(hass, config)
    await coordinator.async_setup()

    from custom_components.comfort.entities import (
        ComfortAreaHeatingSensor,
        ComfortAreaCoolingSensor,
        ComfortAreaDehumidificationSensor,
    )

    sensor_heating = ComfortAreaHeatingSensor(
        coordinator, "living_room", "Living Room", "living_room", "comfort"
    )
    assert sensor_heating.native_value == "on"
    assert sensor_heating.extra_state_attributes["heating_on"] is True
    assert (
        sensor_heating.extra_state_attributes["source_entity"]
        == "binary_sensor.living_room_heating"
    )

    sensor_cooling = ComfortAreaCoolingSensor(
        coordinator, "living_room", "Living Room", "living_room", "comfort"
    )
    assert sensor_cooling.native_value == "off"
    assert sensor_cooling.extra_state_attributes["cooling_on"] is False
    assert (
        sensor_cooling.extra_state_attributes["source_entity"]
        == "binary_sensor.living_room_cooling"
    )

    sensor_dehumidification = ComfortAreaDehumidificationSensor(
        coordinator, "living_room", "Living Room", "living_room", "comfort"
    )
    assert sensor_dehumidification.native_value == "on"
    assert sensor_dehumidification.extra_state_attributes["dehumidification_on"] is True
    assert (
        sensor_dehumidification.extra_state_attributes["source_entity"]
        == "binary_sensor.living_room_dehumidification"
    )


async def test_coordinator_co2_sensor(
    hass: HomeAssistant, mock_config_entry, mock_area_registry, mock_states
):
    """Test coordinator behavior with optional CO2 sensor per area and high CO2 ventilation advice."""
    mock_states("sensor.living_room_temperature", "20.0")
    mock_states("sensor.living_room_humidity", "50.0")
    mock_states("sensor.living_room_co2", "1200.0")
    mock_states("sensor.outdoor_temperature", "20.0")
    mock_states("sensor.outdoor_humidity", "50.0")

    config = {**mock_config_entry.data, **mock_config_entry.options}
    config["internal"] = {
        "areas": [
            {
                "area_id": "living_room",
                "co2_sensor": "sensor.living_room_co2",
            }
        ]
    }

    coordinator = ComfortDataUpdateCoordinator(hass, config)
    await coordinator.async_setup()

    data = coordinator.data
    assert "living_room" in data
    living = data["living_room"]
    assert living.co2_ppm == 1200.0
    assert living.co2_status == "high"
    assert living.alerts.co2 == Level.HIGH
    assert living.advice.ventilation == "ventilate"


async def test_area_co2_sensor_entity(
    hass: HomeAssistant, mock_config_entry, mock_area_registry, mock_states
):
    """Test ComfortAreaCo2Sensor entity values and attributes."""
    mock_states("sensor.living_room_temperature", "20.0")
    mock_states("sensor.living_room_humidity", "50.0")
    mock_states("sensor.living_room_co2", "750.0")
    mock_states("sensor.outdoor_temperature", "20.0")
    mock_states("sensor.outdoor_humidity", "50.0")

    config = {**mock_config_entry.data, **mock_config_entry.options}
    config["internal"] = {
        "areas": [
            {
                "area_id": "living_room",
                "co2_sensor": "sensor.living_room_co2",
            },
            "bedroom",
        ]
    }

    coordinator = ComfortDataUpdateCoordinator(hass, config)
    await coordinator.async_setup()

    from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
    from homeassistant.const import CONCENTRATION_PARTS_PER_MILLION

    from custom_components.comfort.entities import ComfortAreaCo2Sensor

    sensor_living = ComfortAreaCo2Sensor(
        coordinator, "living_room", "Living Room", "living_room", "comfort"
    )
    assert sensor_living.native_value == 750.0
    assert sensor_living.device_class == SensorDeviceClass.CO2
    assert sensor_living.state_class == SensorStateClass.MEASUREMENT
    assert sensor_living.native_unit_of_measurement == CONCENTRATION_PARTS_PER_MILLION
    assert sensor_living.extra_state_attributes["co2_ppm"] == 750.0
    assert sensor_living.extra_state_attributes["co2_status"] == "optimal"
    assert (
        sensor_living.extra_state_attributes["source_entity"]
        == "sensor.living_room_co2"
    )

    sensor_bedroom = ComfortAreaCo2Sensor(
        coordinator, "bedroom", "Bedroom", "bedroom", "comfort"
    )
    assert sensor_bedroom.native_value == "not_configured"
    assert sensor_bedroom.device_class is None
    assert sensor_bedroom.state_class is None
    assert sensor_bedroom.native_unit_of_measurement is None
    assert sensor_bedroom.extra_state_attributes["source_entity"] is None


async def test_coordinator_presence_sensor(
    hass: HomeAssistant, mock_config_entry, mock_area_registry, mock_states
):
    """Test coordinator behavior with optional presence sensor per area."""
    mock_states("sensor.living_room_temperature", "20.0")
    mock_states("sensor.living_room_humidity", "50.0")
    mock_states("binary_sensor.living_room_presence", "on")
    mock_states("sensor.outdoor_temperature", "20.0")
    mock_states("sensor.outdoor_humidity", "50.0")

    config = {**mock_config_entry.data, **mock_config_entry.options}
    config["internal"] = {
        "areas": [
            {
                "area_id": "living_room",
                "presence_sensor": "binary_sensor.living_room_presence",
            }
        ]
    }

    coordinator = ComfortDataUpdateCoordinator(hass, config)
    await coordinator.async_setup()

    data = coordinator.data
    assert "living_room" in data
    living = data["living_room"]
    assert living.presence_detected is True


async def test_coordinator_presence_sensor_non_binary_state(
    hass: HomeAssistant, mock_config_entry, mock_area_registry, mock_states
):
    """Non-binary states (e.g. 'home') are not counted as presence detected."""
    mock_states("sensor.living_room_temperature", "20.0")
    mock_states("sensor.living_room_humidity", "50.0")
    mock_states("binary_sensor.living_room_presence", "home")
    mock_states("sensor.outdoor_temperature", "20.0")
    mock_states("sensor.outdoor_humidity", "50.0")

    config = {**mock_config_entry.data, **mock_config_entry.options}
    config["internal"] = {
        "areas": [
            {
                "area_id": "living_room",
                "presence_sensor": "binary_sensor.living_room_presence",
            }
        ]
    }

    coordinator = ComfortDataUpdateCoordinator(hass, config)
    await coordinator.async_setup()

    assert coordinator.data["living_room"].presence_detected is False


async def test_area_presence_sensor_entity(
    hass: HomeAssistant, mock_config_entry, mock_area_registry, mock_states
):
    """Test ComfortAreaPresenceSensor entity values and attributes."""
    mock_states("sensor.living_room_temperature", "20.0")
    mock_states("sensor.living_room_humidity", "50.0")
    mock_states("binary_sensor.living_room_presence", "off")
    mock_states("sensor.outdoor_temperature", "20.0")
    mock_states("sensor.outdoor_humidity", "50.0")

    config = {**mock_config_entry.data, **mock_config_entry.options}
    config["internal"] = {
        "areas": [
            {
                "area_id": "living_room",
                "presence_sensor": "binary_sensor.living_room_presence",
            },
            "bedroom",
        ]
    }

    coordinator = ComfortDataUpdateCoordinator(hass, config)
    await coordinator.async_setup()

    from custom_components.comfort.entities import ComfortAreaPresenceSensor

    sensor_living = ComfortAreaPresenceSensor(
        coordinator, "living_room", "Living Room", "living_room", "comfort"
    )
    assert sensor_living.native_value == "clear"
    assert sensor_living.extra_state_attributes["presence_detected"] is False
    assert (
        sensor_living.extra_state_attributes["source_entity"]
        == "binary_sensor.living_room_presence"
    )

    sensor_bedroom = ComfortAreaPresenceSensor(
        coordinator, "bedroom", "Bedroom", "bedroom", "comfort"
    )
    assert sensor_bedroom.native_value == "not_configured"
    assert sensor_bedroom.extra_state_attributes["source_entity"] is None
