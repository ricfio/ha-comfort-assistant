from __future__ import annotations

import logging
from typing import Any

from homeassistant.components.number import (
    NumberDeviceClass,
    NumberEntity,
    NumberMode,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.typing import ConfigType

from .const import (
    CONF_HUMIDITY,
    CONF_MAX_COMFORTABLE,
    CONF_MIN_COMFORTABLE,
    CONF_MOLD_HIGH,
    CONF_MOLD_MEDIUM,
    CONF_OVERRIDES,
    CONF_TEMP,
    CONF_THRESHOLDS,
    DEFAULT_THRESHOLDS,
    DOMAIN,
    YAML_ENTRY_ID,
)
from .coordinator import ComfortDataUpdateCoordinator, async_get_shared_coordinator
from .entities.area.base import area_device_info

_LOGGER = logging.getLogger(__name__)

THRESHOLD_DEFINITIONS: list[dict[str, Any]] = [
    {
        "key": "min_comfortable",
        "category": "temperature",
        "translation_key": "min_comfortable",
        "native_min_value": 5.0,
        "native_max_value": 35.0,
        "native_step": 0.5,
        "native_unit_of_measurement": "°C",
        "device_class": NumberDeviceClass.TEMPERATURE,
    },
    {
        "key": "max_comfortable",
        "category": "temperature",
        "translation_key": "max_comfortable",
        "native_min_value": 10.0,
        "native_max_value": 40.0,
        "native_step": 0.5,
        "native_unit_of_measurement": "°C",
        "device_class": NumberDeviceClass.TEMPERATURE,
    },
    {
        "key": "min_critical",
        "category": "temperature",
        "translation_key": "min_critical",
        "native_min_value": 0.0,
        "native_max_value": 30.0,
        "native_step": 0.5,
        "native_unit_of_measurement": "°C",
        "device_class": NumberDeviceClass.TEMPERATURE,
    },
    {
        "key": "max_critical",
        "category": "temperature",
        "translation_key": "max_critical",
        "native_min_value": 15.0,
        "native_max_value": 50.0,
        "native_step": 0.5,
        "native_unit_of_measurement": "°C",
        "device_class": NumberDeviceClass.TEMPERATURE,
    },
    {
        "key": "min_comfortable",
        "category": "humidity",
        "translation_key": "min_humidity_comfortable",
        "native_min_value": 0.0,
        "native_max_value": 100.0,
        "native_step": 1.0,
        "native_unit_of_measurement": "%",
        "device_class": None,
    },
    {
        "key": "max_comfortable",
        "category": "humidity",
        "translation_key": "max_humidity_comfortable",
        "native_min_value": 0.0,
        "native_max_value": 100.0,
        "native_step": 1.0,
        "native_unit_of_measurement": "%",
        "device_class": None,
    },
    {
        "key": "mold_medium",
        "category": "humidity",
        "translation_key": "mold_medium",
        "native_min_value": 0.0,
        "native_max_value": 100.0,
        "native_step": 1.0,
        "native_unit_of_measurement": "%",
        "device_class": None,
    },
    {
        "key": "mold_high",
        "category": "humidity",
        "translation_key": "mold_high",
        "native_min_value": 0.0,
        "native_max_value": 100.0,
        "native_step": 1.0,
        "native_unit_of_measurement": "%",
        "device_class": None,
    },
    {
        "key": "tolerance",
        "category": "ventilation",
        "translation_key": "ventilation_tolerance",
        "native_min_value": 0.1,
        "native_max_value": 10.0,
        "native_step": 0.1,
        "native_unit_of_measurement": "g/m³",
        "device_class": None,
    },
    {
        "key": "min_humidity",
        "category": "ventilation",
        "translation_key": "ventilation_min_humidity",
        "native_min_value": 0.0,
        "native_max_value": 100.0,
        "native_step": 1.0,
        "native_unit_of_measurement": "%",
        "device_class": None,
    },
]

# Per-area thresholds: only the parameters that make sense per room, as
# (category, key) pairs with the bounds of THRESHOLD_DEFINITIONS. The
# same set as the options flow override fields, so an override set
# through a number entity is pre-filled (and preserved) there.
AREA_THRESHOLD_KEYS: tuple[tuple[str, str], ...] = (
    (CONF_TEMP, CONF_MIN_COMFORTABLE),
    (CONF_TEMP, CONF_MAX_COMFORTABLE),
    (CONF_HUMIDITY, CONF_MIN_COMFORTABLE),
    (CONF_HUMIDITY, CONF_MAX_COMFORTABLE),
    (CONF_HUMIDITY, CONF_MOLD_MEDIUM),
    (CONF_HUMIDITY, CONF_MOLD_HIGH),
)

AREA_THRESHOLD_DEFINITIONS: list[dict[str, Any]] = [
    definition
    for definition in THRESHOLD_DEFINITIONS
    if (definition["category"], definition["key"]) in AREA_THRESHOLD_KEYS
]


def _with_nested_value(
    mapping: dict[str, Any], keys: tuple[str, ...], value: float
) -> dict[str, Any]:
    """Return a fresh copy of ``mapping`` with ``value`` at the nested ``keys`` path.

    Fresh dicts at every level: the shared nested objects of the config
    entry are never mutated in place.
    """
    updated = dict(mapping)
    node = updated
    for key in keys[:-1]:
        child = node.get(key)
        node[key] = dict(child) if isinstance(child, dict) else {}
        node = node[key]
    node[keys[-1]] = value
    return updated


class ComfortThresholdNumberEntity(NumberEntity):
    """Interactive number entity for comfort thresholds."""

    _attr_has_entity_name = True
    _attr_should_poll = False
    _attr_mode = NumberMode.BOX
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(
        self,
        coordinator: ComfortDataUpdateCoordinator,
        category: str,
        key: str,
        definition: dict,
        entry_id: str = "comfort",
        entry_title: str = "Home",
    ) -> None:
        self.coordinator = coordinator
        self._category = category
        self._key = key
        self._definition = definition
        self._entry_id = entry_id
        self._entry_title = entry_title

        self._attr_unique_id = f"{entry_id}_threshold_{category}_{key}"
        self._attr_translation_key = definition["translation_key"]
        self._attr_native_min_value = definition["native_min_value"]
        self._attr_native_max_value = definition["native_max_value"]
        self._attr_native_step = definition["native_step"]
        self._attr_native_unit_of_measurement = definition["native_unit_of_measurement"]
        self._attr_device_class = definition["device_class"]
        self._attr_suggested_object_id = f"threshold_{category}_{key}"

    @property
    def device_info(self):
        """Return device information for the root (entry) device.

        The global thresholds configure the whole integration (comfort,
        mold and ventilation evaluation, and the fallback for every
        per-area override), so they live on the root device rather than
        on the Indoor Comfort one.
        """
        return {
            "identifiers": {(DOMAIN, self._entry_id)},
            "translation_key": "service_device",
            "manufacturer": "Comfort Assistant",
            "model": "Comfort Engine",
        }

    @property
    def native_value(self) -> float:
        """Return the current value of the threshold."""
        thresholds = self.coordinator.config.get(CONF_THRESHOLDS, {})
        cat_conf = thresholds.get(self._category, {})
        default = DEFAULT_THRESHOLDS[self._category][self._key]
        return float(cat_conf.get(self._key, default))

    def _set_config_value(
        self, section: str, path: tuple[str, ...], value: float
    ) -> None:
        """Set a nested value in a config section and persist the section.

        Updates the merged config used by this coordinator (fresh dicts:
        the shared nested objects of the entry are never mutated in
        place), then writes the section back to the entry options.
        Thresholds and overrides live in options; fall back to data for
        legacy entries created before options were used.
        """
        self.coordinator.config[section] = _with_nested_value(
            self.coordinator.config.get(section, {}), path, value
        )

        entry = self.hass.config_entries.async_get_entry(self._entry_id)
        if entry:
            current = entry.options.get(section) or entry.data.get(section) or {}
            self.hass.config_entries.async_update_entry(
                entry,
                options={
                    **entry.options,
                    section: _with_nested_value(current, path, value),
                },
            )

    async def async_set_native_value(self, value: float) -> None:
        """Set new value for the threshold and persist to config entry options."""
        self._set_config_value(CONF_THRESHOLDS, (self._category, self._key), value)

        await self.coordinator.async_request_refresh()
        self.async_write_ha_state()

    async def async_added_to_hass(self) -> None:
        """When entity is added to hass."""
        await super().async_added_to_hass()
        self.async_on_remove(
            self.coordinator.async_add_listener(self.async_write_ha_state)
        )


class ComfortAreaThresholdNumberEntity(ComfortThresholdNumberEntity):
    """Per-area threshold override entity on the area device.

    The value is an override of the global threshold: it is persisted
    in the entry options like the global thresholds and resolved by the
    coordinator with fallback on them (see ``get_effective_threshold``).
    """

    def __init__(
        self,
        coordinator: ComfortDataUpdateCoordinator,
        area_id: str,
        area_name: str,
        area_slug: str,
        category: str,
        key: str,
        definition: dict,
        entry_id: str = "comfort",
        entry_title: str = "Home",
    ) -> None:
        super().__init__(
            coordinator,
            category,
            key,
            definition,
            entry_id=entry_id,
            entry_title=entry_title,
        )
        self._area_id = area_id
        self._area_name = area_name
        self._area_slug = area_slug
        self._attr_unique_id = f"{entry_id}_{area_slug}_threshold_{category}_{key}"
        self._attr_suggested_object_id = f"{area_slug}_threshold_{category}_{key}"

    @property
    def device_info(self):
        """Return device information for the room/area device."""
        return area_device_info(
            self.hass, self._entry_id, self._area_name, self._area_slug
        )

    @property
    def native_value(self) -> float:
        """Return the effective threshold: the override, else the global value."""
        return self.coordinator.get_effective_threshold(
            self._area_id, self._category, self._key
        )

    async def async_set_native_value(self, value: float) -> None:
        """Set the per-area override and persist it to config entry options."""
        self._set_config_value(
            CONF_OVERRIDES, (self._area_id, self._category, self._key), value
        )

        await self.coordinator.async_request_refresh()
        self.async_write_ha_state()


async def async_setup_platform(
    hass: HomeAssistant,
    config: ConfigType,
    async_add_entities: AddEntitiesCallback,
    discovery_info=None,
) -> None:
    """Set up the Comfort numbers platform from YAML configuration."""
    domain_config = hass.data.get(DOMAIN, {}).get("yaml", config.get(DOMAIN, {}))
    await _async_setup_numbers(
        hass,
        domain_config,
        async_add_entities,
        entry_id=YAML_ENTRY_ID,
        entry_title="Home",
    )


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the Comfort numbers platform from a single config entry."""
    # Structural configuration from data, thresholds/overrides from options.
    domain_config = {**entry.data, **entry.options}
    await _async_setup_numbers(
        hass,
        domain_config,
        async_add_entities,
        entry_id=entry.entry_id,
        entry_title=entry.title,
    )


async def _async_setup_numbers(
    hass: HomeAssistant,
    domain_config: dict,
    async_add_entities: AddEntitiesCallback,
    entry_id: str = "comfort",
    entry_title: str = "Home",
) -> None:
    """Set up the Comfort number entities.

    The coordinator is shared with the sensor platform: one per entry,
    created by the integration setup and retrieved from hass.data.
    """
    coordinator = await async_get_shared_coordinator(hass, entry_id, domain_config)

    entities = [
        ComfortThresholdNumberEntity(
            coordinator,
            defn["category"],
            defn["key"],
            defn,
            entry_id=entry_id,
            entry_title=entry_title,
        )
        for defn in THRESHOLD_DEFINITIONS
    ]

    # Per-area threshold overrides, on the area devices.
    for area_id, area_data in coordinator.data.items():
        entities.extend(
            ComfortAreaThresholdNumberEntity(
                coordinator,
                area_id,
                area_data.area_name,
                area_data.area_slug,
                defn["category"],
                defn["key"],
                defn,
                entry_id=entry_id,
                entry_title=entry_title,
            )
            for defn in AREA_THRESHOLD_DEFINITIONS
        )

    async_add_entities(entities, True)
