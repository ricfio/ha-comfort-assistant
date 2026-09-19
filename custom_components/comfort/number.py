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

from .const import DOMAIN, CONF_THRESHOLDS
from .coordinator import ComfortDataUpdateCoordinator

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
        "default": 18.0,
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
        "default": 26.0,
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
        "default": 16.0,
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
        "default": 28.0,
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
        "default": 40.0,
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
        "default": 60.0,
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
        "default": 70.0,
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
        "default": 75.0,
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
        "default": 1.5,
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
        "default": 60.0,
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
        """Return device information for the Comfort Assistant."""
        return {
            "identifiers": {(DOMAIN, self._entry_id)},
            "name": "Indoor Comfort",
            "manufacturer": "Comfort Assistant",
            "model": "Group Comfort Engine",
        }

    @property
    def native_value(self) -> float:
        """Return the current value of the threshold."""
        thresholds = self.coordinator.config.get(CONF_THRESHOLDS, {})
        cat_conf = thresholds.get(self._category, {})
        return float(cat_conf.get(self._key, self._definition["default"]))

    async def async_set_native_value(self, value: float) -> None:
        """Set new value for the threshold and persist to config entry."""
        thresholds = self.coordinator.config.setdefault(CONF_THRESHOLDS, {})
        cat_conf = thresholds.setdefault(self._category, {})
        cat_conf[self._key] = value

        entry = self.hass.config_entries.async_get_entry(self._entry_id)
        if entry:
            new_options = dict(entry.options if entry.options else entry.data)
            new_options.setdefault(CONF_THRESHOLDS, {}).setdefault(self._category, {})[
                self._key
            ] = value
            self.hass.config_entries.async_update_entry(entry, options=new_options)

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
        entry_id="comfort_yaml",
        entry_title="Home",
    )


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the Comfort numbers platform from a single config entry."""
    domain_config = dict(entry.options) if entry.options else dict(entry.data)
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
    """Set up the Comfort number entities."""
    coordinator = ComfortDataUpdateCoordinator(hass, domain_config)
    await coordinator.async_setup()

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
