"""Config flow for the Comfort Assistant integration.

Handles the structural configuration: title, outdoor sensors, areas and
the sensors associated with each area. Editable settings (thresholds and
per-area overrides) are managed by the options flow. After the initial
setup the structure can be changed through the reconfigure step.
"""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.config_entries import SOURCE_RECONFIGURE
from homeassistant.helpers import area_registry as ar, selector

from .const import (
    CONF_AREA_ID,
    CONF_CO2_SENSOR,
    CONF_COOLING_SENSOR,
    CONF_DEHUMIDIFICATION_SENSOR,
    CONF_HEATING_SENSOR,
    CONF_HUMIDITY_SENSOR,
    CONF_INTERNAL,
    CONF_INTERNAL_AREAS,
    CONF_NAME,
    CONF_OUTDOOR,
    CONF_OUTDOOR_HUMIDITY_SENSOR,
    CONF_OUTDOOR_TEMPERATURE_SENSOR,
    CONF_OUTDOOR_WEATHER_ENTITY,
    CONF_PRESENCE_SENSOR,
    CONF_TEMPERATURE_SENSOR,
    CONF_WINDOW_SENSOR,
    DEFAULT_TITLE,
    DEFAULT_WEATHER_ENTITY,
    DOMAIN,
)
from .helpers import async_detect_area_entities, parse_area_config
from .options_flow import ComfortOptionsFlow

_AREA_SENSOR_SELECTORS: tuple[tuple[str, selector.EntitySelector], ...] = (
    (
        CONF_TEMPERATURE_SENSOR,
        selector.EntitySelector(
            selector.EntitySelectorConfig(domain="sensor", device_class="temperature")
        ),
    ),
    (
        CONF_HUMIDITY_SENSOR,
        selector.EntitySelector(
            selector.EntitySelectorConfig(domain="sensor", device_class="humidity")
        ),
    ),
    (
        CONF_CO2_SENSOR,
        selector.EntitySelector(
            selector.EntitySelectorConfig(
                domain="sensor", device_class="carbon_dioxide"
            )
        ),
    ),
    (
        CONF_PRESENCE_SENSOR,
        selector.EntitySelector(selector.EntitySelectorConfig(domain="binary_sensor")),
    ),
    (
        CONF_WINDOW_SENSOR,
        selector.EntitySelector(selector.EntitySelectorConfig(domain="binary_sensor")),
    ),
    (
        CONF_HEATING_SENSOR,
        selector.EntitySelector(selector.EntitySelectorConfig(domain="binary_sensor")),
    ),
    (
        CONF_COOLING_SENSOR,
        selector.EntitySelector(selector.EntitySelectorConfig(domain="binary_sensor")),
    ),
    (
        CONF_DEHUMIDIFICATION_SENSOR,
        selector.EntitySelector(selector.EntitySelectorConfig(domain="binary_sensor")),
    ),
)


# Area fields auto-detected from the area, with the detection result key.
_AREA_DETECTED_KEYS: dict[str, str] = {
    CONF_TEMPERATURE_SENSOR: "temperature",
    CONF_HUMIDITY_SENSOR: "humidity",
    CONF_WINDOW_SENSOR: "window",
}


def _area_field_default(
    key: str,
    current: dict[str, str],
    detected: dict[str, str | None],
) -> Any:
    """Return the default of a per-area sensor field.

    A sensor already configured for the area wins; temperature, humidity
    and window fall back to the sensor detected from the area; every
    other field is empty.
    """
    if value := current.get(key):
        return value
    if detected_key := _AREA_DETECTED_KEYS.get(key):
        return detected.get(detected_key) or vol.UNDEFINED
    return vol.UNDEFINED


class ComfortConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Comfort Assistant."""

    VERSION = 1

    def __init__(self) -> None:
        """Initialize config flow state."""
        self._title: str = DEFAULT_TITLE
        self._structural: dict[str, Any] = {}
        self._selected_areas: list[str] = []
        self._area_index: int = 0
        self._area_sensors: dict[str, dict[str, str]] = {}

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Handle the initial step (title, outdoor sensors and areas)."""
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
        """Collect title, outdoor sensors and areas (user and reconfigure)."""
        errors: dict[str, str] = {}

        if user_input is not None:
            weather_entity = user_input.get(CONF_OUTDOOR_WEATHER_ENTITY)
            if not weather_entity:
                errors["base"] = "invalid_weather"
            else:
                self._title = user_input.get(CONF_NAME, self._title)
                self._structural[CONF_OUTDOOR] = {
                    CONF_OUTDOOR_WEATHER_ENTITY: weather_entity,
                    CONF_OUTDOOR_TEMPERATURE_SENSOR: user_input.get(
                        CONF_OUTDOOR_TEMPERATURE_SENSOR
                    )
                    or "",
                    CONF_OUTDOOR_HUMIDITY_SENSOR: user_input.get(
                        CONF_OUTDOOR_HUMIDITY_SENSOR
                    )
                    or "",
                }
                self._selected_areas = list(user_input.get(CONF_INTERNAL_AREAS, []))
                if self._selected_areas:
                    self._area_index = 0
                    return await self.async_step_area()
                return self._async_finish()

        outdoor = self._structural.get(CONF_OUTDOOR, {})
        schema = vol.Schema(
            {
                vol.Required(CONF_NAME, default=self._title): str,
                vol.Required(
                    CONF_OUTDOOR_WEATHER_ENTITY,
                    default=outdoor.get(
                        CONF_OUTDOOR_WEATHER_ENTITY, DEFAULT_WEATHER_ENTITY
                    ),
                ): selector.EntitySelector(
                    selector.EntitySelectorConfig(domain="weather")
                ),
                vol.Optional(
                    CONF_OUTDOOR_TEMPERATURE_SENSOR,
                    default=outdoor.get(CONF_OUTDOOR_TEMPERATURE_SENSOR)
                    or vol.UNDEFINED,
                ): selector.EntitySelector(
                    selector.EntitySelectorConfig(
                        domain="sensor", device_class="temperature"
                    )
                ),
                vol.Optional(
                    CONF_OUTDOOR_HUMIDITY_SENSOR,
                    default=outdoor.get(CONF_OUTDOOR_HUMIDITY_SENSOR) or vol.UNDEFINED,
                ): selector.EntitySelector(
                    selector.EntitySelectorConfig(
                        domain="sensor", device_class="humidity"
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

    async def async_step_area(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Handle the sensors of each selected area, one step per area."""
        if user_input is not None and self._area_index < len(self._selected_areas):
            area_id = self._selected_areas[self._area_index]
            sensors = {
                key: value
                for key, _ in _AREA_SENSOR_SELECTORS
                if (value := user_input.get(key))
            }
            if sensors:
                self._area_sensors[area_id] = sensors
            else:
                self._area_sensors.pop(area_id, None)
            self._area_index += 1

        if self._area_index < len(self._selected_areas):
            area_id = self._selected_areas[self._area_index]
            area = ar.async_get(self.hass).async_get_area(area_id)
            current = self._area_sensors.get(area_id, {})
            detected = await async_detect_area_entities(self.hass, area_id)
            schema = vol.Schema(
                {
                    vol.Optional(
                        key,
                        default=_area_field_default(key, current, detected),
                    ): entity_selector
                    for key, entity_selector in _AREA_SENSOR_SELECTORS
                }
            )
            return self.async_show_form(
                step_id="area",
                data_schema=schema,
                description_placeholders={
                    "area_name": area.name if area else area_id,
                },
            )

        return self._async_finish()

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
                title=self._title,
                data={**entry.data, **data},
                # Legacy versions stored the whole configuration in options:
                # move the structural keys back to data.
                options={
                    key: value
                    for key, value in entry.options.items()
                    if key not in (CONF_OUTDOOR, CONF_INTERNAL)
                },
            )
        return self.async_create_entry(title=self._title, data=data)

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
        self._title = entry.title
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
