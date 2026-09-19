from __future__ import annotations

from homeassistant.core import HomeAssistant
from homeassistant.config_entries import ConfigEntryState
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.comfort.const import (
    DOMAIN,
    CONF_OUTDOOR,
    CONF_OUTDOOR_WEATHER_ENTITY,
    CONF_OUTDOOR_TEMPERATURE_SENSOR,
    CONF_OUTDOOR_HUMIDITY_SENSOR,
    CONF_INTERNAL,
    CONF_INTERNAL_AREAS,
    CONF_THRESHOLDS,
)


async def test_comfort_integration_setup(
    hass: HomeAssistant, mock_area_registry, mock_states, enable_custom_integrations
):
    """Test full integration setup via config entry and state creation."""
    mock_states("sensor.living_room_temperature", "21.5")
    mock_states("sensor.living_room_humidity", "50.0")
    mock_states("sensor.bedroom_temperature", "19.0")
    mock_states("sensor.bedroom_humidity", "55.0")
    mock_states("sensor.outdoor_temperature", "15.0")
    mock_states("sensor.outdoor_humidity", "60.0")
    mock_states(
        "weather.forecast_home",
        "sunny",
        {"temperature": 15.0, "humidity": 60.0},
    )

    mock_config_entry = MockConfigEntry(
        domain=DOMAIN,
        title="Home",
        data={
            CONF_OUTDOOR: {
                CONF_OUTDOOR_WEATHER_ENTITY: "weather.forecast_home",
                CONF_OUTDOOR_TEMPERATURE_SENSOR: "sensor.outdoor_temperature",
                CONF_OUTDOOR_HUMIDITY_SENSOR: "sensor.outdoor_humidity",
            },
            CONF_INTERNAL: {
                CONF_INTERNAL_AREAS: ["living_room", "bedroom"],
            },
            CONF_THRESHOLDS: {},
        },
        unique_id="comfort_test_unique_id",
    )

    mock_config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    assert mock_config_entry.state == ConfigEntryState.LOADED

    # Verify outdoor sensors state
    state_ext_temp = hass.states.get("sensor.comfort_outdoor_temperature")
    assert state_ext_temp is not None
    assert state_ext_temp.state == "15.0" or state_ext_temp.state == "15"

    # Verify living room area sensor state
    state_living_temp = hass.states.get("sensor.living_room_temperature")
    assert state_living_temp is not None
    assert state_living_temp.state == "21.5"

    # Verify home status sensor
    state_home_status = hass.states.get("sensor.comfort_home_status")
    assert state_home_status is not None

    # Unload entry
    assert await hass.config_entries.async_unload(mock_config_entry.entry_id)
    await hass.async_block_till_done()
    assert mock_config_entry.state == ConfigEntryState.NOT_LOADED
