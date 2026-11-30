from __future__ import annotations

from homeassistant.core import HomeAssistant
from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.entity import EntityCategory
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.comfort_assistant.const import (
    DOMAIN,
    CONF_AREA_ID,
    CONF_HUMIDITY_SENSOR,
    CONF_MIN_COMFORTABLE,
    CONF_OVERRIDES,
    CONF_OUTDOOR,
    CONF_OUTDOOR_WEATHER_ENTITY,
    CONF_INTERNAL,
    CONF_INTERNAL_AREAS,
    CONF_TEMP,
    CONF_TEMPERATURE_SENSOR,
    CONF_THRESHOLDS,
)


async def test_number_integration_setup_and_services(
    hass: HomeAssistant, mock_area_registry, mock_states, enable_custom_integrations
):
    """Test full integration setup of number entities and updating values via services."""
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
        unique_id="comfort_assistant_test_unique_id_number",
    )

    mock_config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    assert mock_config_entry.state == ConfigEntryState.LOADED

    # Verify number entities are set up: 10 global thresholds plus the
    # 6 per-area overrides of the monitored area.
    number_states = hass.states.async_all("number")
    assert len(number_states) == 16

    # Find the global min_comfortable temperature number entity.
    entity_reg = er.async_get(hass)
    min_comp_entity_id = entity_reg.async_get_entity_id(
        "number",
        DOMAIN,
        f"{mock_config_entry.entry_id}_threshold_temperature_min_comfortable",
    )
    assert min_comp_entity_id is not None
    min_comp_entity = hass.states.get(min_comp_entity_id)
    assert float(min_comp_entity.state) == 18.0

    # Call number.set_value service to change threshold
    await hass.services.async_call(
        "number",
        "set_value",
        {"entity_id": min_comp_entity_id, "value": 16.0},
        blocking=True,
    )
    await hass.async_block_till_done()

    # Verify state updated and persisted to options
    updated_state = hass.states.get(min_comp_entity_id)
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


async def test_area_threshold_numbers_on_area_device(
    hass: HomeAssistant, mock_area_registry, mock_states, enable_custom_integrations
):
    """Each area exposes its 6 threshold overrides as CONFIG entities on its device."""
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
        unique_id="comfort_assistant_test_unique_id_area_numbers",
    )
    mock_config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    # 10 global thresholds plus the 6 per-area overrides.
    assert len(hass.states.async_all("number")) == 16

    entry_id = mock_config_entry.entry_id
    entity_reg = er.async_get(hass)
    device_reg = dr.async_get(hass)
    area_device = device_reg.async_get_child_device_by_identifier(
        (DOMAIN, f"{entry_id}_living_room"), entry_id
    )
    assert area_device is not None

    for category, key in (
        ("temperature", "min_comfortable"),
        ("temperature", "max_comfortable"),
        ("humidity", "min_comfortable"),
        ("humidity", "max_comfortable"),
        ("humidity", "mold_medium"),
        ("humidity", "mold_high"),
    ):
        unique_id = f"{entry_id}_living_room_threshold_{category}_{key}"
        entity_id = entity_reg.async_get_entity_id("number", DOMAIN, unique_id)
        assert entity_id is not None, unique_id
        registry_entry = entity_reg.async_get(entity_id)
        assert registry_entry.device_id == area_device.id
        assert registry_entry.entity_category == EntityCategory.CONFIG

    # Without an override the number shows the effective value:
    # the global threshold, here the built-in default.
    min_temp_entity_id = entity_reg.async_get_entity_id(
        "number",
        DOMAIN,
        f"{entry_id}_living_room_threshold_temperature_min_comfortable",
    )
    assert float(hass.states.get(min_temp_entity_id).state) == 18.0


async def test_area_threshold_override_write_affects_only_its_area(
    hass: HomeAssistant, mock_area_registry, mock_states, enable_custom_integrations
):
    """Writing a per-area number persists the override and affects its area only."""
    mock_states(
        "weather.forecast_home",
        "sunny",
        {"temperature": 15.0, "humidity": 60.0},
    )
    mock_states("sensor.living_room_temperature", "19.0")
    mock_states("sensor.living_room_humidity", "50.0")
    mock_states("sensor.bedroom_temperature", "19.0")
    mock_states("sensor.bedroom_humidity", "50.0")

    mock_config_entry = MockConfigEntry(
        domain=DOMAIN,
        title="Home",
        data={
            CONF_OUTDOOR: {
                CONF_OUTDOOR_WEATHER_ENTITY: "weather.forecast_home",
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
                ]
            },
        },
        unique_id="comfort_assistant_test_unique_id_area_write",
    )
    mock_config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    entry_id = mock_config_entry.entry_id
    entity_reg = er.async_get(hass)
    area_number_id = entity_reg.async_get_entity_id(
        "number",
        DOMAIN,
        f"{entry_id}_living_room_threshold_temperature_min_comfortable",
    )
    assert area_number_id is not None

    # Without an override both areas are evaluated with the global 18.0.
    assert (
        hass.states.get("sensor.comfort_living_room_temperature").attributes["status"]
        == "comfortable"
    )
    assert (
        hass.states.get("sensor.comfort_bedroom_temperature").attributes["status"]
        == "comfortable"
    )

    await hass.services.async_call(
        "number",
        "set_value",
        {"entity_id": area_number_id, "value": 20.0},
        blocking=True,
    )
    await hass.async_block_till_done()

    # The override is persisted in the entry options.
    assert mock_config_entry.options[CONF_OVERRIDES] == {
        "living_room": {CONF_TEMP: {CONF_MIN_COMFORTABLE: 20.0}}
    }
    # The number shows the new effective value.
    assert float(hass.states.get(area_number_id).state) == 20.0

    # The override applies in place (no entry reload): the living room
    # (19.0 < 20.0) is cold, the bedroom stays comfortable on the global 18.0.
    assert (
        hass.states.get("sensor.comfort_living_room_temperature").attributes["status"]
        == "cold"
    )
    assert (
        hass.states.get("sensor.comfort_bedroom_temperature").attributes["status"]
        == "comfortable"
    )
