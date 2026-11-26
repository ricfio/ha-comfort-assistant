from __future__ import annotations

import logging
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers import (
    area_registry as ar,
    device_registry as dr,
    entity_registry as er,
)

from .const import (
    AREA_SENSOR_KEYS,
    CONF_AREA_ID,
    CONF_AREA_NAME,
    CONF_OUTDOOR_HUMIDITY_SENSOR,
    CONF_OUTDOOR_TEMPERATURE_SENSOR,
    DOMAIN,
)

_LOGGER = logging.getLogger(__name__)

# Entities detected in an area scan: detected key, entity domain and the
# device classes that identify them (in priority order). A sensor is
# proposed only when its typology is certain: door, garage door, motion
# and occupancy sensors are never proposed as windows.
_AREA_SCAN_MATCHES: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    ("temperature", "sensor", ("temperature",)),
    ("humidity", "sensor", ("humidity",)),
    ("window", "binary_sensor", ("window", "opening")),
)


def format_value(
    value: float | None,
    sign: bool = False,
    prefix: str = "",
    suffix: str = "",
) -> str | None:
    """Format a numeric value with optional sign, prefix, and suffix."""
    if value is None:
        return None
    try:
        val = float(value)
    except (ValueError, TypeError):
        return None

    if sign:
        if val > 0:
            sign_prefix = "+"
        elif val < 0:
            sign_prefix = "-"
        else:
            sign_prefix = ""
    else:
        sign_prefix = ""

    formatted_val = f"{val:g}" if val == int(val) else f"{val}"
    return f"{prefix}{sign_prefix}{formatted_val}{suffix}"


def normalize_area_configs(
    hass: HomeAssistant, area_configs: list[str | dict] | None
) -> list[dict[str, Any]]:
    """Normalize area configs to the uniform dict schema.

    v1 config entries and legacy YAML stored areas without sensors as
    plain strings; the uniform schema is a dict with the area id. A
    string that matches no area id is resolved as an area name, so
    legacy YAML configured by name keeps working.
    """
    if not area_configs:
        return []
    area_reg = ar.async_get(hass)
    normalized: list[dict[str, Any]] = []
    for item in area_configs:
        if isinstance(item, dict):
            normalized.append(dict(item))
            continue
        area = area_reg.async_get_area(item)
        if area is None:
            area = next(
                (
                    entry
                    for entry in area_reg.async_list_areas()
                    if entry.name.lower() == item.lower()
                ),
                None,
            )
        normalized.append({CONF_AREA_ID: area.id if area is not None else item})
    return normalized


def parse_area_config(area_item: str | dict) -> tuple[str | None, dict[str, str]]:
    """Parse an area config item into (area_id, per-area sensor mapping).

    Area configs are uniform dicts: legacy strings are normalized at
    entry migration and YAML load (see normalize_area_configs). The
    mapping only contains the configured sensors, keyed by the
    per-area sensor constants (see AREA_SENSOR_KEYS).
    """
    if not isinstance(area_item, dict):
        return None, {}
    area_id = area_item.get(CONF_AREA_ID) or area_item.get("area")
    sensors: dict[str, str] = {}
    for key in AREA_SENSOR_KEYS:
        value = area_item.get(key)
        if value:
            sensors[key] = value
    return area_id, sensors


async def async_detect_area_entities(
    hass: HomeAssistant, area_id: str
) -> dict[str, str | None]:
    """Detect the temperature, humidity and window sensors of an area.

    Only entities that certainly exist in the entity registry are
    returned, so a proposal always satisfies the entity selector of the
    configuration form. A sensor is proposed only when its typology is
    certain (device class), never by name. Priority order:
    1. the sensor assigned to the area in the area registry
       (``temperature_entity_id``/``humidity_entity_id``);
    2. the first matching sensor assigned directly to the area;
    3. the first matching sensor assigned to the area through its device.
    """
    detected: dict[str, str | None] = {
        "temperature": None,
        "humidity": None,
        "window": None,
    }

    area = ar.async_get(hass).async_get_area(area_id)
    if area is None:
        return detected

    entity_reg = er.async_get(hass)

    # 1. Sensor explicitly assigned to the area in the area registry.
    for key, entity_id in (
        ("temperature", getattr(area, "temperature_entity_id", None)),
        ("humidity", getattr(area, "humidity_entity_id", None)),
    ):
        if entity_id and entity_reg.async_get(entity_id) is not None:
            detected[key] = entity_id

    # 2. Sensors assigned directly to the area,
    #    followed by those assigned through their device.
    entries = list(er.async_entries_for_area(entity_reg, area_id))
    device_reg = dr.async_get(hass)
    for device in device_reg.devices:
        if device.area_id == area_id:
            entries.extend(er.async_entries_for_device(entity_reg, device.id))

    for key, domain, device_classes in _AREA_SCAN_MATCHES:
        if detected[key] is not None:
            continue
        for device_class in device_classes:
            for entry in entries:
                if (
                    entry.domain == domain
                    and entry.original_device_class == device_class
                ):
                    detected[key] = entry.entity_id
                    break
            if detected[key] is not None:
                break

    return detected


def async_get_target_areas(
    hass: HomeAssistant, area_configs: list[str | dict] | None = None
) -> list[tuple[ar.AreaEntry, dict[str, str]]]:
    """Get target areas and their sensors from the area registry."""
    area_reg = ar.async_get(hass)
    areas = list(area_reg.async_list_areas())

    if not area_configs:
        return [(area, {}) for area in areas]

    result = []
    for item in area_configs:
        area_id, sensors = parse_area_config(item)
        area_name = item.get(CONF_AREA_NAME) if isinstance(item, dict) else None
        for area in areas:
            if (area_id and area.id == area_id) or (
                area_name and area.name.lower() == area_name.lower()
            ):
                result.append((area, sensors))
                break
    return result


def validate_outdoor_sensors(outdoor_conf: dict) -> tuple[str | None, str | None]:
    """Validate and return outdoor temperature and humidity sensors."""
    temperature = outdoor_conf.get(CONF_OUTDOOR_TEMPERATURE_SENSOR)
    humidity = outdoor_conf.get(CONF_OUTDOOR_HUMIDITY_SENSOR)
    return (
        temperature if temperature else None,
        humidity if humidity else None,
    )


def async_get_comfort_entity_ids(hass: HomeAssistant) -> list[str]:
    """Return the entity ids of the sensors of this integration.

    These are excluded from the entity selectors of the area step: a
    sensor produced by Comfort Assistant can never be a source of data
    for the integration itself.
    """
    entity_reg = er.async_get(hass)
    return [
        entry.entity_id
        for entry in entity_reg.entities.values()
        if entry.platform == DOMAIN
    ]


def async_get_excluded_entity_ids(
    hass: HomeAssistant,
    area_id: str | None = None,
    *,
    allow_external_domains: set[str] | None = None,
) -> list[str]:
    """Return excluded entities for an area-scoped source selector.

    Entities from other areas remain excluded unless their domain is explicitly
    allowed for shared use. Comfort Assistant entities are always excluded.
    """
    entity_reg = er.async_get(hass)
    device_reg = dr.async_get(hass)

    excluded = set(async_get_comfort_entity_ids(hass))

    if area_id:
        for entry in entity_reg.entities.values():
            effective_area_id = entry.area_id
            if not effective_area_id and entry.device_id:
                device = device_reg.async_get(entry.device_id)
                if device:
                    effective_area_id = device.area_id
            if (
                effective_area_id
                and effective_area_id != area_id
                and entry.domain not in (allow_external_domains or set())
            ):
                excluded.add(entry.entity_id)

    return list(excluded)


async def async_detect_area_climate_entity(
    hass: HomeAssistant, area_id: str
) -> str | None:
    """Return the sole climate entity assigned to an area, if unambiguous."""
    area = ar.async_get(hass).async_get_area(area_id)
    if area is None:
        return None

    entity_reg = er.async_get(hass)
    device_reg = dr.async_get(hass)
    entries = list(er.async_entries_for_area(entity_reg, area_id))
    for device in device_reg.devices:
        if device.area_id == area_id:
            entries.extend(er.async_entries_for_device(entity_reg, device.id))

    climate_entities = {
        entry.entity_id
        for entry in entries
        if entry.domain == "climate"
        and entry.platform != DOMAIN
        and (
            entry.area_id in (None, area_id)
            or (
                entry.device_id
                and (associated_device := device_reg.async_get(entry.device_id))
                is not None
                and associated_device.area_id == area_id
            )
        )
    }
    if len(climate_entities) == 1:
        return next(iter(climate_entities))
    return None
