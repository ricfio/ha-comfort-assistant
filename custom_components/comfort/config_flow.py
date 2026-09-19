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
                }
                return await self.async_step_temperature_thresholds()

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

    async def async_step_temperature_thresholds(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Handle the temperature thresholds step."""
        errors: dict[str, str] = {}

        if user_input is not None:
            self._data.setdefault(CONF_THRESHOLDS, {})["temperature"] = {
                "min_comfortable": user_input.get("min_comfortable", 18.0),
                "max_comfortable": user_input.get("max_comfortable", 26.0),
                "min_critical": user_input.get("min_critical", 16.0),
                "max_critical": user_input.get("max_critical", 28.0),
            }
            return await self.async_step_humidity_thresholds()

        schema = vol.Schema(
            {
                vol.Required("min_comfortable", default=18.0): vol.Coerce(float),
                vol.Required("max_comfortable", default=26.0): vol.Coerce(float),
                vol.Required("min_critical", default=16.0): vol.Coerce(float),
                vol.Required("max_critical", default=28.0): vol.Coerce(float),
            }
        )

        return self.async_show_form(
            step_id="temperature_thresholds",
            data_schema=schema,
            errors=errors,
        )

    async def async_step_humidity_thresholds(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Handle the humidity thresholds step."""
        errors: dict[str, str] = {}

        if user_input is not None:
            self._data.setdefault(CONF_THRESHOLDS, {})["humidity"] = {
                "min_comfortable": user_input.get("min_humidity_comfortable", 40.0),
                "max_comfortable": user_input.get("max_humidity_comfortable", 60.0),
                "mold_medium": user_input.get("mold_medium", 70.0),
                "mold_high": user_input.get("mold_high", 75.0),
            }
            return await self.async_step_ventilation_thresholds()

        schema = vol.Schema(
            {
                vol.Required("min_humidity_comfortable", default=40.0): vol.Coerce(
                    float
                ),
                vol.Required("max_humidity_comfortable", default=60.0): vol.Coerce(
                    float
                ),
                vol.Required("mold_medium", default=70.0): vol.Coerce(float),
                vol.Required("mold_high", default=75.0): vol.Coerce(float),
            }
        )

        return self.async_show_form(
            step_id="humidity_thresholds",
            data_schema=schema,
            errors=errors,
        )

    async def async_step_ventilation_thresholds(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Handle the ventilation thresholds step."""
        errors: dict[str, str] = {}

        if user_input is not None:
            self._data.setdefault(CONF_THRESHOLDS, {})["ventilation"] = {
                "tolerance": user_input.get("ventilation_tolerance", 1.5),
                "min_humidity": user_input.get("ventilation_min_humidity", 60.0),
            }
            return self.async_create_entry(title=self._title, data=self._data)

        schema = vol.Schema(
            {
                vol.Required("ventilation_tolerance", default=1.5): vol.Coerce(float),
                vol.Required("ventilation_min_humidity", default=60.0): vol.Coerce(
                    float
                ),
            }
        )

        return self.async_show_form(
            step_id="ventilation_thresholds",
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
    """Handle options flow for Comfort Assistant sequentially."""

    config_entry: config_entries.ConfigEntry

    def __init__(self) -> None:
        """Initialize options flow."""
        self._data: dict[str, Any] = {}
        self._title: str | None = None

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Manage global settings (title, weather, sensors, areas) - first step of options flow."""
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
                return await self.async_step_temperature_thresholds()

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

    async def async_step_temperature_thresholds(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Handle the temperature thresholds step in options."""
        errors: dict[str, str] = {}
        current_config = (
            self.config_entry.options
            if self.config_entry.options
            else self.config_entry.data
        )
        thresholds = current_config.get(CONF_THRESHOLDS, {})
        temp_t = thresholds.get("temperature", {})

        if user_input is not None:
            if not self._data:
                self._data = dict(current_config)
            self._data.setdefault(CONF_THRESHOLDS, {})["temperature"] = {
                "min_comfortable": user_input.get("min_comfortable", 18.0),
                "max_comfortable": user_input.get("max_comfortable", 26.0),
                "min_critical": user_input.get("min_critical", 16.0),
                "max_critical": user_input.get("max_critical", 28.0),
            }
            return await self.async_step_humidity_thresholds()

        schema = vol.Schema(
            {
                vol.Required(
                    "min_comfortable", default=temp_t.get("min_comfortable", 18.0)
                ): vol.Coerce(float),
                vol.Required(
                    "max_comfortable", default=temp_t.get("max_comfortable", 26.0)
                ): vol.Coerce(float),
                vol.Required(
                    "min_critical", default=temp_t.get("min_critical", 16.0)
                ): vol.Coerce(float),
                vol.Required(
                    "max_critical", default=temp_t.get("max_critical", 28.0)
                ): vol.Coerce(float),
            }
        )

        return self.async_show_form(
            step_id="temperature_thresholds",
            data_schema=schema,
            errors=errors,
        )

    async def async_step_humidity_thresholds(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Handle the humidity thresholds step in options."""
        errors: dict[str, str] = {}
        current_config = (
            self.config_entry.options
            if self.config_entry.options
            else self.config_entry.data
        )
        thresholds = current_config.get(CONF_THRESHOLDS, {})
        hum_t = thresholds.get("humidity", {})

        if user_input is not None:
            if not self._data:
                self._data = dict(current_config)
            self._data.setdefault(CONF_THRESHOLDS, {})["humidity"] = {
                "min_comfortable": user_input.get("min_humidity_comfortable", 40.0),
                "max_comfortable": user_input.get("max_humidity_comfortable", 60.0),
                "mold_medium": user_input.get("mold_medium", 70.0),
                "mold_high": user_input.get("mold_high", 75.0),
            }
            return await self.async_step_ventilation_thresholds()

        schema = vol.Schema(
            {
                vol.Required(
                    "min_humidity_comfortable",
                    default=hum_t.get("min_comfortable", 40.0),
                ): vol.Coerce(float),
                vol.Required(
                    "max_humidity_comfortable",
                    default=hum_t.get("max_comfortable", 60.0),
                ): vol.Coerce(float),
                vol.Required(
                    "mold_medium", default=hum_t.get("mold_medium", 70.0)
                ): vol.Coerce(float),
                vol.Required(
                    "mold_high", default=hum_t.get("mold_high", 75.0)
                ): vol.Coerce(float),
            }
        )

        return self.async_show_form(
            step_id="humidity_thresholds",
            data_schema=schema,
            errors=errors,
        )

    async def async_step_ventilation_thresholds(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Handle the ventilation thresholds step in options and save."""
        errors: dict[str, str] = {}
        current_config = (
            self.config_entry.options
            if self.config_entry.options
            else self.config_entry.data
        )
        thresholds = current_config.get(CONF_THRESHOLDS, {})
        vent_t = thresholds.get("ventilation", {})

        if user_input is not None:
            if not self._data:
                self._data = dict(current_config)
            self._data.setdefault(CONF_THRESHOLDS, {})["ventilation"] = {
                "tolerance": user_input.get("ventilation_tolerance", 1.5),
                "min_humidity": user_input.get("ventilation_min_humidity", 60.0),
            }
            title = self._title if self._title is not None else self.config_entry.title
            return self.async_create_entry(title=title, data=self._data)

        schema = vol.Schema(
            {
                vol.Required(
                    "ventilation_tolerance", default=vent_t.get("tolerance", 1.5)
                ): vol.Coerce(float),
                vol.Required(
                    "ventilation_min_humidity", default=vent_t.get("min_humidity", 60.0)
                ): vol.Coerce(float),
            }
        )

        return self.async_show_form(
            step_id="ventilation_thresholds",
            data_schema=schema,
            errors=errors,
        )
