"""Options flow for the Comfort Assistant integration.

Manages the editable settings: global thresholds and per-area overrides.
The structural configuration (outdoor sensors, areas and their sensors)
is handled by the config flow, including its reconfigure step.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.helpers import area_registry as ar, selector

from .const import (
    CONF_HUMIDITY,
    CONF_INTERNAL,
    CONF_INTERNAL_AREAS,
    CONF_MAX_COMFORTABLE,
    CONF_MAX_OPEN_DURATION,
    CONF_MIN_COMFORTABLE,
    CONF_OVERRIDES,
    CONF_OUTDOOR,
    CONF_TEMP,
    CONF_THRESHOLDS,
    CONF_WINDOW,
    DEFAULT_THRESHOLDS,
)
from .helpers import parse_area_config
from .number import THRESHOLD_DEFINITIONS

# Number selector bounds per (category, key), shared with the number entities.
# The window threshold has no number entity and is only editable here.
_THRESHOLD_BOUNDS: dict[tuple[str, str], tuple[float, float, float]] = {
    (definition["category"], definition["key"]): (
        definition["native_min_value"],
        definition["native_max_value"],
        definition["native_step"],
    )
    for definition in THRESHOLD_DEFINITIONS
}
_THRESHOLD_BOUNDS[(CONF_WINDOW, CONF_MAX_OPEN_DURATION)] = (60.0, 86400.0, 60.0)

# Per-area override fields. Missing keys fall back to the global thresholds.
_OVERRIDE_FIELDS: tuple[tuple[str, str], ...] = (
    (CONF_TEMP, CONF_MIN_COMFORTABLE),
    (CONF_TEMP, CONF_MAX_COMFORTABLE),
    (CONF_HUMIDITY, CONF_MIN_COMFORTABLE),
    (CONF_HUMIDITY, CONF_MAX_COMFORTABLE),
)


def _field_key(category: str, key: str) -> str:
    """Return a unique form field key for a (category, key) threshold pair."""
    return f"{category}_{key}"


def _number_selector(category: str, key: str) -> selector.NumberSelector:
    """Return a number selector for a threshold field."""
    minimum, maximum, step = _THRESHOLD_BOUNDS[(category, key)]
    return selector.NumberSelector(
        selector.NumberSelectorConfig(
            min=minimum, max=maximum, step=step, mode=selector.NumberSelectorMode.BOX
        )
    )


class ComfortOptionsFlow(config_entries.OptionsFlow):
    """Handle options flow for Comfort Assistant."""

    def __init__(self) -> None:
        """Initialize options flow state."""
        self._thresholds: dict[str, dict[str, Any]] = {}
        self._selected_areas: list[str] = []
        self._area_index: int = 0
        self._overrides: dict[str, dict[str, dict[str, Any]]] = {}

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Manage the global thresholds."""
        if user_input is not None:
            self._thresholds = {}
            for category, key in _THRESHOLD_BOUNDS:
                value = user_input.get(_field_key(category, key))
                if value is not None:
                    self._thresholds.setdefault(category, {})[key] = value
            if self._configured_areas():
                return await self.async_step_overrides()
            return self._async_finish()

        thresholds = self._current_thresholds()
        schema = vol.Schema(
            {
                vol.Optional(
                    _field_key(category, key),
                    default=thresholds.get(category, {}).get(
                        key, DEFAULT_THRESHOLDS[category][key]
                    ),
                ): _number_selector(category, key)
                for category, key in _THRESHOLD_BOUNDS
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)

    async def async_step_overrides(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Select the areas for which to define per-area overrides."""
        configured = self._configured_areas()
        existing = self._current_overrides()

        if user_input is not None:
            selected = set(user_input.get(CONF_INTERNAL_AREAS, []))
            self._selected_areas = [area for area in configured if area in selected]
            self._area_index = 0
            if self._selected_areas:
                return await self.async_step_area()
            return self._async_finish()

        schema = vol.Schema(
            {
                vol.Optional(
                    CONF_INTERNAL_AREAS,
                    default=[area_id for area_id in configured if area_id in existing],
                ): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=[
                            selector.SelectOptionDict(
                                value=area_id, label=self._area_name(area_id)
                            )
                            for area_id in configured
                        ],
                        multiple=True,
                        mode=selector.SelectSelectorMode.LIST,
                    )
                )
            }
        )
        return self.async_show_form(step_id="overrides", data_schema=schema)

    async def async_step_area(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Manage the override thresholds of each selected area, one step per area."""
        if user_input is not None and self._area_index < len(self._selected_areas):
            area_id = self._selected_areas[self._area_index]
            override: dict[str, dict[str, Any]] = {}
            for category, key in _OVERRIDE_FIELDS:
                value = user_input.get(_field_key(category, key))
                if value is not None:
                    override.setdefault(category, {})[key] = value
            if override:
                self._overrides[area_id] = override
            else:
                self._overrides.pop(area_id, None)
            self._area_index += 1

        if self._area_index < len(self._selected_areas):
            area_id = self._selected_areas[self._area_index]
            existing = self._current_overrides().get(area_id, {})
            schema = vol.Schema(
                {
                    vol.Optional(
                        _field_key(category, key),
                        default=existing.get(category, {}).get(key, vol.UNDEFINED),
                    ): _number_selector(category, key)
                    for category, key in _OVERRIDE_FIELDS
                }
            )
            return self.async_show_form(
                step_id="area",
                data_schema=schema,
                description_placeholders={"area_name": self._area_name(area_id)},
            )

        return self._async_finish()

    def _async_finish(self) -> config_entries.ConfigFlowResult:
        """Store thresholds and per-area overrides in the entry options."""
        overrides = {}
        for area_id in self._configured_areas():
            override = self._overrides.get(area_id)
            if override:
                overrides[area_id] = override
        return self.async_create_entry(
            data={CONF_THRESHOLDS: self._thresholds, CONF_OVERRIDES: overrides}
        )

    def _configured_areas(self) -> list[str]:
        """Return the configured area ids, in configuration order."""
        source = self._structural_source()
        items = source.get(CONF_INTERNAL, {}).get(CONF_INTERNAL_AREAS, [])
        area_ids: list[str] = []
        for item in items:
            area_id, _sensors = parse_area_config(item)
            if area_id and area_id not in area_ids:
                area_ids.append(area_id)
        return area_ids

    def _structural_source(self) -> Mapping[str, Any]:
        """Structural config comes from data; fall back to legacy full-config options."""
        entry = self.config_entry
        if CONF_INTERNAL in entry.options or CONF_OUTDOOR in entry.options:
            return entry.options
        return entry.data

    def _current_thresholds(self) -> dict[str, Any]:
        """Return the stored thresholds (options first, legacy data fallback)."""
        entry = self.config_entry
        return (
            entry.options.get(CONF_THRESHOLDS) or entry.data.get(CONF_THRESHOLDS) or {}
        )

    def _current_overrides(self) -> dict[str, Any]:
        """Return the stored per-area overrides (options first, legacy data fallback)."""
        entry = self.config_entry
        return entry.options.get(CONF_OVERRIDES) or entry.data.get(CONF_OVERRIDES) or {}

    def _area_name(self, area_id: str) -> str:
        """Return the display name of an area."""
        area = ar.async_get(self.hass).async_get_area(area_id)
        return area.name if area else area_id
