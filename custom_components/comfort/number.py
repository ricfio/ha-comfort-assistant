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
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.typing import ConfigType

from .const import DEFAULT_THRESHOLDS, DOMAIN, CONF_THRESHOLDS, YAML_ENTRY_ID
from .coordinator import ComfortDataUpdateCoordinator, async_get_shared_coordinator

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


class ComfortThresholdNumberEntity(NumberEntity):
    """Interactive number entity for comfort thresholds."""

    _attr_has_entity_name = True
    _attr_should_poll = False
    _attr_mode = NumberMode.BOX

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
        """Return device information for the Indoor Comfort device."""
        return {
            "identifiers": {(DOMAIN, f"{self._entry_id}_indoor")},
            "name": "Indoor Comfort",
            "manufacturer": "Comfort Assistant",
            "model": "Group Comfort Engine",
            "via_device": (DOMAIN, self._entry_id),
        }

    @property
    def native_value(self) -> float:
        """Return the current value of the threshold."""
        thresholds = self.coordinator.config.get(CONF_THRESHOLDS, {})
        cat_conf = thresholds.get(self._category, {})
        default = DEFAULT_THRESHOLDS[self._category][self._key]
        return float(cat_conf.get(self._key, default))

    async def async_set_native_value(self, value: float) -> None:
        """Set new value for the threshold and persist to config entry options."""
        # Update the merged config used by this coordinator (fresh dicts:
        # the shared nested objects of the entry are never mutated in place).
        thresholds = dict(self.coordinator.config.get(CONF_THRESHOLDS, {}))
        thresholds[self._category] = {
            **thresholds.get(self._category, {}),
            self._key: value,
        }
        self.coordinator.config[CONF_THRESHOLDS] = thresholds

        entry = self.hass.config_entries.async_get_entry(self._entry_id)
        if entry:
            # Thresholds live in options; fall back to data for legacy
            # entries created before options were used.
            current = (
                entry.options.get(CONF_THRESHOLDS)
                or entry.data.get(CONF_THRESHOLDS)
                or {}
            )
            new_thresholds = dict(current)
            new_thresholds[self._category] = {
                **current.get(self._category, {}),
                self._key: value,
            }
            self.hass.config_entries.async_update_entry(
                entry,
                options={**entry.options, CONF_THRESHOLDS: new_thresholds},
            )

        await self.coordinator.async_request_refresh()
        self.async_write_ha_state()

    async def async_added_to_hass(self) -> None:
        """When entity is added to hass."""
        await super().async_added_to_hass()
        self.async_on_remove(
            self.coordinator.async_add_listener(self.async_write_ha_state)
        )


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

    async_add_entities(entities, True)
