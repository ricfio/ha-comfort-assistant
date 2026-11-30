"""Options flow for the Comfort Assistant integration.

Manages the editable settings: global thresholds, trend windows, and
per-area overrides.
The structural configuration (outdoor sensors, areas and their sensors)
is handled by the config flow, including its reconfigure step.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.helpers import area_registry as ar, selector

from .flow_mixin import AreaStepMixin
from .const import (
    CONF_INTERNAL,
    CONF_INTERNAL_AREAS,
    CONF_MAX_OPEN_DURATION,
    CONF_OVERRIDES,
    CONF_OUTDOOR,
    CONF_THRESHOLDS,
    CONF_TREND_WINDOWS,
    CONF_WINDOW,
    DEFAULT_THRESHOLDS,
    DEFAULT_TREND_WINDOWS,
)
from .helpers import parse_area_config
from .number import AREA_THRESHOLD_KEYS, THRESHOLD_DEFINITIONS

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
# The same set as the per-area number entities: an override set through a
# number entity is pre-filled (and preserved) here, never silently dropped.
_OVERRIDE_FIELDS: tuple[tuple[str, str], ...] = AREA_THRESHOLD_KEYS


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


# Override field definitions for the AreaStepMixin.
# Each tuple is (field_key, selector_instance).
_OVERRIDE_FIELD_SELECTORS: tuple[tuple[str, selector.NumberSelector], ...] = tuple(
    (_field_key(category, key), _number_selector(category, key))
    for category, key in _OVERRIDE_FIELDS
)


class ComfortOptionsFlow(AreaStepMixin, config_entries.OptionsFlow):
    """Handle options flow for Comfort Assistant."""

    def __init__(self) -> None:
        """Initialize options flow state."""
        self._thresholds: dict[str, dict[str, Any]] = {}
        self._selected_areas: list[str] = []
        self._area_index: int = 0
        self._overrides: dict[str, dict[str, dict[str, Any]]] = {}

    # --- AreaStepMixin implementation ---

    @property
    def _area_fields(self) -> tuple[tuple[str, selector.Selector], ...]:
        return _OVERRIDE_FIELD_SELECTORS

    def _set_area_data(self, area_id: str, data: dict[str, Any]) -> None:
        # Convert the flat form fields back to the nested override structure.
        nested: dict[str, dict[str, Any]] = {}
        for field_key, value in data.items():
            for category, key in _OVERRIDE_FIELDS:
                if field_key == _field_key(category, key):
                    nested.setdefault(category, {})[key] = value
                    break
        self._overrides[area_id] = nested

    def _pop_area_data(self, area_id: str) -> None:
        self._overrides.pop(area_id, None)

    async def _async_get_area_defaults(self, area_id: str) -> dict[str, Any]:
        existing = self._current_overrides().get(area_id, {})
        return {
            _field_key(category, key): existing.get(category, {}).get(
                key, vol.UNDEFINED
            )
            for category, key in _OVERRIDE_FIELDS
        }

    def _get_area_name(self, area_id: str) -> str:
        area = ar.async_get(self.hass).async_get_area(area_id)
        return area.name if area else area_id

    # --- End AreaStepMixin implementation ---

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Manage global thresholds and measurement trend windows."""
        if user_input is not None:
            trend_windows = tuple(
                int(user_input[key])
                for key in (
                    "trend_window_short",
                    "trend_window_medium",
                    "trend_window_long",
                )
            )
            if not trend_windows[0] < trend_windows[1] < trend_windows[2]:
                return self.async_show_form(
                    step_id="init",
                    data_schema=self._init_schema(),
                    errors={"base": "invalid_trend_windows"},
                )
            self._thresholds = {}
            for category, key in _THRESHOLD_BOUNDS:
                value = user_input.get(_field_key(category, key))
                if value is not None:
                    self._thresholds.setdefault(category, {})[key] = value
            self._trend_windows = trend_windows
            if self._configured_areas():
                return await self.async_step_overrides()
            return self._async_finish()

        return self.async_show_form(step_id="init", data_schema=self._init_schema())

    def _init_schema(self) -> vol.Schema:
        """Build the global options form schema."""
        thresholds = self._current_thresholds()
        current_windows = self.config_entry.options.get(
            CONF_TREND_WINDOWS, DEFAULT_TREND_WINDOWS
        )
        return vol.Schema(
            {
                vol.Optional(
                    _field_key(category, key),
                    default=thresholds.get(category, {}).get(
                        key, DEFAULT_THRESHOLDS[category][key]
                    ),
                ): _number_selector(category, key)
                for category, key in _THRESHOLD_BOUNDS
            }
            | {
                vol.Required(
                    key, default=current_windows[index]
                ): selector.NumberSelector(
                    selector.NumberSelectorConfig(
                        min=1, max=120, step=1, mode=selector.NumberSelectorMode.BOX
                    )
                )
                for index, key in enumerate(
                    ("trend_window_short", "trend_window_medium", "trend_window_long")
                )
            }
        )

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
                                value=area_id, label=self._get_area_name(area_id)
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

    def _async_finish(self) -> config_entries.ConfigFlowResult:
        """Store thresholds and per-area overrides in the entry options."""
        # _set_area_data already stores nested overrides; only configured
        # areas with overrides are persisted.
        overrides = {}
        for area_id in self._configured_areas():
            override = self._overrides.get(area_id)
            if override:
                overrides[area_id] = override
        return self.async_create_entry(
            data={
                CONF_THRESHOLDS: self._thresholds,
                CONF_OVERRIDES: overrides,
                CONF_TREND_WINDOWS: self._trend_windows,
            }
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
