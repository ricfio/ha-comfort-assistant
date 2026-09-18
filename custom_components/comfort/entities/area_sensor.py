from __future__ import annotations

from homeassistant.components.sensor import SensorEntity
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from ..const import DOMAIN
from ..coordinator import ComfortDataUpdateCoordinator
from ..helpers import format_value


class ComfortAreaBaseSensor(
    CoordinatorEntity[ComfortDataUpdateCoordinator], SensorEntity
):
    """Base class for area-level comfort sensors using centralized coordinator."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: ComfortDataUpdateCoordinator,
        area_id: str,
        area_name: str,
        area_slug: str,
        sensor_type: str,
        entry_id: str = "comfort",
    ) -> None:
        super().__init__(coordinator)
        self._area_id = area_id
        self._area_name = area_name
        self._area_slug = area_slug
        self._sensor_type = sensor_type
        self._entry_id = entry_id
        self._attr_translation_key = sensor_type
        self._attr_unique_id = f"{entry_id}_{area_slug}_{sensor_type}"
        self._attr_suggested_object_id = f"{DOMAIN}_{area_slug}_{sensor_type}"
        self.entity_id = f"sensor.{self._attr_suggested_object_id}"

    @property
    def device_info(self):
        """Return device information for the room/area device."""
        return {
            "identifiers": {(DOMAIN, f"{self._entry_id}_{self._area_slug}")},
            "name": f"{self._area_name} Comfort Assistant",
            "manufacturer": "Comfort Assistant",
            "model": "Area Comfort Sensor",
            "via_device": (DOMAIN, self._entry_id),
            "suggested_area": self._area_name,
        }

    @property
    def area_id(self) -> str:
        return self._area_id

    @property
    def area_data(self):
        if not self.coordinator.data:
            return None
        return self.coordinator.data.get(self._area_id)


class ComfortAreaTemperatureSensor(ComfortAreaBaseSensor):
    """Area temperature sensor with delta, status, and color attributes."""

    _attr_device_class = "temperature"
    _attr_native_unit_of_measurement = "°C"

    def __init__(
        self,
        coordinator: ComfortDataUpdateCoordinator,
        area_id: str,
        area_name: str,
        area_slug: str,
        entry_id: str = "comfort",
    ) -> None:
        super().__init__(coordinator, area_id, area_name, area_slug, "temperature", entry_id=entry_id)

    @property
    def native_value(self):
        data = self.area_data
        return data.temperature if data else None

    @property
    def extra_state_attributes(self):
        data = self.area_data
        if not data:
            return {}
        status = data.temperature_status
        color_map = {
            "cold": "blue",
            "comfortable": "green",
            "hot": "red",
            "unknown": "grey",
        }
        hex_color_map = {
            "cold": "#3498db",
            "comfortable": "#2ecc71",
            "hot": "#e74c3c",
            "unknown": "#95a5a6",
        }
        return {
            "delta": format_value(data.temperature_delta, suffix="°C", sign=True),
            "status": status,
            "color": color_map.get(status, "grey"),
            "hex_color": hex_color_map.get(status, "#95a5a6"),
            "source_entity": data.temperature_entity_id,
        }


class ComfortAreaHumiditySensor(ComfortAreaBaseSensor):
    """Area relative humidity sensor with status and color attributes."""

    _attr_device_class = "humidity"
    _attr_native_unit_of_measurement = "%"

    def __init__(
        self,
        coordinator: ComfortDataUpdateCoordinator,
        area_id: str,
        area_name: str,
        area_slug: str,
        entry_id: str = "comfort",
    ) -> None:
        super().__init__(
            coordinator, area_id, area_name, area_slug, "relative_humidity", entry_id=entry_id
        )

    @property
    def native_value(self):
        data = self.area_data
        return data.humidity if data else None

    @property
    def extra_state_attributes(self):
        data = self.area_data
        if not data:
            return {}
        status = data.humidity_status
        color_map = {
            "dry": "amber",
            "comfortable": "green",
            "humid": "blue",
            "unknown": "grey",
        }
        hex_color_map = {
            "dry": "#f39c12",
            "comfortable": "#2ecc71",
            "humid": "#3498db",
            "unknown": "#95a5a6",
        }
        return {
            "status": status,
            "color": color_map.get(status, "grey"),
            "hex_color": hex_color_map.get(status, "#95a5a6"),
            "source_entity": data.humidity_entity_id,
        }


class ComfortAreaAbsoluteHumiditySensor(ComfortAreaBaseSensor):
    """Area absolute humidity diagnostic sensor with delta attribute."""

    _attr_native_unit_of_measurement = "g/m³"
    _attr_icon = "mdi:water-opacity"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(
        self,
        coordinator: ComfortDataUpdateCoordinator,
        area_id: str,
        area_name: str,
        area_slug: str,
        entry_id: str = "comfort",
    ) -> None:
        super().__init__(
            coordinator, area_id, area_name, area_slug, "absolute_humidity", entry_id=entry_id
        )

    @property
    def native_value(self):
        data = self.area_data
        return data.humidity_absolute if data else None

    @property
    def extra_state_attributes(self):
        data = self.area_data
        if not data:
            return {}
        return {
            "delta": format_value(
                data.humidity_absolute_delta, suffix=" g/m³", sign=True
            ),
        }


class ComfortAreaDewPointSensor(ComfortAreaBaseSensor):
    """Area dew point diagnostic sensor."""

    _attr_device_class = "temperature"
    _attr_native_unit_of_measurement = "°C"
    _attr_icon = "mdi:thermometer-water"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(
        self,
        coordinator: ComfortDataUpdateCoordinator,
        area_id: str,
        area_name: str,
        area_slug: str,
        entry_id: str = "comfort",
    ) -> None:
        super().__init__(coordinator, area_id, area_name, area_slug, "dew_point", entry_id=entry_id)

    @property
    def native_value(self):
        data = self.area_data
        return data.dew_point if data else None


class ComfortAreaAlertsSensor(ComfortAreaBaseSensor):
    """Area alerts summary sensor with boolean flag attributes and message state."""

    _attr_icon = "mdi:alert-circle"

    def __init__(
        self,
        coordinator: ComfortDataUpdateCoordinator,
        area_id: str,
        area_name: str,
        area_slug: str,
        entry_id: str = "comfort",
    ) -> None:
        super().__init__(coordinator, area_id, area_name, area_slug, "alerts", entry_id=entry_id)

    @property
    def native_value(self):
        data = self.area_data
        if not data or not data.alerts:
            return "unknown"
        return data.alerts.get("message", "Nessun allarme")

    @property
    def extra_state_attributes(self):
        data = self.area_data
        if not data or not data.alerts:
            return {}
        attrs = dict(data.alerts)
        attrs.pop("message", None)
        return attrs


class ComfortAreaActionsSensor(ComfortAreaBaseSensor):
    """Area actions summary sensor with independent boolean action flags and message."""

    def __init__(
        self,
        coordinator: ComfortDataUpdateCoordinator,
        area_id: str,
        area_name: str,
        area_slug: str,
        entry_id: str = "comfort",
    ) -> None:
        super().__init__(coordinator, area_id, area_name, area_slug, "actions", entry_id=entry_id)

    @property
    def native_value(self):
        data = self.area_data
        return data.status if data else "unknown"

    @property
    def icon(self):
        data = self.area_data
        return data.icon if data else "mdi:head-lightbulb-outline"

    @property
    def extra_state_attributes(self):
        data = self.area_data
        if not data or not data.actions:
            return {}
        attrs = dict(data.actions)
        attrs.pop("message", None)
        return attrs
