"""Config flow for the Comfort Assistant integration.

Handles the structural configuration: outdoor sensors, areas and
the sensors associated with each area. Editable settings (thresholds and
per-area overrides) are managed by the options flow. After the initial
setup the structure can be changed through the reconfigure step.
"""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.config_entries import SOURCE_RECONFIGURE
from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar, selector

from .const import (
    CONF_AREA_ID,
    CONF_OUTDOOR_TEMPERATURE_SENSOR,
    CONF_OUTDOOR_HUMIDITY_SENSOR,
    CONF_CO2_SENSOR,
    CONF_COOLING_SENSOR,
    CONF_DEHUMIDIFICATION_SENSOR,
    CONF_HEATING_SENSOR,
    CONF_HUMIDITY_SENSOR,
    CONF_INTERNAL,
    CONF_INTERNAL_AREAS,
    CONF_OUTDOOR,
    CONF_OUTDOOR_WEATHER_ENTITY,
    CONF_PRESENCE_SENSOR,
    CONF_ROOT,
    CONF_TEMPERATURE_SENSOR,
    CONF_WINDOW_SENSOR,
    DEFAULT_WEATHER_ENTITY,
    DOMAIN,
)
from .flow_mixin import AreaStepMixin, optional_suggested_field
from .helpers import (
    async_detect_area_climate_entity,
    async_detect_area_entities,
    async_get_comfort_entity_ids,
    async_get_excluded_entity_ids,
    parse_area_config,
)
from .options_flow import ComfortOptionsFlow


def _get_area_sensor_selectors(
    hass: HomeAssistant,
    area_id: str | None = None,
) -> tuple[tuple[str, selector.EntitySelector], ...]:
    outdoor_excluded = async_get_comfort_entity_ids(hass)
    indoor_excluded = async_get_excluded_entity_ids(hass, area_id)
    hvac_excluded = async_get_excluded_entity_ids(
        hass, area_id, allow_external_domains={"climate"}
    )
    return (
        (
            CONF_OUTDOOR_TEMPERATURE_SENSOR,
            selector.EntitySelector(
                selector.EntitySelectorConfig(
                    domain="sensor",
                    device_class="temperature",
                    exclude_entities=outdoor_excluded,
                )
            ),
        ),
        (
            CONF_OUTDOOR_HUMIDITY_SENSOR,
            selector.EntitySelector(
                selector.EntitySelectorConfig(
                    domain="sensor",
                    device_class="humidity",
                    exclude_entities=outdoor_excluded,
                )
            ),
        ),
        (
            CONF_TEMPERATURE_SENSOR,
            selector.EntitySelector(
                selector.EntitySelectorConfig(
                    domain="sensor",
                    device_class="temperature",
                    exclude_entities=indoor_excluded,
                )
            ),
        ),
        (
            CONF_HUMIDITY_SENSOR,
            selector.EntitySelector(
                selector.EntitySelectorConfig(
                    domain="sensor",
                    device_class="humidity",
                    exclude_entities=indoor_excluded,
                )
            ),
        ),
        (
            CONF_CO2_SENSOR,
            selector.EntitySelector(
                selector.EntitySelectorConfig(
                    domain="sensor",
                    device_class="carbon_dioxide",
                    exclude_entities=indoor_excluded,
                )
            ),
        ),
        (
            CONF_PRESENCE_SENSOR,
            selector.EntitySelector(
                selector.EntitySelectorConfig(
                    domain="binary_sensor",
                    exclude_entities=indoor_excluded,
                )
            ),
        ),
        (
            CONF_WINDOW_SENSOR,
            selector.EntitySelector(
                selector.EntitySelectorConfig(
                    domain="binary_sensor",
                    exclude_entities=indoor_excluded,
                )
            ),
        ),
        (
            CONF_HEATING_SENSOR,
            selector.EntitySelector(
                selector.EntitySelectorConfig(
                    domain=["binary_sensor", "climate"],
                    exclude_entities=hvac_excluded,
                )
            ),
        ),
        (
            CONF_COOLING_SENSOR,
            selector.EntitySelector(
                selector.EntitySelectorConfig(
                    domain=["binary_sensor", "climate"],
                    exclude_entities=hvac_excluded,
                )
            ),
        ),
        (
            CONF_DEHUMIDIFICATION_SENSOR,
            selector.EntitySelector(
                selector.EntitySelectorConfig(
                    domain=["binary_sensor", "climate"],
                    exclude_entities=hvac_excluded,
                )
            ),
        ),
    )


# Area fields auto-detected from the area, with the detection result key.
_AREA_DETECTED_KEYS: dict[str, str] = {
    CONF_TEMPERATURE_SENSOR: "temperature",
    CONF_HUMIDITY_SENSOR: "humidity",
    CONF_WINDOW_SENSOR: "window",
    CONF_HEATING_SENSOR: "climate",
    CONF_COOLING_SENSOR: "climate",
}


def _area_field_default(
    key: str,
    current: dict[str, str],
    detected: dict[str, str | None],
) -> Any:
    """Return the default of a per-area sensor field.

    A sensor already configured for the area wins. Temperature, humidity,
    window, heating, and cooling may fall back to an unambiguous source
    detected from the area; other fields remain empty.
    """
    if value := current.get(key):
        return value
    if detected_key := _AREA_DETECTED_KEYS.get(key):
        return detected.get(detected_key) or vol.UNDEFINED
    return vol.UNDEFINED


class ComfortConfigFlow(AreaStepMixin, config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Comfort Assistant."""

    # Version 2: uniform area schema (internal.areas is always a list of
    # dicts; v1 stored areas without sensors as plain id strings —
    # see async_migrate_entry in __init__.py).
    VERSION = 2

    def __init__(self) -> None:
        """Initialize config flow state."""
        self._structural: dict[str, Any] = {}
        self._selected_areas: list[str] = []
        self._area_index: int = 0
        self._area_sensors: dict[str, dict[str, str]] = {}

    # --- AreaStepMixin implementation ---

    @property
    def _area_fields(self) -> tuple[tuple[str, selector.Selector], ...]:
        current_area_id = (
            self._selected_areas[self._area_index]
            if self._selected_areas
            and 0 <= self._area_index < len(self._selected_areas)
            else None
        )
        return _get_area_sensor_selectors(self.hass, current_area_id)

    def _set_area_data(self, area_id: str, data: dict[str, Any]) -> None:
        self._area_sensors[area_id] = data

    def _pop_area_data(self, area_id: str) -> None:
        self._area_sensors.pop(area_id, None)

    async def _async_get_area_defaults(self, area_id: str) -> dict[str, Any]:
        current = self._area_sensors.get(area_id, {})
        detected = await async_detect_area_entities(self.hass, area_id)
        detected["climate"] = await async_detect_area_climate_entity(self.hass, area_id)
        return {
            key: _area_field_default(key, current, detected)
            for key, _ in _get_area_sensor_selectors(self.hass, area_id)
        }

    def _get_area_name(self, area_id: str) -> str:
        area = ar.async_get(self.hass).async_get_area(area_id)
        return area.name if area else area_id

    # --- End AreaStepMixin implementation ---

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Handle the initial step (general and outdoor sensors)."""
        # A reconfigure flow updates the existing entry and is also routed
        # here by step id, so it must not run the single-instance check.
        if self.source != SOURCE_RECONFIGURE and self._async_current_entries():
            return self.async_abort(reason="single_instance_allowed")
        return await self._async_step_structure(user_input)

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Handle a reconfiguration of the structural settings."""
        self._seed_from_entry(self._get_reconfigure_entry())
        return await self._async_step_structure(user_input)

    async def _async_step_structure(
        self, user_input: dict[str, Any] | None
    ) -> config_entries.ConfigFlowResult:
        """Collect the general and outdoor sensor configuration."""
        errors: dict[str, str] = {}

        if user_input is not None:
            outdoor_weather_entity = user_input.get(CONF_OUTDOOR_WEATHER_ENTITY)
            if not outdoor_weather_entity:
                errors["base"] = "invalid_weather"
            else:
                outdoor_temperature_sensor = (
                    user_input.get(CONF_OUTDOOR_TEMPERATURE_SENSOR) or ""
                )
                outdoor_humidity_sensor = (
                    user_input.get(CONF_OUTDOOR_HUMIDITY_SENSOR) or ""
                )
                self._structural[CONF_OUTDOOR] = {
                    CONF_OUTDOOR_WEATHER_ENTITY: outdoor_weather_entity,
                    CONF_OUTDOOR_TEMPERATURE_SENSOR: outdoor_temperature_sensor,
                    CONF_OUTDOOR_HUMIDITY_SENSOR: outdoor_humidity_sensor,
                }
                # Tests submit the areas together with the outdoor sensors;
                # the real frontend goes through the dedicated areas step.
                if CONF_INTERNAL_AREAS in user_input:
                    self._selected_areas = list(user_input.get(CONF_INTERNAL_AREAS, []))
                    if self._selected_areas:
                        self._area_index = 0
                        return await self.async_step_area()
                    return self._async_finish()
                return await self.async_step_areas()

        excluded = async_get_comfort_entity_ids(self.hass)
        outdoor = self._structural.get(CONF_OUTDOOR, {})
        schema = vol.Schema(
            {
                vol.Required(
                    CONF_OUTDOOR_WEATHER_ENTITY,
                    default=outdoor.get(
                        CONF_OUTDOOR_WEATHER_ENTITY, DEFAULT_WEATHER_ENTITY
                    ),
                ): selector.EntitySelector(
                    selector.EntitySelectorConfig(domain="weather")
                ),
                # Optional sensors use suggestions, not defaults:
                # clearing one falls back to the configured weather
                # entity, exactly like never setting it.
                optional_suggested_field(
                    CONF_OUTDOOR_TEMPERATURE_SENSOR,
                    outdoor.get(CONF_OUTDOOR_TEMPERATURE_SENSOR) or vol.UNDEFINED,
                ): selector.EntitySelector(
                    selector.EntitySelectorConfig(
                        domain="sensor",
                        device_class="temperature",
                        exclude_entities=excluded,
                    )
                ),
                optional_suggested_field(
                    CONF_OUTDOOR_HUMIDITY_SENSOR,
                    outdoor.get(CONF_OUTDOOR_HUMIDITY_SENSOR) or vol.UNDEFINED,
                ): selector.EntitySelector(
                    selector.EntitySelectorConfig(
                        domain="sensor",
                        device_class="humidity",
                        exclude_entities=excluded,
                    )
                ),
                vol.Optional(
                    CONF_INTERNAL_AREAS, default=self._selected_areas
                ): selector.AreaSelector(selector.AreaSelectorConfig(multiple=True)),
            }
        )

        return self.async_show_form(
            step_id="user",
            data_schema=schema,
            errors=errors,
        )

    async def async_step_areas(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Select the areas to configure."""

        if user_input is not None:
            self._selected_areas = list(user_input.get(CONF_INTERNAL_AREAS, []))

            if self._selected_areas:
                self._area_index = 0
                return await self.async_step_area()

            return self._async_finish()

        schema = vol.Schema(
            {
                vol.Required(
                    CONF_INTERNAL_AREAS,
                    default=self._selected_areas,
                ): selector.AreaSelector(selector.AreaSelectorConfig(multiple=True)),
            }
        )

        return self.async_show_form(
            step_id="areas",
            data_schema=schema,
        )

    def _async_finish(self) -> config_entries.ConfigFlowResult:
        """Create the entry (user flow) or update it (reconfigure flow)."""
        data = {
            **self._structural,
            CONF_INTERNAL: {CONF_INTERNAL_AREAS: self._build_areas()},
        }
        if self.source == SOURCE_RECONFIGURE:
            entry = self._get_reconfigure_entry()
            return self.async_update_reload_and_abort(
                entry,
                title=CONF_ROOT,
                data={**entry.data, **data},
                options={
                    key: value
                    for key, value in entry.options.items()
                    if key not in (CONF_OUTDOOR, CONF_INTERNAL)
                },
            )
        return self.async_create_entry(title=CONF_ROOT, data=data)

    def _build_areas(self) -> list[dict[str, Any]]:
        """Build the per-area configuration preserving the selection order."""
        return [
            {CONF_AREA_ID: area_id, **self._area_sensors.get(area_id, {})}
            for area_id in self._selected_areas
        ]

    def _seed_from_entry(self, entry: config_entries.ConfigEntry) -> None:
        """Seed the flow state from the entry being reconfigured."""
        # Structural configuration lives in data; fall back to options for
        # legacy entries configured through the old options flow.
        source = (
            entry.options
            if CONF_INTERNAL in entry.options or CONF_OUTDOOR in entry.options
            else entry.data
        )
        self._structural = {CONF_OUTDOOR: dict(source.get(CONF_OUTDOOR, {}))}
        self._selected_areas = []
        self._area_sensors = {}
        for item in source.get(CONF_INTERNAL, {}).get(CONF_INTERNAL_AREAS, []):
            area_id, sensors = parse_area_config(item)
            if area_id:
                self._selected_areas.append(area_id)
                self._area_sensors[area_id] = dict(sensors)
        self._area_index = 0

    @staticmethod
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> ComfortOptionsFlow:
        """Get the options flow for this handler."""
        return ComfortOptionsFlow()
