from __future__ import annotations

import pytest
from homeassistant.core import HomeAssistant

from custom_components.comfort.helpers import (
    format_value,
    async_get_target_areas,
    validate_outdoor_sensors,
)
from custom_components.comfort.const import (
    CONF_OUTDOOR_TEMPERATURE_SENSOR,
    CONF_OUTDOOR_HUMIDITY_SENSOR,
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

    filtered = async_get_target_areas(hass, ["Living Room"])
    assert len(filtered) == 1
    assert filtered[0][0].name == "Living Room"
    assert filtered[0][1] == {}

    dict_config = [
        {"area_id": "living_room", "window_sensor": "binary_sensor.living_room_window"}
    ]
    filtered_dict = async_get_target_areas(hass, dict_config)
    assert len(filtered_dict) == 1
    assert filtered_dict[0][0].name == "Living Room"
    assert filtered_dict[0][1] == {
        CONF_WINDOW_SENSOR: "binary_sensor.living_room_window"
    }
