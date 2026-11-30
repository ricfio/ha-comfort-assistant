from __future__ import annotations

from datetime import timedelta
from unittest import mock

from homeassistant import data_entry_flow
from homeassistant.core import HomeAssistant, callback
from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.device_registry import DeviceEntryType
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.comfort_assistant.const import (
    DOMAIN,
    YAML_ENTRY_ID,
    SERVICE_FORCE_REFRESH,
    CONF_AREA_ID,
    CONF_HUMIDITY_SENSOR,
    CONF_MIN_COMFORTABLE,
    CONF_OUTDOOR,
    CONF_OUTDOOR_WEATHER_ENTITY,
    CONF_OUTDOOR_TEMPERATURE_SENSOR,
    CONF_OUTDOOR_HUMIDITY_SENSOR,
    CONF_INTERNAL,
    CONF_INTERNAL_AREAS,
    CONF_TEMP,
    CONF_TEMPERATURE_SENSOR,
    CONF_CO2_SENSOR,
    CONF_THRESHOLDS,
)
from custom_components.comfort_assistant.coordinator import ComfortDataUpdateCoordinator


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
        unique_id="comfort_assistant_test_unique_id",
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
        unique_id="comfort_assistant_test_unique_id",
    )

    mock_config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    state = hass.states.get("sensor.comfort_outdoor_temperature")
    assert state is not None
    assert float(state.state) == 12.5
    state = hass.states.get("sensor.comfort_outdoor_humidity")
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
        unique_id="comfort_assistant_test_unique_id",
    )


def _two_areas_entry() -> MockConfigEntry:
    """Entry monitoring two areas through configured sensors."""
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
                        CONF_CO2_SENSOR: "sensor.living_room_co2",
                    },
                    {
                        CONF_AREA_ID: "bedroom",
                        CONF_TEMPERATURE_SENSOR: "sensor.bedroom_temperature",
                        CONF_HUMIDITY_SENSOR: "sensor.bedroom_humidity",
                        CONF_CO2_SENSOR: "sensor.bedroom_co2",
                    },
                ]
            },
        },
        unique_id="comfort_assistant_test_unique_id",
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
        "custom_components.comfort_assistant.coordinator.async_track_state_change_event",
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
    # 10 global thresholds plus the 6 per-area overrides of the one area.
    assert len(hass.states.async_all("number")) == 16


async def test_yaml_setup_shares_single_coordinator(
    hass: HomeAssistant, mock_area_registry, mock_states, enable_custom_integrations
):
    """The YAML sensor and number platforms share one coordinator."""
    mock_states(
        "weather.forecast_home", "sunny", {"temperature": 15.0, "humidity": 60.0}
    )

    with mock.patch(
        "custom_components.comfort_assistant.coordinator.async_track_state_change_event",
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
    # 10 global thresholds plus the 6 per-area overrides of the one area.
    assert len(hass.states.async_all("number")) == 16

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
    # reads the first value in the burst; the entity is updated once.
    assert len(updates) == 1
    assert hass.states.get("sensor.comfort_living_room_temperature").state == "22.0"

    # After the debounce cooldown the coalesced requests run once more.
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=11))
    await hass.async_block_till_done()
    assert len(updates) == 2
    assert hass.states.get("sensor.comfort_living_room_temperature").state == "24.0"

    remove_listener()


async def test_force_refresh_service_bypasses_debounce(
    hass: HomeAssistant, mock_area_registry, mock_states, enable_custom_integrations
):
    """The service refreshes immediately while the debounce cooldown is armed."""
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

    # One state change refreshes immediately (idle debouncer); the next
    # one inside the debounce cooldown is swallowed: the coordinator
    # keeps the value read by the first refresh.
    hass.states.async_set("sensor.living_room_temperature", "26.0")
    await hass.async_block_till_done()
    assert len(updates) == 1
    assert coordinator.data["living_room"].temperature == 26.0

    hass.states.async_set("sensor.living_room_temperature", "27.0")
    await hass.async_block_till_done()
    assert len(updates) == 1
    assert coordinator.data["living_room"].temperature == 26.0

    # The service bypasses the debounce: one immediate refresh with the
    # current sensor values, before the call returns.
    await hass.services.async_call(DOMAIN, SERVICE_FORCE_REFRESH, blocking=True)
    await hass.async_block_till_done()
    assert len(updates) == 2
    assert coordinator.data["living_room"].temperature == 27.0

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


async def test_group_sensors_aggregate_from_coordinator(
    hass: HomeAssistant, mock_area_registry, mock_states, enable_custom_integrations
):
    """Home aggregates read the coordinator; renames of area entities do not break them."""
    mock_states(
        "weather.forecast_home", "sunny", {"temperature": 15.0, "humidity": 60.0}
    )
    mock_states("sensor.living_room_temperature", "21.5")
    mock_states("sensor.living_room_humidity", "50.0")
    mock_states("sensor.bedroom_temperature", "19.0")
    mock_states("sensor.bedroom_humidity", "55.0")
    mock_states("sensor.living_room_co2", "800")
    mock_states("sensor.bedroom_co2", "1200")

    mock_config_entry = _two_areas_entry()
    mock_config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    # Indoor aggregates average the available values from both areas.
    assert float(hass.states.get("sensor.comfort_indoor_temperature").state) == 20.25
    assert float(hass.states.get("sensor.comfort_indoor_humidity").state) == 52.5
    assert float(hass.states.get("sensor.comfort_indoor_absolute_humidity").state) > 0
    assert float(hass.states.get("sensor.comfort_indoor_dew_point").state) > 0
    assert float(hass.states.get("sensor.comfort_indoor_co2").state) == 1000.0

    # Rename the living room comfort entity as a user would from the UI.
    # The old implementation scraped ids like this one: once renamed, the
    # area silently dropped out of every home aggregation.
    entity_reg = er.async_get(hass)
    entity_reg.async_update_entity(
        "sensor.comfort_living_room_temperature",
        new_entity_id="sensor.living_room_comfort_temperature",
    )
    await hass.async_block_till_done()

    # Idle the debouncer armed during entity setup (see the comment in
    # test_coordinator_notifies_listeners_once_per_update).
    coordinator = hass.data[DOMAIN][mock_config_entry.entry_id]["coordinator"]
    await coordinator.async_refresh()

    # A source sensor change still reaches the aggregation for both areas.
    hass.states.async_set("sensor.living_room_temperature", "25.0")
    await hass.async_block_till_done()

    # Average of 25.0 and 19.0: the renamed entity is not scraped at all.
    assert float(hass.states.get("sensor.comfort_indoor_temperature").state) == 22.0


async def test_group_sensors_unknown_without_area_data(
    hass: HomeAssistant, mock_area_registry, mock_states, enable_custom_integrations
):
    """Areas whose sensors have no data leave the home aggregates unknown."""
    mock_states(
        "weather.forecast_home", "sunny", {"temperature": 15.0, "humidity": 60.0}
    )

    mock_config_entry = _two_areas_entry()
    mock_config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    # The areas are configured but their sensors have no states: the
    # aggregates exist and report unknown, without errors.
    assert hass.states.get("sensor.comfort_indoor_temperature").state == "unknown"
    assert hass.states.get("sensor.comfort_indoor_humidity").state == "unknown"
    assert hass.states.get("sensor.comfort_indoor_absolute_humidity").state == "unknown"
    assert hass.states.get("sensor.comfort_indoor_dew_point").state == "unknown"
    assert hass.states.get("sensor.comfort_indoor_co2").state == "unknown"


async def test_devices_registered_without_connectivity_links(
    hass: HomeAssistant, mock_area_registry, mock_states, enable_custom_integrations
):
    """The service and logical group devices have no connectivity links."""
    mock_states(
        "weather.forecast_home", "sunny", {"temperature": 15.0, "humidity": 60.0}
    )
    mock_states("sensor.living_room_temperature", "21.5")
    mock_states("sensor.living_room_humidity", "50.0")

    mock_config_entry = _living_room_entry()
    mock_config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    entry_id = mock_config_entry.entry_id
    device_reg = dr.async_get(hass)

    # Root represents the Comfort Assistant service for this config entry.
    root = device_reg.async_get_device_by_identifier((DOMAIN, entry_id), entry_id)
    assert root is not None
    assert root.name == "Comfort Assistant"
    assert root.entry_type == DeviceEntryType.SERVICE
    assert entry_id in root.config_entries

    # Indoor Comfort groups the home sensors and global thresholds.
    indoor = device_reg.async_get_device_by_identifier(
        (DOMAIN, f"{entry_id}_indoor"), entry_id
    )
    assert indoor is not None
    assert indoor.name == "Indoor"
    assert indoor.via_device_id is None

    # Outdoor Comfort groups the outdoor sensors.
    outdoor = device_reg.async_get_device_by_identifier(
        (DOMAIN, f"{entry_id}_outdoor"), entry_id
    )
    assert outdoor is not None
    assert outdoor.name == "Outdoor"
    assert outdoor.via_device_id is None

    # Areas are represented as child devices of the indoor grouping device.
    area = device_reg.async_get_child_device_by_identifier(
        (DOMAIN, f"{entry_id}_living_room"), entry_id
    )
    assert area is not None
    assert area.name == "Living Room"
    assert area.parent_device_id == indoor.id

    # Group entity IDs use the indoor naming alongside the indoor device.
    entity_reg = er.async_get(hass)
    for domain, uid in (
        ("sensor", f"{entry_id}_indoor_temperature"),
        ("sensor", f"{entry_id}_outdoor_temperature"),
        ("sensor", f"{entry_id}_living_room_temperature"),
        ("number", f"{entry_id}_threshold_temperature_min_comfortable"),
    ):
        assert entity_reg.async_get_entity_id(domain, DOMAIN, uid) is not None


async def test_device_root_renamed_on_migrated_entry(
    hass: HomeAssistant, mock_area_registry, mock_states, enable_custom_integrations
):
    """A pre-existing Indoor Comfort device becomes the grouping-named root."""
    mock_states(
        "weather.forecast_home", "sunny", {"temperature": 15.0, "humidity": 60.0}
    )
    mock_states("sensor.living_room_temperature", "21.5")
    mock_states("sensor.living_room_humidity", "50.0")

    mock_config_entry = _living_room_entry()
    mock_config_entry.add_to_hass(hass)

    # Simulate the previous version: entity platform registered the old
    # device from the entity device_info, named "Indoor Comfort".
    device_reg = dr.async_get(hass)
    old_device = device_reg.async_get_or_create(
        config_entry_id=mock_config_entry.entry_id,
        identifiers={(DOMAIN, mock_config_entry.entry_id)},
        name="Indoor Comfort",
        manufacturer="Comfort Assistant",
        model="Group Comfort Engine",
    )
    assert old_device.name == "Indoor Comfort"
    old_indoor_device = device_reg.async_get_or_create(
        config_entry_id=mock_config_entry.entry_id,
        identifiers={(DOMAIN, f"{mock_config_entry.entry_id}_indoor")},
        name="Indoor Comfort",
        manufacturer="Comfort Assistant",
        model="Group Comfort Engine",
        via_device_id=old_device.id,
    )

    assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    # Same identifier, renamed to the grouping name: the old device is
    # now the root, not a second device.
    root = device_reg.async_get_device_by_identifier(
        (DOMAIN, mock_config_entry.entry_id), mock_config_entry.entry_id
    )
    assert root is not None
    assert root.id == old_device.id
    assert root.name == "Comfort Assistant"

    # Indoor Comfort remains a separate device without a connectivity link.
    indoor = device_reg.async_get_device_by_identifier(
        (DOMAIN, f"{mock_config_entry.entry_id}_indoor"),
        mock_config_entry.entry_id,
    )
    assert indoor is not None
    assert indoor.name == "Indoor"
    assert root.entry_type == DeviceEntryType.SERVICE
    assert indoor.id == old_indoor_device.id
    assert indoor.via_device_id is None


async def test_migrate_v1_string_areas_to_uniform_dicts(
    hass: HomeAssistant, mock_area_registry, mock_states, enable_custom_integrations
):
    """v1 entries: plain-string areas become uniform dicts on migration."""
    mock_states(
        "weather.forecast_home", "sunny", {"temperature": 15.0, "humidity": 60.0}
    )

    mock_config_entry = MockConfigEntry(
        domain=DOMAIN,
        title="Home",
        version=1,
        data={
            CONF_OUTDOOR: {
                CONF_OUTDOOR_WEATHER_ENTITY: "weather.forecast_home",
            },
            CONF_INTERNAL: {
                CONF_INTERNAL_AREAS: [
                    # v1 stored areas without sensors as plain id strings.
                    "living_room",
                    {
                        CONF_AREA_ID: "bedroom",
                        CONF_TEMPERATURE_SENSOR: "sensor.bedroom_temperature",
                    },
                ]
            },
        },
        unique_id="comfort_assistant_test_migration_v1",
    )
    mock_config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    assert mock_config_entry.version == 2
    assert mock_config_entry.data[CONF_INTERNAL][CONF_INTERNAL_AREAS] == [
        {CONF_AREA_ID: "living_room"},
        {
            CONF_AREA_ID: "bedroom",
            CONF_TEMPERATURE_SENSOR: "sensor.bedroom_temperature",
        },
    ]

    # Explicitly configured sensors remain linked through migration.
    entity_reg = er.async_get(hass)
    assert (
        entity_reg.async_get_entity_id(
            "sensor",
            DOMAIN,
            f"{mock_config_entry.entry_id}_bedroom_temperature",
        )
        is not None
    )
    coordinator = hass.data[DOMAIN][mock_config_entry.entry_id]["coordinator"]
    assert set(coordinator.data) == {"living_room", "bedroom"}


async def test_migrate_v1_resolves_area_names(
    hass: HomeAssistant, mock_area_registry, mock_states, enable_custom_integrations
):
    """A v1 string matching no area id is resolved as an area name."""
    mock_states(
        "weather.forecast_home", "sunny", {"temperature": 15.0, "humidity": 60.0}
    )

    mock_config_entry = MockConfigEntry(
        domain=DOMAIN,
        title="Home",
        version=1,
        data={
            CONF_OUTDOOR: {
                CONF_OUTDOOR_WEATHER_ENTITY: "weather.forecast_home",
            },
            CONF_INTERNAL: {CONF_INTERNAL_AREAS: ["Living Room"]},
        },
        unique_id="comfort_assistant_test_migration_name",
    )
    mock_config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    assert mock_config_entry.version == 2
    assert mock_config_entry.data[CONF_INTERNAL][CONF_INTERNAL_AREAS] == [
        {CONF_AREA_ID: "living_room"}
    ]
    # The normalized area is monitored without inferring a sensor by name.
    coordinator = hass.data[DOMAIN][mock_config_entry.entry_id]["coordinator"]
    assert "living_room" in coordinator.data
    assert coordinator.data["living_room"].temperature_entity_id is None


async def test_migrate_v1_normalizes_legacy_structure_in_options(
    hass: HomeAssistant, mock_area_registry, mock_states, enable_custom_integrations
):
    """The oldest entries kept the structure in options: normalized too."""
    mock_states(
        "weather.forecast_home", "sunny", {"temperature": 15.0, "humidity": 60.0}
    )

    mock_config_entry = MockConfigEntry(
        domain=DOMAIN,
        title="Home",
        version=1,
        data={},
        options={
            CONF_OUTDOOR: {
                CONF_OUTDOOR_WEATHER_ENTITY: "weather.forecast_home",
            },
            CONF_INTERNAL: {CONF_INTERNAL_AREAS: ["living_room"]},
        },
        unique_id="comfort_assistant_test_migration_options",
    )
    mock_config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    assert mock_config_entry.version == 2
    assert mock_config_entry.options[CONF_INTERNAL][CONF_INTERNAL_AREAS] == [
        {CONF_AREA_ID: "living_room"}
    ]
    coordinator = hass.data[DOMAIN][mock_config_entry.entry_id]["coordinator"]
    assert "living_room" in coordinator.data
    assert coordinator.data["living_room"].temperature_entity_id is None


async def test_yaml_string_areas_normalized_at_load(
    hass: HomeAssistant, mock_area_registry, mock_states, enable_custom_integrations
):
    """Legacy YAML string areas are normalized to the uniform dict schema."""
    mock_states(
        "weather.forecast_home", "sunny", {"temperature": 15.0, "humidity": 60.0}
    )

    assert await async_setup_component(
        hass,
        DOMAIN,
        # Legacy YAML: an area referenced by its name.
        {DOMAIN: {"internal": {CONF_INTERNAL_AREAS: ["Living Room"]}}},
    )
    await hass.async_block_till_done()

    # The stored YAML config is normalized to the uniform dict schema...
    assert hass.data[DOMAIN]["yaml"]["internal"]["areas"] == [
        {CONF_AREA_ID: "living_room"}
    ]
    # ...and the area is monitored without inferring sensors by name.
    coordinator = hass.data[DOMAIN][YAML_ENTRY_ID]["coordinator"]
    assert "living_room" in coordinator.data
    assert coordinator.data["living_room"].temperature_entity_id is None

    # No config entry to unload: retire the coordinator explicitly, as
    # the config entry path does on unload.
    await hass.data[DOMAIN][YAML_ENTRY_ID]["coordinator"].async_shutdown()


async def test_options_save_applies_thresholds_without_reload(
    hass: HomeAssistant, mock_area_registry, mock_states, enable_custom_integrations
):
    """An options save syncs the coordinator config without reloading the entry."""
    mock_states(
        "weather.forecast_home", "sunny", {"temperature": 15.0, "humidity": 60.0}
    )
    mock_states("sensor.living_room_temperature", "19.0")
    mock_states("sensor.living_room_humidity", "50.0")

    mock_config_entry = _living_room_entry()
    mock_config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    coordinator = hass.data[DOMAIN][mock_config_entry.entry_id]["coordinator"]
    # Baseline: 19.0 is comfortable with the global minimum of 18.0.
    assert (
        hass.states.get("sensor.comfort_living_room_temperature").attributes["status"]
        == "comfortable"
    )

    result = await hass.config_entries.options.async_init(mock_config_entry.entry_id)
    assert result["step_id"] == "init"
    result2 = await hass.config_entries.options.async_configure(
        result["flow_id"], user_input={"temperature_min_comfortable": 20.0}
    )
    # The entry has one configured area: the overrides step follows.
    assert result2["step_id"] == "overrides"
    result3 = await hass.config_entries.options.async_configure(
        result["flow_id"], user_input={CONF_INTERNAL_AREAS: []}
    )
    assert result3["type"] == data_entry_flow.FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()

    # Same coordinator with the updated config, area re-evaluated:
    # no reload was needed (options hold only thresholds/overrides).
    assert hass.data[DOMAIN][mock_config_entry.entry_id]["coordinator"] is coordinator
    assert coordinator.config[CONF_THRESHOLDS][CONF_TEMP][CONF_MIN_COMFORTABLE] == 20.0
    assert (
        hass.states.get("sensor.comfort_living_room_temperature").attributes["status"]
        == "cold"
    )
