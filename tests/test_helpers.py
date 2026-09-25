from __future__ import annotations

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.comfort.helpers import (
    format_value,
    async_detect_area_entities,
    async_get_target_areas,
    normalize_area_configs,
    parse_area_config,
    validate_outdoor_sensors,
)
from custom_components.comfort.const import (
    CONF_OUTDOOR_TEMPERATURE_SENSOR,
    CONF_OUTDOOR_HUMIDITY_SENSOR,
    CONF_HUMIDITY_SENSOR,
    CONF_TEMPERATURE_SENSOR,
    CONF_WINDOW_SENSOR,
)


@pytest.mark.parametrize(
    "val, sign, prefix, suffix, expected",
    [
        (12.34, False, "", "°C", "12.34°C"),
        (5.0, False, "", "", "5"),
        (3.5, True, "", "", "+3.5"),
        (2.0, True, "", "", "+2"),
        (0.0, True, "", "", "0"),
        (None, False, "", "", None),
        ("invalid", False, "", "", None),
    ],
)
def test_format_value(val, sign, prefix, suffix, expected):
    """Test format_value helper with various parameters."""
    assert format_value(val, sign, prefix, suffix) == expected


def test_validate_outdoor_sensors():
    """Test validate_outdoor_sensors helper."""
    conf = {
        CONF_OUTDOOR_TEMPERATURE_SENSOR: "sensor.ext_temp",
        CONF_OUTDOOR_HUMIDITY_SENSOR: "sensor.ext_hum",
    }
    assert validate_outdoor_sensors(conf) == ("sensor.ext_temp", "sensor.ext_hum")

    empty_conf = {}
    assert validate_outdoor_sensors(empty_conf) == (None, None)


async def test_async_get_target_areas(hass: HomeAssistant, mock_area_registry):
    """Test async_get_target_areas helper with and without filters."""
    all_areas = async_get_target_areas(hass, None)
    assert len(all_areas) >= 2
    assert all_areas[0][1] == {}

    # Uniform dict schema: match by area id...
    filtered = async_get_target_areas(hass, [{"area_id": "living_room"}])
    assert len(filtered) == 1
    assert filtered[0][0].name == "Living Room"
    assert filtered[0][1] == {}

    # ...or by the legacy area name key of a dict.
    by_name = async_get_target_areas(hass, [{"area_name": "Living Room"}])
    assert len(by_name) == 1
    assert by_name[0][0].name == "Living Room"

    dict_config = [
        {"area_id": "living_room", "window_sensor": "binary_sensor.living_room_window"}
    ]
    filtered_dict = async_get_target_areas(hass, dict_config)
    assert len(filtered_dict) == 1
    assert filtered_dict[0][0].name == "Living Room"
    assert filtered_dict[0][1] == {
        CONF_WINDOW_SENSOR: "binary_sensor.living_room_window"
    }


async def test_normalize_area_configs(hass: HomeAssistant, mock_area_registry):
    """Legacy string items become dicts; area names resolve to ids."""
    assert normalize_area_configs(hass, None) == []
    assert normalize_area_configs(hass, []) == []

    normalized = normalize_area_configs(
        hass,
        [
            "living_room",  # already an area id: kept
            "Bedroom",  # an area name: resolved to its id
            "no_such_area",  # unknown: kept as-is (matches nothing)
            {"area_id": "bedroom", "window_sensor": "binary_sensor.w"},
        ],
    )
    assert normalized == [
        {"area_id": "living_room"},
        {"area_id": "bedroom"},
        {"area_id": "no_such_area"},
        {"area_id": "bedroom", "window_sensor": "binary_sensor.w"},
    ]


def test_parse_area_config_rejects_strings():
    """Plain strings are no longer area configs (normalized at load)."""
    assert parse_area_config("living_room") == (None, {})


def test_parse_area_config_temperature_humidity_legacy_aliases():
    """Legacy temperature/humidity aliases are accepted in area configs."""
    area_id, sensors = parse_area_config(
        {"area_id": "living_room", "temperature": "sensor.t", "humidity": "sensor.h"}
    )
    assert area_id == "living_room"
    assert sensors == {
        CONF_TEMPERATURE_SENSOR: "sensor.t",
        CONF_HUMIDITY_SENSOR: "sensor.h",
    }


async def test_async_detect_area_entities_without_sensors(
    hass: HomeAssistant, mock_area_registry
):
    """No matching sensors in the area: nothing is detected."""
    detected = await async_detect_area_entities(hass, "living_room")
    assert detected == {"temperature": None, "humidity": None, "window": None}

    # Unknown area: same result.
    detected = await async_detect_area_entities(hass, "unknown_area")
    assert detected == {"temperature": None, "humidity": None, "window": None}


async def test_async_detect_area_entities_direct_and_via_device(
    hass: HomeAssistant, mock_area_registry
):
    """Detects sensors assigned to the area directly and through devices."""
    entity_reg = er.async_get(hass)

    # Sensors on a device placed in the area (no direct area assignment).
    config_entry = MockConfigEntry(domain="test")
    config_entry.add_to_hass(hass)
    device_reg = dr.async_get(hass)
    device = device_reg.async_get_or_create(
        config_entry_id=config_entry.entry_id, identifiers={("test", "climate_1")}
    )
    device_reg.async_update_device(device.id, area_id="living_room")
    for domain, unique_id, suggested_object_id, device_class in (
        ("sensor", "device_temp", "living_room_device_temperature", "temperature"),
        ("sensor", "device_hum", "living_room_device_humidity", "humidity"),
        ("binary_sensor", "device_window", "living_room_device_opening", "opening"),
    ):
        entity_reg.async_get_or_create(
            domain,
            "test",
            unique_id,
            device_id=device.id,
            original_device_class=device_class,
            suggested_object_id=suggested_object_id,
        )

    # Sensors assigned directly to the area, created after the device
    # ones: the direct assignment must win regardless of registry order.
    # Sensors with no or a different device class must be skipped.
    for domain, unique_id, suggested_object_id, device_class in (
        ("sensor", "direct_temp", "living_room_direct_temperature", "temperature"),
        ("sensor", "co2", "living_room_co2", "carbon_dioxide"),
        ("sensor", "no_class", "living_room_plain", None),
        ("binary_sensor", "door", "living_room_door", "door"),
    ):
        entry = entity_reg.async_get_or_create(
            domain,
            "test",
            unique_id,
            original_device_class=device_class,
            suggested_object_id=suggested_object_id,
        )
        entity_reg.async_update_entity(entry.entity_id, area_id="living_room")

    detected = await async_detect_area_entities(hass, "living_room")
    assert detected == {
        "temperature": "sensor.living_room_direct_temperature",
        "humidity": "sensor.living_room_device_humidity",
        # The door contact assigned to the area is never proposed.
        "window": "binary_sensor.living_room_device_opening",
    }


async def test_async_detect_area_entities_prefers_area_registry_assignment(
    hass: HomeAssistant, mock_area_registry
):
    """The sensor assigned to the area in the area registry wins."""
    entity_reg = er.async_get(hass)
    entries: dict[str, object] = {}
    for unique_id, suggested_object_id, device_class in (
        ("assigned_temp", "living_room_thermostat", "temperature"),
        ("assigned_hum", "living_room_hygrometer", "humidity"),
        ("other_temp", "living_room_other_temperature", "temperature"),
    ):
        entry = entity_reg.async_get_or_create(
            "sensor",
            "test",
            unique_id,
            original_device_class=device_class,
            suggested_object_id=suggested_object_id,
        )
        entity_reg.async_update_entity(entry.entity_id, area_id="living_room")
        entries[unique_id] = entry

    # The area registry validates that the assigned entity exists as a
    # state with the matching device class.
    hass.states.async_set(
        entries["assigned_temp"].entity_id, "21.0", {"device_class": "temperature"}
    )
    hass.states.async_set(
        entries["assigned_hum"].entity_id, "50.0", {"device_class": "humidity"}
    )
    mock_area_registry.async_update(
        "living_room",
        temperature_entity_id=entries["assigned_temp"].entity_id,
        humidity_entity_id=entries["assigned_hum"].entity_id,
    )

    detected = await async_detect_area_entities(hass, "living_room")
    assert detected == {
        "temperature": entries["assigned_temp"].entity_id,
        "humidity": entries["assigned_hum"].entity_id,
        "window": None,
    }


async def test_async_detect_area_entities_window_priority(
    hass: HomeAssistant, mock_area_registry
):
    """The window device class wins over opening; doors are never proposed."""
    entity_reg = er.async_get(hass)
    for unique_id, suggested_object_id, device_class in (
        # Created first: a lower-priority match must not win by order.
        ("opening_contact", "living_room_contact_opening", "opening"),
        ("door_contact", "living_room_contact_door", "door"),
        ("window_contact", "living_room_contact_window", "window"),
    ):
        entry = entity_reg.async_get_or_create(
            "binary_sensor",
            "test",
            unique_id,
            original_device_class=device_class,
            suggested_object_id=suggested_object_id,
        )
        entity_reg.async_update_entity(entry.entity_id, area_id="living_room")

    detected = await async_detect_area_entities(hass, "living_room")
    assert detected["window"] == "binary_sensor.living_room_contact_window"
