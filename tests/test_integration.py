from __future__ import annotations

from datetime import timedelta
from unittest import mock

from homeassistant.core import HomeAssistant, callback
from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.comfort.const import (
    DOMAIN,
    YAML_ENTRY_ID,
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
from custom_components.comfort.coordinator import ComfortDataUpdateCoordinator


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


def _living_room_entry() -> MockConfigEntry:
    """Entry monitoring one area through configured sensors."""
    return MockConfigEntry(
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
                    }
                ]
            },
        },
        unique_id="comfort_test_unique_id",
    )


async def test_single_shared_coordinator_per_entry(
    hass: HomeAssistant, mock_area_registry, mock_states, enable_custom_integrations
):
    """Sensor and number platforms share one coordinator per entry."""
    mock_states(
        "weather.forecast_home", "sunny", {"temperature": 15.0, "humidity": 60.0}
    )
    mock_states("sensor.living_room_temperature", "21.5")
    mock_states("sensor.living_room_humidity", "50.0")

    mock_config_entry = _living_room_entry()
    with mock.patch(
        "custom_components.comfort.coordinator.async_track_state_change_event",
        side_effect=async_track_state_change_event,
    ) as track_mock:
        mock_config_entry.add_to_hass(hass)
        assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
        await hass.async_block_till_done()

    # One coordinator registered one set of state listeners for both
    # platforms (one coordinator each would register two).
    assert track_mock.call_count == 1
    coordinator = hass.data[DOMAIN][mock_config_entry.entry_id]["coordinator"]
    assert isinstance(coordinator, ComfortDataUpdateCoordinator)

    # Entities from both platforms were set up through it.
    assert hass.states.get("sensor.comfort_living_room_temperature") is not None
    assert len(hass.states.async_all("number")) == 10


async def test_yaml_setup_shares_single_coordinator(
    hass: HomeAssistant, mock_area_registry, mock_states, enable_custom_integrations
):
    """The YAML sensor and number platforms share one coordinator."""
    mock_states(
        "weather.forecast_home", "sunny", {"temperature": 15.0, "humidity": 60.0}
    )

    with mock.patch(
        "custom_components.comfort.coordinator.async_track_state_change_event",
        side_effect=async_track_state_change_event,
    ) as track_mock:
        assert await async_setup_component(
            hass,
            DOMAIN,
            {DOMAIN: {"internal": {CONF_INTERNAL_AREAS: ["living_room"]}}},
        )
        await hass.async_block_till_done()

    assert track_mock.call_count == 1
    assert hass.states.get("sensor.comfort_outdoor_temperature") is not None
    assert len(hass.states.async_all("number")) == 10

    # No config entry to unload: retire the coordinator explicitly, as
    # the config entry path does on unload.
    await hass.data[DOMAIN][YAML_ENTRY_ID]["coordinator"].async_shutdown()


async def test_coordinator_notifies_listeners_once_per_update(
    hass: HomeAssistant, mock_area_registry, mock_states, enable_custom_integrations
):
    """One refresh produces exactly one listener notification."""
    mock_states(
        "weather.forecast_home", "sunny", {"temperature": 15.0, "humidity": 60.0}
    )
    mock_states("sensor.living_room_temperature", "21.5")
    mock_states("sensor.living_room_humidity", "50.0")

    mock_config_entry = _living_room_entry()
    mock_config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    coordinator = hass.data[DOMAIN][mock_config_entry.entry_id]["coordinator"]
    updates: list[int] = []

    @callback
    def _count_update() -> None:
        updates.append(1)

    # Entity setup (one CoordinatorEntity per area sensor) requests a
    # refresh each, arming the debounce cooldown. A direct refresh
    # cancels pending debounced requests, so the state change below
    # hits an idle debouncer and refreshes immediately.
    await coordinator.async_refresh()
    remove_listener = coordinator.async_add_listener(_count_update)

    # One state change on a tracked sensor: one refresh, one
    # notification, and the area entity receives the new value.
    hass.states.async_set("sensor.living_room_temperature", "23.0")
    await hass.async_block_till_done()
    assert len(updates) == 1
    assert hass.states.get("sensor.comfort_living_room_temperature").state == "23.0"

    # A direct refresh (the threshold write path) also notifies once,
    # not once here and once from inside the update.
    await coordinator.async_refresh()
    assert len(updates) == 2

    remove_listener()


async def test_rapid_state_changes_are_coalesced(
    hass: HomeAssistant, mock_area_registry, mock_states, enable_custom_integrations
):
    """Bursts of state changes coalesce into one refresh plus one trailing."""
    mock_states(
        "weather.forecast_home", "sunny", {"temperature": 15.0, "humidity": 60.0}
    )
    mock_states("sensor.living_room_temperature", "21.5")
    mock_states("sensor.living_room_humidity", "50.0")

    mock_config_entry = _living_room_entry()
    mock_config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    coordinator = hass.data[DOMAIN][mock_config_entry.entry_id]["coordinator"]
    updates: list[int] = []

    @callback
    def _count_update() -> None:
        updates.append(1)

    # Idle the debouncer armed during entity setup (see the comment in
    # test_coordinator_notifies_listeners_once_per_update).
    await coordinator.async_refresh()
    remove_listener = coordinator.async_add_listener(_count_update)

    for value in ("22.0", "23.0", "24.0"):
        hass.states.async_set("sensor.living_room_temperature", value)
    await hass.async_block_till_done()

    # The three changes coalesce into one immediate refresh, which
    # reads the latest value; the entity is updated exactly once.
    assert len(updates) == 1
    assert hass.states.get("sensor.comfort_living_room_temperature").state == "24.0"

    # After the debounce cooldown the coalesced requests run once more.
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=11))
    await hass.async_block_till_done()
    assert len(updates) == 2
    assert hass.states.get("sensor.comfort_living_room_temperature").state == "24.0"

    remove_listener()


async def test_unload_retires_coordinator(
    hass: HomeAssistant, mock_area_registry, mock_states, enable_custom_integrations
):
    """Unloading stops the coordinator: no stale listeners survive a reload."""
    mock_states(
        "weather.forecast_home", "sunny", {"temperature": 15.0, "humidity": 60.0}
    )
    mock_states("sensor.living_room_temperature", "21.5")
    mock_states("sensor.living_room_humidity", "50.0")

    mock_config_entry = _living_room_entry()
    mock_config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    coordinator = hass.data[DOMAIN][mock_config_entry.entry_id]["coordinator"]
    assert coordinator.data["living_room"].temperature == 21.5

    assert await hass.config_entries.async_unload(mock_config_entry.entry_id)
    await hass.async_block_till_done()
    assert mock_config_entry.entry_id not in hass.data[DOMAIN]

    # State changes after unload must not refresh the retired coordinator.
    hass.states.async_set("sensor.living_room_temperature", "30.0")
    await hass.async_block_till_done()
    assert coordinator.data["living_room"].temperature == 21.5

    # Reloading sets up a fresh coordinator that reads the new value.
    assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()
    new_coordinator = hass.data[DOMAIN][mock_config_entry.entry_id]["coordinator"]
    assert new_coordinator is not coordinator
    assert new_coordinator.data["living_room"].temperature == 30.0
