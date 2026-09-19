from __future__ import annotations

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.event import async_track_state_change_event

from ..engine import evaluate_temperature_status, evaluate_humidity_status
from .group_base import ComfortBaseGroupSensor
from .metrics import (
    TemperatureMetricMixin,
    RelativeHumidityMetricMixin,
    AbsoluteHumidityMetricMixin,
    DewPointMetricMixin,
)


class ComfortGroupSensorBase(ComfortBaseGroupSensor):
    """Base class for home/group aggregated sensors."""

    _attr_should_poll = False

    def __init__(
        self,
        hass: HomeAssistant,
        area_slugs: list[str],
        sensor_type: str,
        entry_id: str = "comfort",
        entry_title: str = "Home",
    ) -> None:
        self.hass = hass
        self._area_slugs = area_slugs
        self.sensor_type = sensor_type
        self._entry_id = entry_id
        self._entry_title = entry_title
        self._unsub = None
        self._attr_unique_id = f"{entry_id}_home_{sensor_type}"
        self._attr_translation_key = f"home_{sensor_type}"
        self._attr_suggested_object_id = f"comfort_home_{sensor_type}"
        self.entity_id = f"sensor.comfort_home_{sensor_type}"

    @property
    def native_value(self):
        values = []
        for slug in self._area_slugs:
            entity_id = f"sensor.comfort_{slug}_{self.sensor_type}"
            state = self.hass.states.get(entity_id)
            if state and state.state not in ("unknown", "unavailable"):
                try:
                    values.append(float(state.state))
                except (ValueError, TypeError):
                    pass
        if not values:
            return None
        return round(sum(values) / len(values), 2)

    async def async_added_to_hass(self) -> None:
        entities_to_track = [
            f"sensor.comfort_{slug}_{self.sensor_type}" for slug in self._area_slugs
        ]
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


class ComfortGroupTemperatureSensor(TemperatureMetricMixin, ComfortGroupSensorBase):  # type: ignore[misc]
    """Group aggregated temperature sensor with comfort status and outdoor delta."""

    _attr_icon = "mdi:home-thermometer"

    def __init__(
        self,
        hass: HomeAssistant,
        area_slugs: list[str],
        entry_id: str = "comfort",
        entry_title: str = "Home",
    ) -> None:
        super().__init__(
            hass, area_slugs, "temperature", entry_id=entry_id, entry_title=entry_title
        )

    @property
    def extra_state_attributes(self):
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
        return {}


class ComfortGroupRelativeHumiditySensor(  # type: ignore[misc]
    RelativeHumidityMetricMixin, ComfortGroupSensorBase
):
    """Group aggregated relative humidity sensor with comfort status."""

    def __init__(
        self,
        hass: HomeAssistant,
        area_slugs: list[str],
        entry_id: str = "comfort",
        entry_title: str = "Home",
    ) -> None:
        super().__init__(
            hass,
            area_slugs,
            "relative_humidity",
            entry_id=entry_id,
            entry_title=entry_title,
        )

    @property
    def extra_state_attributes(self):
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


class ComfortGroupAbsoluteHumiditySensor(
    AbsoluteHumidityMetricMixin, ComfortGroupSensorBase
):
    """Group aggregated absolute humidity sensor (DRY reusable metric)."""

    def __init__(
        self,
        hass: HomeAssistant,
        area_slugs: list[str],
        entry_id: str = "comfort",
        entry_title: str = "Home",
    ) -> None:
        super().__init__(
            hass,
            area_slugs,
            "absolute_humidity",
            entry_id=entry_id,
            entry_title=entry_title,
        )


class ComfortGroupDewPointSensor(DewPointMetricMixin, ComfortGroupSensorBase):  # type: ignore[misc]
    """Group aggregated dew point sensor (DRY reusable metric)."""

    def __init__(
        self,
        hass: HomeAssistant,
        area_slugs: list[str],
        entry_id: str = "comfort",
        entry_title: str = "Home",
    ) -> None:
        super().__init__(
            hass, area_slugs, "dew_point", entry_id=entry_id, entry_title=entry_title
        )
