from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.helpers import selector

from .const import (
    DOMAIN,
    CONF_OUTDOOR,
    CONF_OUTDOOR_WEATHER_ENTITY,
    CONF_OUTDOOR_TEMPERATURE_SENSOR,
    CONF_OUTDOOR_HUMIDITY_SENSOR,
    CONF_INTERNAL,
    CONF_INTERNAL_AREAS,
    CONF_THRESHOLDS,
    CONF_OVERRIDES,
)

_LOGGER = logging.getLogger(__name__)


class ComfortConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Comfort Assistant."""

    VERSION = 1

    def __init__(self) -> None:
        """Initialize config flow."""
        self._data: dict[str, Any] = {}
        self._title: str = "Home"

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Handle the initial step (title, sensors and areas)."""
        if self._async_current_entries():
            return self.async_abort(reason="single_instance_allowed")

        errors: dict[str, str] = {}

        if user_input is not None:
            weather_entity = user_input.get(CONF_OUTDOOR_WEATHER_ENTITY)
            if not weather_entity:
                errors["base"] = "invalid_weather"
            else:
                self._title = user_input.pop("name", "Home")
                self._data = {
                    CONF_OUTDOOR: {
                        CONF_OUTDOOR_WEATHER_ENTITY: weather_entity,
                        CONF_OUTDOOR_TEMPERATURE_SENSOR: user_input.get(
                            CONF_OUTDOOR_TEMPERATURE_SENSOR, ""
                        ),
                        CONF_OUTDOOR_HUMIDITY_SENSOR: user_input.get(
                            CONF_OUTDOOR_HUMIDITY_SENSOR, ""
                        ),
                    },
                    CONF_INTERNAL: {
                        CONF_INTERNAL_AREAS: user_input.get(CONF_INTERNAL_AREAS, []),
                    },
                    CONF_OVERRIDES: {},
                    CONF_THRESHOLDS: {},
                }
                return self.async_create_entry(title=self._title, data=self._data)

        schema = vol.Schema(
            {
                vol.Required("name", default="Home"): str,
                vol.Required(
                    CONF_OUTDOOR_WEATHER_ENTITY, default="weather.forecast_home"
                ): selector.EntitySelector(
                    selector.EntitySelectorConfig(domain="weather")
                ),
                vol.Optional(CONF_OUTDOOR_TEMPERATURE_SENSOR): selector.EntitySelector(
                    selector.EntitySelectorConfig(
                        domain="sensor", device_class="temperature"
                    )
                ),
                vol.Optional(CONF_OUTDOOR_HUMIDITY_SENSOR): selector.EntitySelector(
                    selector.EntitySelectorConfig(
                        domain="sensor", device_class="humidity"
                    )
                ),
                vol.Optional(CONF_INTERNAL_AREAS, default=[]): selector.AreaSelector(
                    selector.AreaSelectorConfig(multiple=True)
                ),
            }
        )

        return self.async_show_form(
            step_id="user",
            data_schema=schema,
            errors=errors,
        )

    @staticmethod
    def async_get_options_flow(
        config_entry: config_entries.ConfigFlow,
    ) -> ComfortOptionsFlow:
        """Get the options flow for this handler."""
        return ComfortOptionsFlow()


class ComfortOptionsFlow(config_entries.OptionsFlow):
    """Handle options flow for Comfort Assistant."""

    config_entry: config_entries.ConfigEntry

    def __init__(self) -> None:
        """Initialize options flow."""
        self._data: dict[str, Any] = {}
        self._title: str | None = None

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Manage global settings (title, weather, sensors, areas)."""
        errors: dict[str, str] = {}
        current_config = (
            self.config_entry.options
            if self.config_entry.options
            else self.config_entry.data
        )

        if user_input is not None:
            weather_entity = user_input.get(CONF_OUTDOOR_WEATHER_ENTITY)
            if not weather_entity:
                errors["base"] = "invalid_weather"
            else:
                self._title = user_input.pop("name", self.config_entry.title)
                self._data = dict(current_config)
                self._data[CONF_OUTDOOR] = {
                    CONF_OUTDOOR_WEATHER_ENTITY: weather_entity,
                    CONF_OUTDOOR_TEMPERATURE_SENSOR: user_input.get(
                        CONF_OUTDOOR_TEMPERATURE_SENSOR, ""
                    ),
                    CONF_OUTDOOR_HUMIDITY_SENSOR: user_input.get(
                        CONF_OUTDOOR_HUMIDITY_SENSOR, ""
                    ),
                }
                new_areas = user_input.get(CONF_INTERNAL_AREAS, [])
                self._data[CONF_INTERNAL] = {
                    CONF_INTERNAL_AREAS: new_areas,
                }
                # Clean up overrides for areas no longer selected
                overrides = self._data.get(CONF_OVERRIDES, {})
                self._data[CONF_OVERRIDES] = {
                    k: v for k, v in overrides.items() if k in new_areas
                }
                title = (
                    self._title if self._title is not None else self.config_entry.title
                )
                return self.async_create_entry(title=title, data=self._data)

        current_external = current_config.get(CONF_OUTDOOR, {})
        current_internal = current_config.get(CONF_INTERNAL, {})

        schema = vol.Schema(
            {
                vol.Required("name", default=self.config_entry.title): str,
                vol.Required(
                    CONF_OUTDOOR_WEATHER_ENTITY,
                    default=current_external.get(
                        CONF_OUTDOOR_WEATHER_ENTITY, "weather.forecast_home"
                    ),
                ): selector.EntitySelector(
                    selector.EntitySelectorConfig(domain="weather")
                ),
                vol.Optional(
                    CONF_OUTDOOR_TEMPERATURE_SENSOR,
                    default=current_external.get(CONF_OUTDOOR_TEMPERATURE_SENSOR, "")
                    or vol.UNDEFINED,
                ): selector.EntitySelector(
                    selector.EntitySelectorConfig(
                        domain="sensor", device_class="temperature"
                    )
                ),
                vol.Optional(
                    CONF_OUTDOOR_HUMIDITY_SENSOR,
                    default=current_external.get(CONF_OUTDOOR_HUMIDITY_SENSOR, "")
                    or vol.UNDEFINED,
                ): selector.EntitySelector(
                    selector.EntitySelectorConfig(
                        domain="sensor", device_class="humidity"
                    )
                ),
                vol.Optional(
                    CONF_INTERNAL_AREAS,
                    default=current_internal.get(CONF_INTERNAL_AREAS, []),
                ): selector.AreaSelector(selector.AreaSelectorConfig(multiple=True)),
            }
        )

        return self.async_show_form(
            step_id="init",
            data_schema=schema,
            errors=errors,
        )
