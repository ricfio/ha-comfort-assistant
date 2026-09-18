from __future__ import annotations

from homeassistant.components.sensor import SensorEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.util import slugify
import logging


from ..const import DOMAIN


_LOGGER = logging.getLogger(__name__)


class ComfortHomeStatusSensor(SensorEntity):
    _attr_should_poll = False

    def __init__(
        self,
        hass: HomeAssistant,
        area_slugs: list[str],
        thresholds_conf: dict,
        entry_id: str = "comfort",
        entry_title: str = "Home",
    ) -> None:
        self.hass = hass
        self._area_slugs = area_slugs
        self._thresholds = thresholds_conf
        self._entry_id = entry_id
        self._entry_title = entry_title
        self._unsub = None
        self._attr_unique_id = f"{entry_id}_home_status"
        self._attr_translation_key = "home_status"
        self._attr_suggested_object_id = "home_status"
        self._attr_has_entity_name = True
        self.entity_id = "sensor.comfort_home_status"


    @property
    def device_info(self):
        """Return device information for the main Comfort Assistant device."""
        return {
            "identifiers": {(DOMAIN, self._entry_id)},
            "name": f"{self._entry_title} Comfort Assistant",
            "manufacturer": "Comfort Assistant",
            "model": "Group Comfort Engine",
        }

    @property
    def area_id(self) -> str | None:
        return self._area_id

    @property
    def native_value(self):
        return self._evaluate_status()["state"]

    @property
    def extra_state_attributes(self):
        status = self._evaluate_status()
        return {
            "actions": status["actions"],
            "alerts": status["alerts"],
            "areas": status["areas"],
            "message": status["message"],
        }

    @property
    def icon(self):
        return self._evaluate_status()["icon"]

    def _evaluate_status(self) -> dict:
        action_priority = {
            "Verificare": 0,
            "Deumidificare": 1,
            "Riscaldare": 2,
            "Raffrescare": 3,
            "Ventilare": 4,
            "OK": 5,
        }

        room_actions = {}
        rooms_for_action = {
            "Verificare": [],
            "Deumidificare": [],
            "Riscaldare": [],
            "Raffrescare": [],
            "Ventilare": [],
            "OK": [],
        }

        registry = ar.async_get(self.hass)

        all_area_names = []

        for slug in self._area_slugs:
            area_name = slug.replace("_", " ").title()
            for a in registry.async_list_areas():
                if slugify(a.name) == slug:
                    area_name = a.name
                    break
            all_area_names.append(area_name)

            temp_state = self.hass.states.get(f"sensor.comfort_{slug}_temperature")
            hum_state = self.hass.states.get(f"sensor.comfort_{slug}_humidity")
            mold_state = self.hass.states.get(f"sensor.comfort_{slug}_mold_risk")
            temp_status_state = self.hass.states.get(
                f"sensor.comfort_{slug}_temperature_status"
            )
            hum_status_state = self.hass.states.get(
                f"sensor.comfort_{slug}_humidity_status"
            )
            vent_state = self.hass.states.get(
                f"sensor.comfort_{slug}_ventilation_advice"
            )

            actions_in_room = []

            if temp_state and temp_state.state not in ("unknown", "unavailable"):
                if temp_status_state and temp_status_state.state == "cold":
                    actions_in_room.append("Riscaldare")
                elif temp_status_state and temp_status_state.state == "hot":
                    actions_in_room.append("Raffrescare")

            if hum_state and hum_state.state not in ("unknown", "unavailable"):
                if mold_state and mold_state.state in ("medium", "high"):
                    actions_in_room.append("Deumidificare")
                elif hum_status_state and hum_status_state.state == "humid":
                    actions_in_room.append("Deumidificare")

            if (
                temp_state
                and hum_state
                and temp_state.state not in ("unknown", "unavailable")
                and hum_state.state not in ("unknown", "unavailable")
            ):
                if vent_state and vent_state.state == "ventilate":
                    actions_in_room.append("Ventilare")

            if not actions_in_room:
                actions_in_room.append("OK")

            room_actions[area_name] = actions_in_room
            for act in actions_in_room:
                if area_name not in rooms_for_action[act]:
                    rooms_for_action[act].append(area_name)

        valid_actions = [
            act
            for act in ["Deumidificare", "Riscaldare", "Raffrescare", "Ventilare", "OK"]
            if rooms_for_action[act]
        ]
        if not valid_actions:
            primary = "OK"
            actions_list = ["OK"]
        else:
            valid_actions.sort(key=lambda a: action_priority.get(a, 99))
            primary = valid_actions[0]
            actions_list = valid_actions

        involved_rooms = rooms_for_action.get(primary, [])
        room_str = ", ".join(involved_rooms) if involved_rooms else "Casa"

        alert_areas = [
            area_name for area_name, acts in room_actions.items() if acts != ["OK"]
        ]

        if primary == "OK":
            message = "Tutto OK nella norma"
            icon = "mdi:home-check"
        elif primary == "Verificare":
            message = "Verificare sensori o dati mancanti"
            icon = "mdi:alert-circle"
        else:
            message = f"{primary} ({room_str})" if involved_rooms else primary
            if primary == "Riscaldare":
                icon = "mdi:fire"
            elif primary == "Raffrescare":
                icon = "mdi:snowflake"
            elif primary == "Deumidificare":
                icon = "mdi:water-percent"
            elif primary == "Ventilare":
                icon = "mdi:window-open"
            else:
                icon = "mdi:home-assistant"

        return {
            "state": primary,
            "actions": actions_list,
            "alerts": alert_areas,
            "message": message,
            "icon": icon,
            "areas": all_area_names,
        }

    async def async_added_to_hass(self) -> None:
        registry = ar.async_get(self.hass)
        entities_to_track = []
        for slug in self._area_slugs:
            area_obj = None
            for a in registry.async_list_areas():
                if slugify(a.name) == slug:
                    area_obj = a
                    break
            has_temp = bool(area_obj and area_obj.temperature_entity_id)
            has_hum = bool(area_obj and area_obj.humidity_entity_id)

            if has_temp:
                entities_to_track.append(f"sensor.comfort_{slug}_temperature")
                entities_to_track.append(f"sensor.comfort_{slug}_temperature_status")
            if has_hum:
                entities_to_track.append(f"sensor.comfort_{slug}_humidity")
                entities_to_track.append(f"sensor.comfort_{slug}_humidity_status")
                entities_to_track.append(f"sensor.comfort_{slug}_mold_risk")
            if has_temp and has_hum:
                entities_to_track.append(f"sensor.comfort_{slug}_ventilation_advice")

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
