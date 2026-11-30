from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.typing import ConfigType

from .const import DOMAIN, YAML_ENTRY_ID
from .coordinator import ComfortDataUpdateCoordinator, async_get_shared_coordinator


async def async_setup_platform(
    hass: HomeAssistant,
    config: ConfigType,
    async_add_entities: AddEntitiesCallback,
    discovery_info=None,
) -> None:
    """Set up the history reset button for YAML configuration."""
    domain_config = hass.data.get(DOMAIN, {}).get("yaml", config.get(DOMAIN, {}))
    coordinator = await async_get_shared_coordinator(hass, YAML_ENTRY_ID, domain_config)
    async_add_entities([ComfortResetHistoryButton(coordinator, YAML_ENTRY_ID)])


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the history reset button for a config entry."""
    domain_config = {**entry.data, **entry.options}
    coordinator = await async_get_shared_coordinator(
        hass, entry.entry_id, domain_config
    )
    async_add_entities([ComfortResetHistoryButton(coordinator, entry.entry_id)])


class ComfortResetHistoryButton(ButtonEntity):
    """Clear all persisted Comfort history and accumulated engine state."""

    _attr_has_entity_name = True
    _attr_translation_key = "reset_history"
    _attr_icon = "mdi:database-remove"

    def __init__(
        self, coordinator: ComfortDataUpdateCoordinator, entry_id: str
    ) -> None:
        self.coordinator = coordinator
        self._attr_unique_id = f"{entry_id}_reset_history"
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry_id)},
            "translation_key": "service_device",
            "manufacturer": "Comfort Assistant",
        }

    async def async_press(self) -> None:
        """Reset persisted history and recalculate current values."""
        await self.coordinator.async_reset_history()
