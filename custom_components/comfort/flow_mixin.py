"""Shared mixin for per-area config/options flow steps."""

from __future__ import annotations

from abc import abstractmethod
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.helpers import selector


def optional_suggested_field(key: str, value: Any) -> vol.Optional:
    """Optional form field whose current value is a suggestion, not a default.

    A suggested value pre-fills the control but, unlike a voluptuous
    ``default``, is not re-applied server-side when the field is
    submitted empty: clearing a field is equivalent to never setting it.
    """
    if value is vol.UNDEFINED or value is None:
        return vol.Optional(key)
    return vol.Optional(key, description={"suggested_value": value})


class AreaStepMixin:
    """Mixin providing shared per-area step iteration logic.

    Both ConfigFlow and OptionsFlow iterate over a list of selected areas,
    showing a form for each area and collecting the input into a per-area
    dictionary. This mixin encapsulates that common pattern.
    """

    # Subclasses must define these:
    _selected_areas: list[str]
    _area_index: int

    if TYPE_CHECKING:
        # Provided by config_entries.BaseFlow (ConfigFlow / OptionsFlow).
        def async_show_form(
            self,
            *,
            step_id: str | None = None,
            data_schema: vol.Schema | None = None,
            errors: dict[str, str] | None = None,
            description_placeholders: Mapping[str, str] | None = None,
            last_step: bool | None = None,
            preview: str | None = None,
        ) -> config_entries.ConfigFlowResult: ...

    @property
    @abstractmethod
    def _area_fields(self) -> tuple[tuple[str, selector.Selector], ...]:
        """Return the field definitions for the area step.

        Each tuple is (field_key, selector_instance).
        """
        ...

    @abstractmethod
    async def _async_get_area_defaults(self, area_id: str) -> dict[str, Any]:
        """Return the default values for the fields of a given area."""
        ...

    @abstractmethod
    def _get_area_name(self, area_id: str) -> str:
        """Return the display name for an area."""
        ...

    @abstractmethod
    def _set_area_data(self, area_id: str, data: dict[str, Any]) -> None:
        """Store data for a specific area."""
        ...

    @abstractmethod
    def _pop_area_data(self, area_id: str) -> None:
        """Remove stored data for a specific area."""
        ...

    @abstractmethod
    def _async_finish(self) -> config_entries.ConfigFlowResult:
        """Finish the flow and create/update the entry."""
        ...

    async def async_step_area(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Handle the sensors/overrides of each selected area, one step per area."""
        if user_input is not None and self._area_index < len(self._selected_areas):
            area_id = self._selected_areas[self._area_index]
            # Collect all non-empty fields from user input.
            collected: dict[str, Any] = {}
            for key, _ in self._area_fields:
                if (value := user_input.get(key)) is not None:
                    collected[key] = value
            if collected:
                self._set_area_data(area_id, collected)
            else:
                self._pop_area_data(area_id)
            self._area_index += 1

        if self._area_index < len(self._selected_areas):
            area_id = self._selected_areas[self._area_index]
            defaults = await self._async_get_area_defaults(area_id)
            schema = vol.Schema(
                {
                    # Existing values are suggestions, not defaults: a
                    # field submitted empty is dropped, so clearing it is
                    # equivalent to never setting it.
                    optional_suggested_field(key, defaults.get(key, vol.UNDEFINED)): sel
                    for key, sel in self._area_fields
                }
            )
            return self.async_show_form(
                step_id="area",
                data_schema=schema,
                description_placeholders={"area_name": self._get_area_name(area_id)},
            )

        return self._async_finish()
