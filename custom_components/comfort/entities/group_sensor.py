from __future__ import annotations

from homeassistant.components.sensor import SensorEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.event import async_track_state_change_event

from ..const import DOMAIN
from ..engine import evaluate_temperature_status, evaluate_humidity_status


class ComfortGroupSensor(SensorEntity):
    _attr_should_poll = False
    _attr_has_entity_name = True

    def __init__(
        self,
        hass: HomeAssistant,
        area_slugs: list[str],
        home_sensor_type: str,
        entry_id: str = "comfort",
        entry_title: str = "Home",
    ) -> None:
        self.hass = hass
        self._area_slugs = area_slugs
        self.home_sensor_type = home_sensor_type
        self._entry_id = entry_id
        self._entry_title = entry_title
        self._unsub = None
        self._attr_unique_id = f"{entry_id}_home_{home_sensor_type}"
        self._attr_translation_key = f"home_{home_sensor_type}"
        self._attr_suggested_object_id = f"comfort_home_{home_sensor_type}"
        self.entity_id = f"sensor.comfort_home_{home_sensor_type}"

        if home_sensor_type in ("temperature", "dew_point"):
            self._attr_device_class = "temperature"
            self._attr_native_unit_of_measurement = "°C"
            self._attr_icon = (
                "mdi:home-thermometer"
                if home_sensor_type == "temperature"
                else "mdi:thermometer-water"
            )
            if home_sensor_type == "dew_point":
                self._attr_entity_category = EntityCategory.DIAGNOSTIC
        elif home_sensor_type in ("relative_humidity", "absolute_humidity"):
            if home_sensor_type == "relative_humidity":
                self._attr_device_class = "humidity"
                self._attr_native_unit_of_measurement = "%"
                self._attr_icon = "mdi:water-percent"
            else:
                self._attr_native_unit_of_measurement = "g/m³"
                self._attr_icon = "mdi:water-opacity"
                self._attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def native_value(self):
        if self.home_sensor_type in (
            "temperature",
            "relative_humidity",
            "absolute_humidity",
            "dew_point",
        ):
            values = []
            for slug in self._area_slugs:
                if self.home_sensor_type == "temperature":
                    entity_id = f"sensor.comfort_{slug}_temperature"
                elif self.home_sensor_type == "relative_humidity":
                    entity_id = f"sensor.comfort_{slug}_relative_humidity"
                elif self.home_sensor_type == "absolute_humidity":
                    entity_id = f"sensor.comfort_{slug}_absolute_humidity"
                else:
                    entity_id = f"sensor.comfort_{slug}_dew_point"

                state = self.hass.states.get(entity_id)
                if state and state.state not in ("unknown", "unavailable"):
                    try:
                        values.append(float(state.state))
                    except (ValueError, TypeError):
                        pass
            if not values:
                return None
            return round(sum(values) / len(values), 2)

        return None

    @property
    def device_info(self):
        """Return device information for the main Comfort Assistant device."""
        return {
            "identifiers": {(DOMAIN, self._entry_id)},
            "name": f"Group Sensors",
            "manufacturer": "Comfort Assistant",
            "model": "Group Comfort Engine",
        }


    @property
    def extra_state_attributes(self):
        if self.home_sensor_type == "temperature":
            val = self.native_value
            if val is not None:
                status = evaluate_temperature_status(val)
                color_map = {
                    "cold": "blue",
                    "comfortable": "green",
                    "hot": "red",
                    "unknown": "grey",
                }
                hex_map = {
                    "cold": "#3498db",
                    "comfortable": "#2ecc71",
                    "hot": "#e74c3c",
                    "unknown": "#95a5a6",
                }
                outdoor_state = self.hass.states.get("sensor.comfort_outdoor_temperature")
                outdoor_temperature = None
                if outdoor_state and outdoor_state.state not in ("unknown", "unavailable"):
                    try:
                        outdoor_temperature = float(outdoor_state.state)
                    except (ValueError, TypeError):
                        pass
                return {
                    "status": status,
                    "color": color_map.get(status, "grey"),
                    "hex_color": hex_map.get(status, "#95a5a6"),
                    "outdoor_temperature": outdoor_temperature,
                    "temperature_delta_outdoor": round(val - outdoor_temperature, 2)
                    if outdoor_temperature is not None
                    else None,
                }
        elif self.home_sensor_type == "relative_humidity":
            val = self.native_value
            if val is not None:
                status = evaluate_humidity_status(val)
                color_map = {
                    "dry": "amber",
                    "comfortable": "green",
                    "humid": "blue",
                    "unknown": "grey",
                }
                hex_map = {
                    "dry": "#f39c12",
                    "comfortable": "#2ecc71",
                    "humid": "#3498db",
                    "unknown": "#95a5a6",
                }
                return {
                    "status": status,
                    "color": color_map.get(status, "grey"),
                    "hex_color": hex_map.get(status, "#95a5a6"),
                }
        return {}

    async def async_added_to_hass(self) -> None:
        entities_to_track = []
        for slug in self._area_slugs:
            if self.home_sensor_type == "temperature":
                entities_to_track.append(f"sensor.comfort_{slug}_temperature")
            elif self.home_sensor_type == "relative_humidity":
                entities_to_track.append(f"sensor.comfort_{slug}_relative_humidity")
            elif self.home_sensor_type == "absolute_humidity":
                entities_to_track.append(f"sensor.comfort_{slug}_absolute_humidity")
            elif self.home_sensor_type == "dew_point":
                entities_to_track.append(f"sensor.comfort_{slug}_dew_point")

        self._unsub = async_track_state_change_event(
            self.hass, entities_to_track, self._state_changed
        )
        self.async_write_ha_state()

    async def async_will_remove_from_hass(self) -> None:
        if self._unsub:
            self._unsub()
            self._unsub = None

    @callback
    def _state_changed(self, event) -> None:
        self.async_write_ha_state()
