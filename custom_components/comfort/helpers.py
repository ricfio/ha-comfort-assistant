from __future__ import annotations

import logging
from homeassistant.core import HomeAssistant
from homeassistant.helpers import (
    area_registry as ar,
    device_registry as dr,
    entity_registry as er,
)

from .const import (
    AREA_SENSOR_KEYS,
    AREA_SENSOR_LEGACY_ALIASES,
    CONF_AREA_ID,
    CONF_AREA_NAME,
    CONF_OUTDOOR_HUMIDITY_SENSOR,
    CONF_OUTDOOR_TEMPERATURE_SENSOR,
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


def parse_area_config(area_item: str | dict) -> tuple[str | None, dict[str, str]]:
    """Parse an area config item into (area_id, per-area sensor mapping).

    The mapping only contains the configured sensors, keyed by the
    per-area sensor constants (see AREA_SENSOR_KEYS).
    """
    if isinstance(area_item, str):
        return area_item, {}
    if isinstance(area_item, dict):
        area_id = area_item.get(CONF_AREA_ID) or area_item.get("area")
        sensors: dict[str, str] = {}
        for key in AREA_SENSOR_KEYS:
            value = area_item.get(key) or area_item.get(
                AREA_SENSOR_LEGACY_ALIASES.get(key, "")
            )
            if value:
                sensors[key] = value
        return area_id, sensors
    return None, {}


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
    for device in device_reg.devices.values():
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
        area_name = item.get(CONF_AREA_NAME) if isinstance(item, dict) else item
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
