from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.helpers import selector, area_registry as ar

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
from .options_flow import ComfortOptionsFlow

_LOGGER = logging.getLogger(__name__)


class ComfortConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Comfort Assistant."""

    VERSION = 1

    def __init__(self) -> None:
        """Initialize config flow."""
        self._data: dict[str, Any] = {}
        self._title: str = "Home"
        self._selected_areas: list[str] = []
        self._area_index: int = 0
        self._area_window_map: dict[str, str] = {}
        self._area_heating_map: dict[str, str] = {}
        self._area_cooling_map: dict[str, str] = {}
        self._area_dehumidification_map: dict[str, str] = {}
        self._area_co2_map: dict[str, str] = {}
        self._area_presence_map: dict[str, str] = {}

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
                self._selected_areas = user_input.get(CONF_INTERNAL_AREAS, [])
                self._area_index = 0
                self._area_window_map = {}
                self._area_heating_map = {}
                self._area_cooling_map = {}
                self._area_dehumidification_map = {}
                self._area_co2_map = {}
                self._area_presence_map = {}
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
                    CONF_OVERRIDES: {},
                    CONF_THRESHOLDS: {},
                }
                if self._selected_areas:
                    return await self.async_step_area()
                self._data[CONF_INTERNAL] = {CONF_INTERNAL_AREAS: []}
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

    async def async_step_area(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Handle optional window and climate sensors configuration for each area sequentially."""
        if user_input is not None:
            if self._area_index < len(self._selected_areas):
                area_id = self._selected_areas[self._area_index]
                window_sensor = user_input.get("window_sensor")
                heating_sensor = user_input.get("heating_sensor")
                cooling_sensor = user_input.get("cooling_sensor")
                dehumidification_sensor = user_input.get("dehumidification_sensor")
                co2_sensor = user_input.get("co2_sensor")
                presence_sensor = user_input.get("presence_sensor")

                if window_sensor:
                    self._area_window_map[area_id] = window_sensor
                else:
                    self._area_window_map.pop(area_id, None)

                if heating_sensor:
                    self._area_heating_map[area_id] = heating_sensor
                else:
                    self._area_heating_map.pop(area_id, None)

                if cooling_sensor:
                    self._area_cooling_map[area_id] = cooling_sensor
                else:
                    self._area_cooling_map.pop(area_id, None)

                if dehumidification_sensor:
                    self._area_dehumidification_map[area_id] = dehumidification_sensor
                else:
                    self._area_dehumidification_map.pop(area_id, None)

                if co2_sensor:
                    self._area_co2_map[area_id] = co2_sensor
                else:
                    self._area_co2_map.pop(area_id, None)

                if presence_sensor:
                    self._area_presence_map[area_id] = presence_sensor
                else:
                    self._area_presence_map.pop(area_id, None)

                self._area_index += 1

        if self._area_index < len(self._selected_areas):
            area_id = self._selected_areas[self._area_index]
            area_reg = ar.async_get(self.hass)
            area = area_reg.async_get_area(area_id)
            area_name = area.name if area else area_id

            current_window = self._area_window_map.get(area_id, vol.UNDEFINED)
            current_heating = self._area_heating_map.get(area_id, vol.UNDEFINED)
            current_cooling = self._area_cooling_map.get(area_id, vol.UNDEFINED)
            current_dehumidification = self._area_dehumidification_map.get(
                area_id, vol.UNDEFINED
            )
            current_co2 = self._area_co2_map.get(area_id, vol.UNDEFINED)
            current_presence = self._area_presence_map.get(area_id, vol.UNDEFINED)
            binary_selector_config = selector.EntitySelectorConfig(
                domain="binary_sensor"
            )
            co2_selector_config = selector.EntitySelectorConfig(
                domain="sensor", device_class="carbon_dioxide"
            )

            schema = vol.Schema(
                {
                    vol.Optional(
                        "window_sensor", default=current_window
                    ): selector.EntitySelector(binary_selector_config),
                    vol.Optional(
                        "heating_sensor", default=current_heating
                    ): selector.EntitySelector(binary_selector_config),
                    vol.Optional(
                        "cooling_sensor", default=current_cooling
                    ): selector.EntitySelector(binary_selector_config),
                    vol.Optional(
                        "dehumidification_sensor", default=current_dehumidification
                    ): selector.EntitySelector(binary_selector_config),
                    vol.Optional(
                        "co2_sensor", default=current_co2
                    ): selector.EntitySelector(co2_selector_config),
                    vol.Optional(
                        "presence_sensor", default=current_presence
                    ): selector.EntitySelector(binary_selector_config),
                }
            )
            return self.async_show_form(
                step_id="area",
                data_schema=schema,
                description_placeholders={"area_name": area_name},
            )
        else:
            configured_areas: list[Any] = []
            for area_id in self._selected_areas:
                ws = self._area_window_map.get(area_id)
                hs = self._area_heating_map.get(area_id)
                cs = self._area_cooling_map.get(area_id)
                ds = self._area_dehumidification_map.get(area_id)
                co2_s = self._area_co2_map.get(area_id)
                ps = self._area_presence_map.get(area_id)

                if ws or hs or cs or ds or co2_s or ps:
                    area_dict: dict[str, Any] = {"area_id": area_id}
                    if ws:
                        area_dict["window_sensor"] = ws
                    if hs:
                        area_dict["heating_sensor"] = hs
                    if cs:
                        area_dict["cooling_sensor"] = cs
                    if ds:
                        area_dict["dehumidification_sensor"] = ds
                    if co2_s:
                        area_dict["co2_sensor"] = co2_s
                    if ps:
                        area_dict["presence_sensor"] = ps
                    configured_areas.append(area_dict)
                else:
                    configured_areas.append(area_id)
            self._data[CONF_INTERNAL] = {CONF_INTERNAL_AREAS: configured_areas}
            return self.async_create_entry(title=self._title, data=self._data)

    @staticmethod
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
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
        self._selected_areas: list[str] = []
        self._area_index: int = 0
        self._area_window_map: dict[str, str] = {}
        self._area_heating_map: dict[str, str] = {}
        self._area_cooling_map: dict[str, str] = {}
        self._area_dehumidification_map: dict[str, str] = {}
        self._area_co2_map: dict[str, str] = {}
        self._area_presence_map: dict[str, str] = {}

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

        current_internal = current_config.get(CONF_INTERNAL, {})
        current_areas = current_internal.get(CONF_INTERNAL_AREAS, [])
        default_area_ids = []
        current_window_map = {}
        current_heating_map = {}
        current_cooling_map = {}
        current_dehumidification_map = {}
        current_co2_map = {}
        current_presence_map = {}
        for item in current_areas:
            (
                area_id,
                _,
                window_sensor,
                heating_sensor,
                cooling_sensor,
                dehumidification_sensor,
                co2_sensor,
                presence_sensor,
            ) = parse_area_config(item)
            if area_id:
                default_area_ids.append(area_id)
                if window_sensor:
                    current_window_map[area_id] = window_sensor
                if heating_sensor:
                    current_heating_map[area_id] = heating_sensor
                if cooling_sensor:
                    current_cooling_map[area_id] = cooling_sensor
                if dehumidification_sensor:
                    current_dehumidification_map[area_id] = dehumidification_sensor
                if co2_sensor:
                    current_co2_map[area_id] = co2_sensor
                if presence_sensor:
                    current_presence_map[area_id] = presence_sensor

        if user_input is not None:
            weather_entity = user_input.get(CONF_OUTDOOR_WEATHER_ENTITY)
            if not weather_entity:
                errors["base"] = "invalid_weather"
            else:
                self._title = user_input.pop("name", self.config_entry.title)
                self._selected_areas = user_input.get(CONF_INTERNAL_AREAS, [])
                self._area_index = 0
                self._area_window_map = dict(current_window_map)
                self._area_heating_map = dict(current_heating_map)
                self._area_cooling_map = dict(current_cooling_map)
                self._area_dehumidification_map = dict(current_dehumidification_map)
                self._area_co2_map = dict(current_co2_map)
                self._area_presence_map = dict(current_presence_map)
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
                if self._selected_areas:
                    return await self.async_step_area()
                self._data[CONF_INTERNAL] = {CONF_INTERNAL_AREAS: []}
                overrides = self._data.get(CONF_OVERRIDES, {})
                self._data[CONF_OVERRIDES] = {
                    k: v for k, v in overrides.items() if k in []
                }
                title = (
                    self._title if self._title is not None else self.config_entry.title
                )
                return self.async_create_entry(title=title, data=self._data)

        current_external = current_config.get(CONF_OUTDOOR, {})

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
                    default=default_area_ids,
                ): selector.AreaSelector(selector.AreaSelectorConfig(multiple=True)),
            }
        )

        return self.async_show_form(
            step_id="init",
            data_schema=schema,
            errors=errors,
        )

    async def async_step_area(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Handle optional window and climate sensors configuration sequentially in options flow."""
        if user_input is not None:
            if self._area_index < len(self._selected_areas):
                area_id = self._selected_areas[self._area_index]
                window_sensor = user_input.get("window_sensor")
                heating_sensor = user_input.get("heating_sensor")
                cooling_sensor = user_input.get("cooling_sensor")
                dehumidification_sensor = user_input.get("dehumidification_sensor")
                co2_sensor = user_input.get("co2_sensor")
                presence_sensor = user_input.get("presence_sensor")

                if window_sensor:
                    self._area_window_map[area_id] = window_sensor
                else:
                    self._area_window_map.pop(area_id, None)

                if heating_sensor:
                    self._area_heating_map[area_id] = heating_sensor
                else:
                    self._area_heating_map.pop(area_id, None)

                if cooling_sensor:
                    self._area_cooling_map[area_id] = cooling_sensor
                else:
                    self._area_cooling_map.pop(area_id, None)

                if dehumidification_sensor:
                    self._area_dehumidification_map[area_id] = dehumidification_sensor
                else:
                    self._area_dehumidification_map.pop(area_id, None)

                if co2_sensor:
                    self._area_co2_map[area_id] = co2_sensor
                else:
                    self._area_co2_map.pop(area_id, None)

                if presence_sensor:
                    self._area_presence_map[area_id] = presence_sensor
                else:
                    self._area_presence_map.pop(area_id, None)

                self._area_index += 1

        if self._area_index < len(self._selected_areas):
            area_id = self._selected_areas[self._area_index]
            area_reg = ar.async_get(self.hass)
            area = area_reg.async_get_area(area_id)
            area_name = area.name if area else area_id

            current_window = self._area_window_map.get(area_id, vol.UNDEFINED)
            current_heating = self._area_heating_map.get(area_id, vol.UNDEFINED)
            current_cooling = self._area_cooling_map.get(area_id, vol.UNDEFINED)
            current_dehumidification = self._area_dehumidification_map.get(
                area_id, vol.UNDEFINED
            )
            current_co2 = self._area_co2_map.get(area_id, vol.UNDEFINED)
            current_presence = self._area_presence_map.get(area_id, vol.UNDEFINED)
            binary_selector_config = selector.EntitySelectorConfig(
                domain="binary_sensor"
            )
            co2_selector_config = selector.EntitySelectorConfig(
                domain="sensor", device_class="carbon_dioxide"
            )

            schema = vol.Schema(
                {
                    vol.Optional(
                        "window_sensor", default=current_window
                    ): selector.EntitySelector(binary_selector_config),
                    vol.Optional(
                        "heating_sensor", default=current_heating
                    ): selector.EntitySelector(binary_selector_config),
                    vol.Optional(
                        "cooling_sensor", default=current_cooling
                    ): selector.EntitySelector(binary_selector_config),
                    vol.Optional(
                        "dehumidification_sensor", default=current_dehumidification
                    ): selector.EntitySelector(binary_selector_config),
                    vol.Optional(
                        "co2_sensor", default=current_co2
                    ): selector.EntitySelector(co2_selector_config),
                    vol.Optional(
                        "presence_sensor", default=current_presence
                    ): selector.EntitySelector(binary_selector_config),
                }
            )
            return self.async_show_form(
                step_id="area",
                data_schema=schema,
                description_placeholders={"area_name": area_name},
            )
        else:
            configured_areas: list[Any] = []
            for area_id in self._selected_areas:
                ws = self._area_window_map.get(area_id)
                hs = self._area_heating_map.get(area_id)
                cs = self._area_cooling_map.get(area_id)
                ds = self._area_dehumidification_map.get(area_id)
                co2_s = self._area_co2_map.get(area_id)
                ps = self._area_presence_map.get(area_id)

                if ws or hs or cs or ds or co2_s or ps:
                    area_dict: dict[str, Any] = {"area_id": area_id}
                    if ws:
                        area_dict["window_sensor"] = ws
                    if hs:
                        area_dict["heating_sensor"] = hs
                    if cs:
                        area_dict["cooling_sensor"] = cs
                    if ds:
                        area_dict["dehumidification_sensor"] = ds
                    if co2_s:
                        area_dict["co2_sensor"] = co2_s
                    if ps:
                        area_dict["presence_sensor"] = ps
                    configured_areas.append(area_dict)
                else:
                    configured_areas.append(area_id)
            self._data[CONF_INTERNAL] = {CONF_INTERNAL_AREAS: configured_areas}

            overrides = self._data.get(CONF_OVERRIDES, {})
            self._data[CONF_OVERRIDES] = {
                k: v for k, v in overrides.items() if k in self._selected_areas
            }
            title = self._title if self._title is not None else self.config_entry.title
            return self.async_create_entry(title=title, data=self._data)
