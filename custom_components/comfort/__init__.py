from __future__ import annotations

import voluptuous as vol

from homeassistant.helpers import (
    config_validation as cv,
    discovery,
    device_registry as dr,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.helpers.device_registry import DeviceEntryType
from homeassistant.helpers.typing import ConfigType

from .const import (
    CONF_INTERNAL,
    CONF_INTERNAL_AREAS,
    DOMAIN,
    SERVICE_FORCE_REFRESH,
    YAML_ENTRY_ID,
)
from .coordinator import ComfortDataUpdateCoordinator
from .helpers import normalize_area_configs

PLATFORMS = ["sensor", "number", "button"]

# YAML support is optional; the integration can also be loaded solely from
# its config flow.
CONFIG_SCHEMA = vol.Schema(
    vol.Any(
        {DOMAIN: vol.Schema({}, extra=vol.ALLOW_EXTRA)},
        cv.config_entry_only_config_schema(DOMAIN),
    ),
    extra=vol.ALLOW_EXTRA,
)


async def async_handle_force_refresh(call: ServiceCall) -> None:
    """Force an immediate recalculation on every active coordinator.

    The coordinator refreshes on its own from state changes, but a burst
    coalesces into the debounce cooldown: the service bypasses it, so an
    automation that needs fresh data right now (e.g. on arrival home)
    does not read the values of the last periodic update.
    """
    comfort_data = call.hass.data.get(DOMAIN, {})
    coordinators = [
        data["coordinator"]
        for data in comfort_data.values()
        if isinstance(data, dict) and "coordinator" in data
    ]
    for coordinator in coordinators:
        await coordinator.async_refresh()


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Set up Comfort from YAML configuration."""
    hass.data.setdefault(DOMAIN, {})
    # The service is registered for the whole run: it is safe when no
    # coordinator is active (the handler finds none and does nothing).
    hass.services.async_register(
        DOMAIN, SERVICE_FORCE_REFRESH, async_handle_force_refresh
    )
    if DOMAIN in config:
        domain_config = config[DOMAIN]
        # YAML area configs are normalized to the uniform dict schema,
        # like migrated config entries (legacy YAML used plain strings).
        internal = domain_config.get(CONF_INTERNAL)
        if internal and internal.get(CONF_INTERNAL_AREAS):
            domain_config = {
                **domain_config,
                CONF_INTERNAL: {
                    **internal,
                    CONF_INTERNAL_AREAS: normalize_area_configs(
                        hass, internal[CONF_INTERNAL_AREAS]
                    ),
                },
            }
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
        hass.async_create_task(
            discovery.async_load_platform(hass, "button", DOMAIN, {}, config)
        )
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Comfort from a config entry.

    Structural configuration is read from ``entry.data``, thresholds,
    overrides, and trend windows from ``entry.options``; the two are
    merged here for the shared coordinator and entity setup.
    """
    hass.data.setdefault(DOMAIN, {})

    device_registry = dr.async_get(hass)
    device_registry.async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, entry.entry_id)},
        translation_key="service_device",
        manufacturer="Comfort Assistant",
        model="Comfort Engine",
        entry_type=DeviceEntryType.SERVICE,
    )
    # Indoor hosts the group sensors. The registry's via_device
    # field describes a connection route (for example, through a hub),
    # so these logical groupings are deliberately kept independent.
    device_registry.async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, f"{entry.entry_id}_indoor")},
        translation_key="indoor_device",
        manufacturer="Comfort Assistant",
        model="Group Comfort Engine",
    )

    # One shared coordinator per entry: the platforms retrieve it
    # instead of creating one each (duplicate listeners, double
    # recalculation on every state change).
    coordinator = ComfortDataUpdateCoordinator(
        hass, {**entry.data, **entry.options}, storage_key=entry.entry_id
    )
    hass.data[DOMAIN][entry.entry_id] = {"coordinator": coordinator}
    await coordinator.async_setup()

    # Options hold thresholds, per-area overrides, and trend windows.
    # Apply them in place instead of reloading the whole entry on every save
    # (OptionsFlowWithReload is not available in the supported HA release).
    entry.async_on_unload(entry.add_update_listener(async_update_coordinator_config))

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    # Clear links created by older versions, where via_device was used
    # to express logical grouping rather than connectivity.
    for device in dr.async_entries_for_config_entry(device_registry, entry.entry_id):
        if getattr(device, "via_device_id", None) is not None:
            device_registry.async_update_device(device.id, via_device_id=None)

    return True


async def async_update_coordinator_config(
    hass: HomeAssistant, entry: ConfigEntry
) -> None:
    """Apply updated options to the shared coordinator, without a reload.

    Structural changes come from the reconfigure flow, which updates the
    entry data and reloads on its own (async_update_reload_and_abort).
    """
    coordinator = hass.data[DOMAIN].get(entry.entry_id, {}).get("coordinator")
    if coordinator is None:
        return
    coordinator.config = {**entry.data, **entry.options}
    coordinator.set_trend_windows(coordinator.config)
    await coordinator.async_refresh()


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        # Retire the shared coordinator: stop its state listeners so a
        # reloaded entry does not leave a stale one recalculating.
        if entry_data := hass.data[DOMAIN].pop(entry.entry_id, None):
            await entry_data["coordinator"].async_shutdown()
    return unload_ok


async def async_remove_config_entry_device(
    hass: HomeAssistant, config_entry: ConfigEntry, device_entry: dr.DeviceEntry
) -> bool:
    """Allow removal of area devices that are no longer configured."""
    area_identifier = f"{config_entry.entry_id}_"

    area_slugs = {
        identifier[len(area_identifier) :]
        for domain, identifier in device_entry.identifiers
        if domain == DOMAIN and identifier.startswith(area_identifier)
    }
    if len(area_slugs) != 1 or not next(iter(area_slugs)):
        return False

    # Current area devices are children of Indoor Comfort. Keep allowing
    # removal of legacy standalone area devices while rejecting unrelated
    # children that happen to use a similarly prefixed identifier.
    parent_device_id = getattr(device_entry, "parent_device_id", None)
    if parent_device_id is not None:
        parent = dr.async_get(hass).async_get(parent_device_id)
        if (
            parent is None
            or (DOMAIN, f"{config_entry.entry_id}_indoor") not in parent.identifiers
        ):
            return False
    elif device_entry.model != "Area Comfort Engine":
        return False

    coordinator = (
        hass.data.get(DOMAIN, {}).get(config_entry.entry_id, {}).get("coordinator")
    )
    active_area_slugs = {
        area.area_slug for area in getattr(coordinator, "data", {}).values()
    }
    # Deleting an active area's device would only cause its entities to be
    # recreated on the next platform setup. Keep removal for stale devices.
    return not area_slugs.intersection(active_area_slugs)


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Migrate config entries to the current version (see ComfortConfigFlow.VERSION)."""
    if entry.version > 2:
        # Downgrading from a future version is unsupported.
        return False

    if entry.version == 1:
        # v1 → v2: uniform area schema — v1 stored areas without sensors
        # as plain id strings; they become dicts (a string matching no
        # area id is resolved as an area name). Entries without the new
        # temperature/humidity keys are left without them: resolution is
        # the area registry assignment, then unknown — never a guess.
        # The oldest entries kept the whole structure in options:
        # normalize it there too.
        data = dict(entry.data)
        internal = data.get(CONF_INTERNAL)
        if internal and CONF_INTERNAL_AREAS in internal:
            data[CONF_INTERNAL] = {
                **internal,
                CONF_INTERNAL_AREAS: normalize_area_configs(
                    hass, internal[CONF_INTERNAL_AREAS]
                ),
            }
        options = dict(entry.options)
        options_internal = options.get(CONF_INTERNAL)
        if options_internal and CONF_INTERNAL_AREAS in options_internal:
            options[CONF_INTERNAL] = {
                **options_internal,
                CONF_INTERNAL_AREAS: normalize_area_configs(
                    hass, options_internal[CONF_INTERNAL_AREAS]
                ),
            }
        hass.config_entries.async_update_entry(
            entry, data=data, options=options, version=2
        )

    return True
