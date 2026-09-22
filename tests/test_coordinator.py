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

    coordinator = ComfortDataUpdateCoordinator(hass, mock_config_entry.data)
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

    config = dict(mock_config_entry.data)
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

    config = dict(mock_config_entry.data)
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

    config = dict(mock_config_entry.data)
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
    assert sensor.native_value == 0
    assert sensor.extra_state_attributes["window_advice"] == "ok"
    assert sensor.extra_state_attributes["heating"] == "ok"
    assert sensor.extra_state_attributes["cooling"] == "ok"
    assert sensor.extra_state_attributes["dehumidification"] == "ok"
    assert sensor.extra_state_attributes["ventilation"] == "ok"
    assert sensor.icon == "mdi:check-circle-outline"

