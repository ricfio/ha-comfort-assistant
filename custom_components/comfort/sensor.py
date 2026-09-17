from __future__ import annotations

import logging

from homeassistant.components.sensor import SensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.typing import ConfigType

from .const import (
    CONF_EXTERNAL,
    CONF_THRESHOLDS,
    DOMAIN,
)
from .coordinator import ComfortDataUpdateCoordinator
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
from .helpers import validate_external_sensors

_LOGGER = logging.getLogger(__name__)


def _create_external_entities(
    hass: HomeAssistant, ext_temp_sensor: str | None, ext_hum_sensor: str | None
) -> list[SensorEntity]:
    """Create external comfort sensors."""
    return [
        ComfortExternalSensor(hass, "temperature", ext_temp_sensor),
        ComfortExternalSensor(hass, "relative_humidity", ext_hum_sensor),
        ComfortExternalSensor(
            hass, "absolute_humidity", ext_temp_sensor, ext_hum_sensor
        ),
    ]


def _create_home_entities(
    hass: HomeAssistant, area_slugs: list[str], thresholds_conf: dict
) -> list[SensorEntity]:
    """Create home-level aggregated sensors."""
    if not area_slugs:
        return []
    return [
        ComfortHomeSensor(hass, area_slugs, "temperature"),
        ComfortHomeSensor(hass, area_slugs, "relative_humidity"),
        ComfortHomeSensor(hass, area_slugs, "absolute_humidity"),
        ComfortHomeSensor(hass, area_slugs, "dew_point"),
        ComfortHomeStatusSensor(hass, area_slugs, thresholds_conf),
    ]


async def async_setup_platform(
    hass: HomeAssistant,
    config: ConfigType,
    async_add_entities: AddEntitiesCallback,
    discovery_info=None,
) -> None:
    """Set up the Comfort sensors platform using centralized coordinator and 6-entity per area schema."""
    domain_config = hass.data.get(DOMAIN, {})

    coordinator = ComfortDataUpdateCoordinator(hass, domain_config)
    await coordinator.async_setup()

    entities: list[SensorEntity] = []

    ext_conf = domain_config.get(CONF_EXTERNAL, {})
    ext_temp, ext_hum = validate_external_sensors(ext_conf)
    entities.extend(_create_external_entities(hass, ext_temp, ext_hum))

    area_slugs: list[str] = []

    for area_id, area_data in coordinator.data.items():
        area_slugs.append(area_data.area_slug)
        entities.extend(
            [
                ComfortAreaTemperatureSensor(
                    coordinator, area_id, area_data.area_name, area_data.area_slug
                ),
                ComfortAreaHumiditySensor(
                    coordinator, area_id, area_data.area_name, area_data.area_slug
                ),
                ComfortAreaAbsoluteHumiditySensor(
                    coordinator, area_id, area_data.area_name, area_data.area_slug
                ),
                ComfortAreaDewPointSensor(
                    coordinator, area_id, area_data.area_name, area_data.area_slug
                ),
                ComfortAreaAlertsSensor(
                    coordinator, area_id, area_data.area_name, area_data.area_slug
                ),
                ComfortAreaActionsSensor(
                    coordinator, area_id, area_data.area_name, area_data.area_slug
                ),
            ]
        )

    thresholds_conf = domain_config.get(CONF_THRESHOLDS, {})
    entities.extend(_create_home_entities(hass, area_slugs, thresholds_conf))

    async_add_entities(entities, True)
