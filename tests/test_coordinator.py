from __future__ import annotations

from homeassistant.core import HomeAssistant

from custom_components.comfort.coordinator import ComfortDataUpdateCoordinator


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
    assert living.status == "OK"

    bedroom = data["bedroom"]
    assert bedroom.temperature == 19.0
    assert bedroom.humidity == 55.0
    assert bedroom.temperature_status == "comfortable"
    assert bedroom.humidity_status == "comfortable"
    assert bedroom.status == "OK"
