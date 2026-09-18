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


def async_get_target_areas(
    hass: HomeAssistant, area_names: list[str] | None = None
) -> list[ar.AreaEntry]:
    """Get target areas from area registry based on configuration."""
    area_reg = ar.async_get(hass)
    areas = list(area_reg.async_list_areas())

    if not area_names:
        return areas

    area_names_lower = [name.lower() for name in area_names]
    return [
        area
        for area in areas
        if area.id in area_names or area.name.lower() in area_names_lower
    ]


def validate_outdoor_sensors(outdoor_conf: dict) -> tuple[str | None, str | None]:
    """Validate and return outdoor temperature and humidity sensors."""
    temperature = outdoor_conf.get(CONF_OUTDOOR_TEMPERATURE_SENSOR)
    humidity = outdoor_conf.get(CONF_OUTDOOR_HUMIDITY_SENSOR)
    return (
        temperature if temperature else None,
        humidity if humidity else None,
    )
