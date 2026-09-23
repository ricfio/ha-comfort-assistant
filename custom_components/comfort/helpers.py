from __future__ import annotations

import logging
from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar

from .const import CONF_OUTDOOR_TEMPERATURE_SENSOR, CONF_OUTDOOR_HUMIDITY_SENSOR

_LOGGER = logging.getLogger(__name__)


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


def parse_area_config(
    area_item: str | dict,
) -> tuple[
    str | None,
    str | None,
    str | None,
    str | None,
    str | None,
    str | None,
    str | None,
    str | None,
]:
    """Parse an area config item (string or dict) into (area_id, area_name, window_sensor, heating_sensor, cooling_sensor, dehumidification_sensor, co2_sensor, presence_sensor)."""
    if isinstance(area_item, str):
        return (area_item, area_item, None, None, None, None, None, None)
    if isinstance(area_item, dict):
        area_id = area_item.get("area_id") or area_item.get("area")
        area_name = area_item.get("area_name")
        window_sensor = area_item.get("window_sensor") or area_item.get("window")
        heating_sensor = area_item.get("heating_sensor") or area_item.get("heating")
        cooling_sensor = area_item.get("cooling_sensor") or area_item.get("cooling")
        dehumidification_sensor = area_item.get(
            "dehumidification_sensor"
        ) or area_item.get("dehumidification")
        co2_sensor = area_item.get("co2_sensor") or area_item.get("co2")
        presence_sensor = area_item.get("presence_sensor") or area_item.get("presence")
        return (
            area_id,
            area_name,
            window_sensor,
            heating_sensor,
            cooling_sensor,
            dehumidification_sensor,
            co2_sensor,
            presence_sensor,
        )
    return (None, None, None, None, None, None, None, None)


def async_get_target_areas(
    hass: HomeAssistant, area_configs: list[str | dict] | None = None
) -> list[
    tuple[
        ar.AreaEntry,
        str | None,
        str | None,
        str | None,
        str | None,
        str | None,
        str | None,
    ]
]:
    """Get target areas and optional sensors from area registry based on configuration."""
    area_reg = ar.async_get(hass)
    areas = list(area_reg.async_list_areas())

    if not area_configs:
        return [(area, None, None, None, None, None, None) for area in areas]

    result = []
    for item in area_configs:
        (
            area_id,
            area_name,
            window_sensor,
            heating_sensor,
            cooling_sensor,
            dehumidification_sensor,
            co2_sensor,
            presence_sensor,
        ) = parse_area_config(item)
        for area in areas:
            if (
                (area_id and area.id == area_id)
                or (area_name and area.name.lower() == area_name.lower())
                or (
                    isinstance(item, str)
                    and (area.id == item or area.name.lower() == item.lower())
                )
            ):
                result.append(
                    (
                        area,
                        window_sensor,
                        heating_sensor,
                        cooling_sensor,
                        dehumidification_sensor,
                        co2_sensor,
                        presence_sensor,
                    )
                )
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
