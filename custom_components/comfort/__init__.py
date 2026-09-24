from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import discovery, device_registry as dr
from homeassistant.helpers.typing import ConfigType

from .const import DOMAIN, YAML_ENTRY_ID
from .coordinator import ComfortDataUpdateCoordinator

PLATFORMS = ["sensor", "number"]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Set up Comfort from YAML configuration."""
    hass.data.setdefault(DOMAIN, {})
    if DOMAIN in config:
        domain_config = config[DOMAIN]
        hass.data[DOMAIN]["yaml"] = domain_config
        # One shared coordinator for both YAML platforms, stored under
        # the same key the platforms use, so they never create one each.
        # Without a config entry nothing else stops it: register the
        # shutdown hook that retires it (and its debounce timer) when
        # Home Assistant stops.
        coordinator = ComfortDataUpdateCoordinator(hass, domain_config)
        await coordinator.async_register_shutdown()
        hass.data[DOMAIN][YAML_ENTRY_ID] = {"coordinator": coordinator}
        await coordinator.async_setup()
        hass.async_create_task(
            discovery.async_load_platform(hass, "sensor", DOMAIN, {}, config)
        )
        hass.async_create_task(
            discovery.async_load_platform(hass, "number", DOMAIN, {}, config)
        )
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Comfort from a config entry.

    Structural configuration is read from ``entry.data``, thresholds
    and overrides from ``entry.options``; the two are merged here for
    the shared coordinator and, in the platforms, for entity setup.
    """
    hass.data.setdefault(DOMAIN, {})

    device_registry = dr.async_get(hass)
    device_registry.async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, entry.entry_id)},
        name=entry.title,
        manufacturer="Comfort Assistant",
        model="Comfort Engine",
    )
    # The Indoor Comfort device hosts the group sensors and the global
    # thresholds: create it up front (child of the root) so the area and
    # outdoor devices can link to their parent the moment they register
    # (via_device is resolved once, at entity registration time).
    device_registry.async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, f"{entry.entry_id}_indoor")},
        name="Indoor Comfort",
        manufacturer="Comfort Assistant",
        model="Group Comfort Engine",
        via_device=(DOMAIN, entry.entry_id),
    )

    # One shared coordinator per entry: the platforms retrieve it
    # instead of creating one each (duplicate listeners, double
    # recalculation on every state change).
    coordinator = ComfortDataUpdateCoordinator(hass, {**entry.data, **entry.options})
    hass.data[DOMAIN][entry.entry_id] = {"coordinator": coordinator}
    await coordinator.async_setup()

    # Reload the entry when the options change (OptionsFlowWithReload is
    # not available in the supported Home Assistant release).
    entry.async_on_unload(entry.add_update_listener(async_reload_entry))

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_reload_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload config entry when options change."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        # Retire the shared coordinator: stop its state listeners so a
        # reloaded entry does not leave a stale one recalculating.
        if entry_data := hass.data[DOMAIN].pop(entry.entry_id, None):
            await entry_data["coordinator"].async_shutdown()
    return unload_ok
