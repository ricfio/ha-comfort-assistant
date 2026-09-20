from __future__ import annotations

from homeassistant.core import HomeAssistant
from homeassistant.config_entries import ConfigEntryState
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.comfort.const import (
    DOMAIN,
    CONF_OUTDOOR,
    CONF_OUTDOOR_WEATHER_ENTITY,
    CONF_INTERNAL,
    CONF_INTERNAL_AREAS,
    CONF_THRESHOLDS,
)
from custom_components.comfort.diagnostics import async_get_config_entry_diagnostics


async def test_get_config_entry_diagnostics(
    hass: HomeAssistant, mock_area_registry, mock_states, enable_custom_integrations
):
    """Test generation of config entry diagnostics."""
    mock_states("sensor.living_room_temperature", "21.5")
    mock_states("sensor.living_room_humidity", "50.0")
    mock_states(
        "weather.forecast_home",
        "sunny",
        {"temperature": 15.0, "humidity": 60.0},
    )

    mock_config_entry = MockConfigEntry(
        domain=DOMAIN,
        title="Home Diagnostics",
        data={
            CONF_OUTDOOR: {
                CONF_OUTDOOR_WEATHER_ENTITY: "weather.forecast_home",
            },
            CONF_INTERNAL: {
                CONF_INTERNAL_AREAS: ["living_room"],
            },
            CONF_THRESHOLDS: {},
        },
        unique_id="comfort_diagnostics_test",
    )

    mock_config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    assert mock_config_entry.state == ConfigEntryState.LOADED

    diagnostics = await async_get_config_entry_diagnostics(hass, mock_config_entry)

    assert "config_entry" in diagnostics
    assert "entity_states" in diagnostics

    cfg = diagnostics["config_entry"]
    assert cfg["title"] == "Home Diagnostics"
    assert cfg["domain"] == DOMAIN
    assert "data" in cfg
    assert "options" in cfg

    assert len(diagnostics["entity_states"]) > 0
