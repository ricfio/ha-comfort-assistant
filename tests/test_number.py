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


async def test_number_integration_setup_and_services(
    hass: HomeAssistant, mock_area_registry, mock_states, enable_custom_integrations
):
    """Test full integration setup of number entities and updating values via services."""
    mock_states("sensor.living_room_temperature", "17.0")
    mock_states("sensor.living_room_humidity", "50.0")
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
            },
            CONF_INTERNAL: {
                CONF_INTERNAL_AREAS: ["living_room"],
            },
        },
        options={
            CONF_THRESHOLDS: {
                "temperature": {
                    "min_comfortable": 18.0,
                    "max_comfortable": 26.0,
                    "min_critical": 16.0,
                    "max_critical": 28.0,
                },
                "humidity": {
                    "min_comfortable": 40.0,
                    "max_comfortable": 60.0,
                    "mold_medium": 70.0,
                    "mold_high": 75.0,
                },
                "ventilation": {
                    "tolerance": 1.5,
                    "min_humidity": 60.0,
                },
            },
        },
        unique_id="comfort_test_unique_id_number",
    )

    mock_config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    assert mock_config_entry.state == ConfigEntryState.LOADED

    # Verify number entities are set up
    number_states = hass.states.async_all("number")
    assert len(number_states) == 10

    # Find min_comfortable temperature number entity
    min_comp_entity = next(
        (
            s
            for s in number_states
            if "min_comfortable" in s.entity_id or "temperature" in s.entity_id
        ),
        None,
    )
    assert min_comp_entity is not None
    assert float(min_comp_entity.state) == 18.0

    # Call number.set_value service to change threshold
    await hass.services.async_call(
        "number",
        "set_value",
        {"entity_id": min_comp_entity.entity_id, "value": 16.0},
        blocking=True,
    )
    await hass.async_block_till_done()

    # Verify state updated and persisted to options
    updated_state = hass.states.get(min_comp_entity.entity_id)
    assert float(updated_state.state) == 16.0
    assert (
        mock_config_entry.options[CONF_THRESHOLDS]["temperature"]["min_comfortable"]
        == 16.0
    )

    # Unload entry
    assert await hass.config_entries.async_unload(mock_config_entry.entry_id)
    await hass.async_block_till_done()
    assert mock_config_entry.state == ConfigEntryState.NOT_LOADED

    # Reload entry (simulate restart)
    assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()
    assert mock_config_entry.state == ConfigEntryState.LOADED

    reloaded_state = hass.states.get(min_comp_entity.entity_id)
    assert float(reloaded_state.state) == 16.0
