from __future__ import annotations

import logging

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.typing import ConfigType
from homeassistant.helpers import area_registry as ar
from homeassistant.util import slugify

from .const import (
    DOMAIN,
    CONF_EXTERNAL,
    CONF_INTERNAL,
    CONF_INTERNAL_AREAS,
    CONF_THRESHOLDS,
)
from .coordinator import ComfortDataUpdateCoordinator
from .helpers import validate_external_sensors, async_get_target_areas
from .entities import (
    ComfortExternalSensor,
    ComfortHomeSensor,
    ComfortHomeStatusSensor,
    ComfortAreaTemperatureSensor,
    ComfortAreaHumiditySensor,
    ComfortAreaAbsoluteHumiditySensor,
    ComfortAreaDewPointSensor,
    ComfortAreaAlertsSensor,
    ComfortAreaActionsSensor,
)

_LOGGER = logging.getLogger(__name__)


def _create_external_entities(
    hass: HomeAssistant,
    ext_temp_sensor: str | None,
    ext_hum_sensor: str | None,
    entry_id: str = "comfort",
    entry_title: str = "Home",
) -> list[SensorEntity]:
    """Create external comfort sensors."""
    return [
        ComfortExternalSensor(hass, "temperature", ext_temp_sensor, entry_id=entry_id, entry_title=entry_title),
        ComfortExternalSensor(hass, "relative_humidity", ext_hum_sensor, entry_id=entry_id, entry_title=entry_title),
        ComfortExternalSensor(
            hass, "absolute_humidity", ext_temp_sensor, ext_hum_sensor, entry_id=entry_id, entry_title=entry_title
        ),
    ]


def _create_home_entities(
    hass: HomeAssistant,
    area_slugs: list[str],
    thresholds_conf: dict,
    entry_id: str = "comfort",
    entry_title: str = "Home",
) -> list[SensorEntity]:
    """Create home-level aggregated sensors."""
    if not area_slugs:
        return []
    return [
        ComfortHomeSensor(hass, area_slugs, "temperature", entry_id=entry_id, entry_title=entry_title),
        ComfortHomeSensor(hass, area_slugs, "relative_humidity", entry_id=entry_id, entry_title=entry_title),
        ComfortHomeSensor(hass, area_slugs, "absolute_humidity", entry_id=entry_id, entry_title=entry_title),
        ComfortHomeSensor(hass, area_slugs, "dew_point", entry_id=entry_id, entry_title=entry_title),
        ComfortHomeStatusSensor(hass, area_slugs, thresholds_conf, entry_id=entry_id, entry_title=entry_title),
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
    await _async_setup_sensors(hass, domain_config, async_add_entities, entry_id="comfort_yaml", entry_title=yaml_name)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the Comfort sensors platform from a single config entry."""
    domain_config = entry.options if entry.options else entry.data
    await _async_setup_sensors(hass, domain_config, async_add_entities, entry_id=entry.entry_id, entry_title=entry.title)


async def _async_setup_sensors(
    hass: HomeAssistant,
    domain_config: dict,
    async_add_entities: AddEntitiesCallback,
    entry_id: str = "comfort",
    entry_title: str = "Home",
) -> None:
    """Set up the Comfort sensors platform using centralized coordinator and parent-child device structure."""
    coordinator = ComfortDataUpdateCoordinator(hass, domain_config)
    await coordinator.async_setup()

    entities: list[SensorEntity] = []

    ext_conf = domain_config.get(CONF_EXTERNAL, {})
    ext_temp, ext_hum = validate_external_sensors(ext_conf)
    entities.extend(_create_external_entities(hass, ext_temp, ext_hum, entry_id=entry_id, entry_title=entry_title))

    area_slugs: list[str] = []

    for area_id, area_data in coordinator.data.items():
        area_slugs.append(area_data.area_slug)
        entities.extend(
            [
                ComfortAreaTemperatureSensor(
                    coordinator, area_id, area_data.area_name, area_data.area_slug, entry_id=entry_id
                ),
                ComfortAreaHumiditySensor(
                    coordinator, area_id, area_data.area_name, area_data.area_slug, entry_id=entry_id
                ),
                ComfortAreaAbsoluteHumiditySensor(
                    coordinator, area_id, area_data.area_name, area_data.area_slug, entry_id=entry_id
                ),
                ComfortAreaDewPointSensor(
                    coordinator, area_id, area_data.area_name, area_data.area_slug, entry_id=entry_id
                ),
                ComfortAreaAlertsSensor(
                    coordinator, area_id, area_data.area_name, area_data.area_slug, entry_id=entry_id
                ),
                ComfortAreaActionsSensor(
                    coordinator, area_id, area_data.area_name, area_data.area_slug, entry_id=entry_id
                ),
            ]
        )

    thresholds_conf = domain_config.get(CONF_THRESHOLDS, {})
    entities.extend(_create_home_entities(hass, area_slugs, thresholds_conf, entry_id=entry_id, entry_title=entry_title))

    async_add_entities(entities, True)
