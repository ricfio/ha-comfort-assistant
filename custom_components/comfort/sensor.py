from __future__ import annotations

import logging

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.typing import ConfigType

from .const import (
    DOMAIN,
    CONF_OUTDOOR,
    CONF_OUTDOOR_WEATHER_ENTITY,
    DEFAULT_WEATHER_ENTITY,
    YAML_ENTRY_ID,
)
from .coordinator import ComfortDataUpdateCoordinator, async_get_shared_coordinator
from .helpers import validate_outdoor_sensors
from .entities import (
    ComfortOutdoorTemperatureSensor,
    ComfortOutdoorRelativeHumiditySensor,
    ComfortOutdoorAbsoluteHumiditySensor,
    ComfortOutdoorDewPointSensor,
    ComfortGroupTemperatureSensor,
    ComfortGroupRelativeHumiditySensor,
    ComfortGroupAbsoluteHumiditySensor,
    ComfortGroupDewPointSensor,
    ComfortGroupAlertsSensor,
    ComfortAreaTemperatureSensor,
    ComfortAreaHumiditySensor,
    ComfortAreaAdvancedHumiditySensor,
    ComfortAreaAbsoluteHumiditySensor,
    ComfortAreaDewPointSensor,
    ComfortAreaAlertsSensor,
    ComfortAreaAdviceSensor,
    ComfortAreaWindowSensor,
    ComfortAreaHeatingSensor,
    ComfortAreaCoolingSensor,
    ComfortAreaDehumidificationSensor,
    ComfortAreaCo2Sensor,
    ComfortAreaPresenceSensor,
    ComfortAreaScoreSensor,
)

_LOGGER = logging.getLogger(__name__)


def _create_outdoor_entities(
    hass: HomeAssistant,
    outdoor_temperature_sensor: str | None,
    outdoor_humidity_sensor: str | None,
    weather_entity: str | None = None,
    entry_id: str = "comfort",
) -> list[SensorEntity]:
    """Create outdoor comfort sensors."""
    return [
        ComfortOutdoorTemperatureSensor(
            hass,
            outdoor_temperature_sensor,
            outdoor_humidity_sensor,
            weather_entity=weather_entity,
            entry_id=entry_id,
        ),
        ComfortOutdoorRelativeHumiditySensor(
            hass,
            outdoor_temperature_sensor,
            outdoor_humidity_sensor,
            weather_entity=weather_entity,
            entry_id=entry_id,
        ),
        ComfortOutdoorAbsoluteHumiditySensor(
            hass,
            outdoor_temperature_sensor,
            outdoor_humidity_sensor,
            weather_entity=weather_entity,
            entry_id=entry_id,
        ),
        ComfortOutdoorDewPointSensor(
            hass,
            outdoor_temperature_sensor,
            outdoor_humidity_sensor,
            weather_entity=weather_entity,
            entry_id=entry_id,
        ),
    ]


def _create_home_entities(
    coordinator: ComfortDataUpdateCoordinator,
    area_ids: list[str],
    entry_id: str = "comfort",
    entry_title: str = "Home",
) -> list[SensorEntity]:
    """Create home-level aggregated sensors.

    The aggregations read the shared coordinator, so they receive the
    monitored area ids instead of entity ids to scrape.
    """
    if not area_ids:
        return []
    return [
        ComfortGroupTemperatureSensor(
            coordinator, area_ids, entry_id=entry_id, entry_title=entry_title
        ),
        ComfortGroupRelativeHumiditySensor(
            coordinator, area_ids, entry_id=entry_id, entry_title=entry_title
        ),
        ComfortGroupAbsoluteHumiditySensor(
            coordinator, area_ids, entry_id=entry_id, entry_title=entry_title
        ),
        ComfortGroupDewPointSensor(
            coordinator, area_ids, entry_id=entry_id, entry_title=entry_title
        ),
        ComfortGroupAlertsSensor(
            coordinator, area_ids, entry_id=entry_id, entry_title=entry_title
        ),
    ]


async def async_setup_platform(
    hass: HomeAssistant,
    config: ConfigType,
    async_add_entities: AddEntitiesCallback,
    discovery_info=None,
) -> None:
    """Set up the Comfort sensors platform from YAML configuration."""
    domain_config = hass.data.get(DOMAIN, {}).get("yaml", config.get(DOMAIN, {}))
    yaml_name = domain_config.get("name", "Home")
    await _async_setup_sensors(
        hass,
        domain_config,
        async_add_entities,
        entry_id=YAML_ENTRY_ID,
        entry_title=yaml_name,
    )


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the Comfort sensors platform from a single config entry."""
    # Structural configuration from data, thresholds/overrides from options.
    domain_config = {**entry.data, **entry.options}
    await _async_setup_sensors(
        hass,
        domain_config,
        async_add_entities,
        entry_id=entry.entry_id,
        entry_title=entry.title,
    )


async def _async_setup_sensors(
    hass: HomeAssistant,
    domain_config: dict,
    async_add_entities: AddEntitiesCallback,
    entry_id: str = "comfort",
    entry_title: str = "Home",
) -> None:
    """Set up the Comfort sensors platform.

    The coordinator is shared with the number platform: one per entry,
    created by the integration setup and retrieved from hass.data.
    """
    coordinator = await async_get_shared_coordinator(hass, entry_id, domain_config)

    entities: list[SensorEntity] = []

    outdoor_conf = domain_config.get(CONF_OUTDOOR, {})
    outdoor_temperature, outdoor_humidity = validate_outdoor_sensors(outdoor_conf)
    # The configured weather entity is the fallback for the outdoor sensors;
    # the default applies here only, never in the entity read methods.
    weather_entity = (
        outdoor_conf.get(CONF_OUTDOOR_WEATHER_ENTITY) or DEFAULT_WEATHER_ENTITY
    )
    entities.extend(
        _create_outdoor_entities(
            hass,
            outdoor_temperature,
            outdoor_humidity,
            weather_entity=weather_entity,
            entry_id=entry_id,
        )
    )

    area_ids: list[str] = []

    for area_id, area_data in coordinator.data.items():
        area_ids.append(area_id)
        entities.extend(
            [
                ComfortAreaTemperatureSensor(
                    coordinator,
                    area_id,
                    area_data.area_name,
                    area_data.area_slug,
                    entry_id=entry_id,
                ),
                ComfortAreaHumiditySensor(
                    coordinator,
                    area_id,
                    area_data.area_name,
                    area_data.area_slug,
                    entry_id=entry_id,
                ),
                ComfortAreaAdvancedHumiditySensor(
                    coordinator,
                    area_id,
                    area_data.area_name,
                    area_data.area_slug,
                    entry_id=entry_id,
                ),
                ComfortAreaAbsoluteHumiditySensor(
                    coordinator,
                    area_id,
                    area_data.area_name,
                    area_data.area_slug,
                    entry_id=entry_id,
                ),
                ComfortAreaDewPointSensor(
                    coordinator,
                    area_id,
                    area_data.area_name,
                    area_data.area_slug,
                    entry_id=entry_id,
                ),
                ComfortAreaAlertsSensor(
                    coordinator,
                    area_id,
                    area_data.area_name,
                    area_data.area_slug,
                    entry_id=entry_id,
                ),
                ComfortAreaAdviceSensor(
                    coordinator,
                    area_id,
                    area_data.area_name,
                    area_data.area_slug,
                    entry_id=entry_id,
                ),
                ComfortAreaWindowSensor(
                    coordinator,
                    area_id,
                    area_data.area_name,
                    area_data.area_slug,
                    entry_id=entry_id,
                ),
                ComfortAreaHeatingSensor(
                    coordinator,
                    area_id,
                    area_data.area_name,
                    area_data.area_slug,
                    entry_id=entry_id,
                ),
                ComfortAreaCoolingSensor(
                    coordinator,
                    area_id,
                    area_data.area_name,
                    area_data.area_slug,
                    entry_id=entry_id,
                ),
                ComfortAreaDehumidificationSensor(
                    coordinator,
                    area_id,
                    area_data.area_name,
                    area_data.area_slug,
                    entry_id=entry_id,
                ),
                ComfortAreaCo2Sensor(
                    coordinator,
                    area_id,
                    area_data.area_name,
                    area_data.area_slug,
                    entry_id=entry_id,
                ),
                ComfortAreaPresenceSensor(
                    coordinator,
                    area_id,
                    area_data.area_name,
                    area_data.area_slug,
                    entry_id=entry_id,
                ),
                ComfortAreaScoreSensor(
                    coordinator,
                    area_id,
                    area_data.area_name,
                    area_data.area_slug,
                    entry_id=entry_id,
                ),
            ]
        )

    entities.extend(
        _create_home_entities(
            coordinator,
            area_ids,
            entry_id=entry_id,
            entry_title=entry_title,
        )
    )

    async_add_entities(entities, True)
