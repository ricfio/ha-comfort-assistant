from __future__ import annotations

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.comfort_assistant.const import (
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
    CONF_THRESHOLDS,
)


@pytest.fixture
def mock_area_registry(hass: HomeAssistant) -> ar.AreaRegistry:
    """Mock Home Assistant area registry with sample areas."""
    area_reg = ar.async_get(hass)
    area_reg.async_create(name="Living Room")
    area_reg.async_create(name="Bedroom")
    return area_reg


@pytest.fixture
def mock_config_entry() -> MockConfigEntry:
    """Mock config entry for comfort integration (data: structure, options: settings)."""
    return MockConfigEntry(
        version=1,
        minor_version=1,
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
                ]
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
        source="user",
        unique_id="comfort_assistant_test_unique_id",
    )


@pytest.fixture
def mock_states(hass: HomeAssistant):
    """Fixture to set states easily in Home Assistant."""

    def _set_state(entity_id: str, state: str, attributes: dict | None = None):
        hass.states.async_set(entity_id, state, attributes or {})

    return _set_state
