from __future__ import annotations

from homeassistant.core import HomeAssistant
from homeassistant.helpers import discovery
from homeassistant.helpers.typing import ConfigType

from .const import DOMAIN


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Set up Comfort from YAML configuration."""
    hass.data[DOMAIN] = config.get(DOMAIN, {})
    await discovery.async_load_platform(hass, "sensor", DOMAIN, {}, config)
    return True
