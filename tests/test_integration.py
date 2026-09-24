from __future__ import annotations

from homeassistant.core import HomeAssistant
from homeassistant.config_entries import ConfigEntryState
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.comfort.const import (
    DOMAIN,
    CONF_AREA_ID,
    CONF_HUMIDITY_SENSOR,
    CONF_OUTDOOR,
    CONF_OUTDOOR_WEATHER_ENTITY,
    CONF_OUTDOOR_TEMPERATURE_SENSOR,
    CONF_OUTDOOR_HUMIDITY_SENSOR,
    CONF_INTERNAL,
    CONF_INTERNAL_AREAS,
    CONF_TEMPERATURE_SENSOR,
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
                CONF_INTERNAL_AREAS: [
                    {
                        CONF_AREA_ID: "living_room",
                        CONF_TEMPERATURE_SENSOR: "sensor.living_room_temperature",
                        CONF_HUMIDITY_SENSOR: "sensor.living_room_humidity",
                    },
                    {
                        CONF_AREA_ID: "bedroom",
                        CONF_TEMPERATURE_SENSOR: "sensor.bedroom_temperature",
                        CONF_HUMIDITY_SENSOR: "sensor.bedroom_humidity",
                    },
                ],
            },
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

    # Verify the living room comfort temperature entity reflects the source sensor.
    state_living_temp = hass.states.get("sensor.comfort_living_room_temperature")
    assert state_living_temp is not None
    assert state_living_temp.state == "21.5"

    # Unload entry
    assert await hass.config_entries.async_unload(mock_config_entry.entry_id)
    await hass.async_block_till_done()
    assert mock_config_entry.state == ConfigEntryState.NOT_LOADED


async def test_outdoor_fallback_uses_configured_weather(
    hass: HomeAssistant, mock_area_registry, mock_states, enable_custom_integrations
):
    """Outdoor sensors fall back to the configured weather entity and track it."""
    mock_states(
        "weather.configured_home", "cloudy", {"temperature": 12.5, "humidity": 70.0}
    )
    # The built-in default must be ignored when a weather entity is configured.
    mock_states(
        "weather.forecast_home", "sunny", {"temperature": 99.0, "humidity": 99.0}
    )

    mock_config_entry = MockConfigEntry(
        domain=DOMAIN,
        title="Home",
        data={
            # No dedicated outdoor sensors: the configured weather is the fallback.
            CONF_OUTDOOR: {
                CONF_OUTDOOR_WEATHER_ENTITY: "weather.configured_home",
            },
            CONF_INTERNAL: {CONF_INTERNAL_AREAS: []},
        },
        unique_id="comfort_test_unique_id",
    )

    mock_config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    state = hass.states.get("sensor.comfort_outdoor_temperature")
    assert state is not None
    assert float(state.state) == 12.5
    state = hass.states.get("sensor.comfort_outdoor_relative_humidity")
    assert state is not None
    assert float(state.state) == 70.0

    # The outdoor entities track the configured weather entity.
    hass.states.async_set(
        "weather.configured_home", "rainy", {"temperature": 8.0, "humidity": 85.0}
    )
    await hass.async_block_till_done()

    state = hass.states.get("sensor.comfort_outdoor_temperature")
    assert float(state.state) == 8.0
