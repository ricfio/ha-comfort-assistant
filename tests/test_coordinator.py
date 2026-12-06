from __future__ import annotations

from datetime import timedelta

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import area_registry as ar
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import async_fire_time_changed

from custom_components.comfort_assistant.const import (
    CONF_AREA_ID,
    CONF_HUMIDITY,
    CONF_MAX_COMFORTABLE,
    CONF_MIN_COMFORTABLE,
    CONF_MOLD_HIGH,
    CONF_MOLD_MEDIUM,
    CONF_OVERRIDES,
    CONF_TEMP,
    CONF_THRESHOLDS,
)
from custom_components.comfort_assistant.coordinator import ComfortDataUpdateCoordinator
from custom_components.comfort_assistant.engine import (
    AreaAlerts,
    EngineState,
    Level,
    MoldRisk,
    ScoreLevel,
)


async def test_coordinator_setup_and_update(
    hass: HomeAssistant, mock_config_entry, mock_area_registry, mock_states
):
    """Test coordinator setup and calculations update with mocked states."""
    mock_states("sensor.living_room_temperature", "21.5")
    mock_states("sensor.living_room_humidity", "50.0")
    mock_states("sensor.bedroom_temperature", "19.0")
    mock_states("sensor.bedroom_humidity", "55.0")
    mock_states("sensor.outdoor_temperature", "21.5")
    mock_states("sensor.outdoor_humidity", "50.0")

    coordinator = ComfortDataUpdateCoordinator(
        hass, {**mock_config_entry.data, **mock_config_entry.options}
    )
    await coordinator.async_setup()

    data = coordinator.data
    assert "living_room" in data
    assert "bedroom" in data

    living = data["living_room"]
    assert living.temperature == 21.5
    assert living.humidity == 50.0
    assert living.temperature_status == "comfortable"
    assert living.humidity_status == "comfortable"
    assert living.humidity_absolute is not None
    assert living.dew_point is not None

    bedroom = data["bedroom"]
    assert bedroom.temperature == 19.0
    assert bedroom.humidity == 55.0
    assert bedroom.temperature_status == "comfortable"
    assert bedroom.humidity_status == "comfortable"


async def test_coordinator_restores_engine_state(
    hass: HomeAssistant, mock_config_entry
):
    """Engine state persisted by the coordinator survives reconstruction."""
    config = {**mock_config_entry.data, **mock_config_entry.options}
    first = ComfortDataUpdateCoordinator(hass, config)
    expected = EngineState(
        mold_exposure=23.5,
        mold_risk=MoldRisk.MEDIUM,
        co2_ema=1250.0,
        smoothed_score=68.25,
        level=ScoreLevel.MODERATE,
        last_evaluated_at=dt_util.utcnow(),
    )
    first._engine_states["living_room"] = expected
    await first._history_store.async_save(
        {
            "measurements": {},
            "engine": {
                "living_room": {
                    "mold_exposure": expected.mold_exposure,
                    "mold_risk": expected.mold_risk.value,
                    "co2_ema": expected.co2_ema,
                    "smoothed_score": expected.smoothed_score,
                    "level": expected.level.value,
                    "last_evaluated_at": expected.last_evaluated_at.isoformat(),
                }
            },
        }
    )

    second = ComfortDataUpdateCoordinator(hass, config)
    await second._async_restore_history()

    assert second._engine_states["living_room"] == expected
    await first._history_store.async_remove()


async def test_coordinator_configured_sensors_win(
    hass: HomeAssistant, mock_config_entry, mock_area_registry, mock_states
):
    """Configured sensors take priority over the area registry."""
    # Sensors assigned to the area in the area registry.
    mock_states(
        "sensor.living_room_assigned_temp", "88.0", {"device_class": "temperature"}
    )
    mock_states("sensor.living_room_assigned_hum", "88.0", {"device_class": "humidity"})
    area_reg = ar.async_get(hass)
    area_reg.async_update(
        "living_room",
        temperature_entity_id="sensor.living_room_assigned_temp",
        humidity_entity_id="sensor.living_room_assigned_hum",
    )
    # Entities with the legacy guess names must not be picked up.
    mock_states("sensor.living_room_temperature", "99.0")
    mock_states("sensor.living_room_humidity", "99.0")
    mock_states("sensor.living_room_configured_temp", "23.5")
    mock_states("sensor.living_room_configured_hum", "45.0")

    config = {**mock_config_entry.data, **mock_config_entry.options}
    config["internal"] = {
        "areas": [
            {
                "area_id": "living_room",
                "temperature_sensor": "sensor.living_room_configured_temp",
                "humidity_sensor": "sensor.living_room_configured_hum",
            }
        ]
    }

    coordinator = ComfortDataUpdateCoordinator(hass, config)
    await coordinator.async_setup()

    living = coordinator.data["living_room"]
    assert living.temperature == 23.5
    assert living.humidity == 45.0


async def test_coordinator_area_registry_sensors(
    hass: HomeAssistant, mock_config_entry, mock_area_registry, mock_states
):
    """Sensors assigned to the area in the area registry are used when none is configured."""
    mock_states(
        "sensor.living_room_assigned_temp", "22.5", {"device_class": "temperature"}
    )
    mock_states("sensor.living_room_assigned_hum", "48.0", {"device_class": "humidity"})
    area_reg = ar.async_get(hass)
    area_reg.async_update(
        "living_room",
        temperature_entity_id="sensor.living_room_assigned_temp",
        humidity_entity_id="sensor.living_room_assigned_hum",
    )

    config = {**mock_config_entry.data, **mock_config_entry.options}
    config["internal"] = {"areas": [{"area_id": "living_room"}]}

    coordinator = ComfortDataUpdateCoordinator(hass, config)
    await coordinator.async_setup()

    living = coordinator.data["living_room"]
    assert living.temperature == 22.5
    assert living.humidity == 48.0


async def test_coordinator_no_fallback_on_entity_name(
    hass: HomeAssistant, mock_config_entry, mock_area_registry, mock_states
):
    """Entities named after the area are not used without configuration."""
    # These states carry the entity ids the old name-based guess used to
    # derive: they must stay unread when nothing is configured.
    mock_states("sensor.living_room_temperature", "21.5")
    mock_states("sensor.living_room_humidity", "50.0")

    config = {**mock_config_entry.data, **mock_config_entry.options}
    config["internal"] = {"areas": [{"area_id": "living_room"}]}

    coordinator = ComfortDataUpdateCoordinator(hass, config)
    await coordinator.async_setup()

    living = coordinator.data["living_room"]
    assert living.temperature_entity_id is None
    assert living.humidity_entity_id is None
    assert living.temperature is None
    assert living.humidity is None
    assert living.temperature_status == "unknown"
    assert living.humidity_status == "unknown"


async def test_coordinator_effective_threshold_resolution(
    hass: HomeAssistant, mock_config_entry
):
    """get_effective_threshold: override, else global threshold, else default."""
    config = {**mock_config_entry.data, **mock_config_entry.options}
    config[CONF_THRESHOLDS] = {CONF_TEMP: {CONF_MIN_COMFORTABLE: 17.0}}
    config[CONF_OVERRIDES] = {
        "living_room": {CONF_TEMP: {CONF_MIN_COMFORTABLE: 20.0}},
        "bedroom": {
            CONF_TEMP: {CONF_MIN_COMFORTABLE: 16.0, CONF_MAX_COMFORTABLE: 30.0}
        },
    }

    coordinator = ComfortDataUpdateCoordinator(hass, config)

    # The override wins over the global threshold.
    assert (
        coordinator.get_effective_threshold(
            "living_room", CONF_TEMP, CONF_MIN_COMFORTABLE
        )
        == 20.0
    )
    # Areas are independent: the living room override does not leak.
    assert (
        coordinator.get_effective_threshold("bedroom", CONF_TEMP, CONF_MIN_COMFORTABLE)
        == 16.0
    )
    assert (
        coordinator.get_effective_threshold("bedroom", CONF_TEMP, CONF_MAX_COMFORTABLE)
        == 30.0
    )
    # The global threshold applies where the area has no override.
    assert (
        coordinator.get_effective_threshold("kitchen", CONF_TEMP, CONF_MIN_COMFORTABLE)
        == 17.0
    )
    # The built-in default applies where neither the area nor the global
    # thresholds define the key.
    assert (
        coordinator.get_effective_threshold("bedroom", CONF_HUMIDITY, CONF_MOLD_HIGH)
        == 75.0
    )


async def test_coordinator_per_area_override_affects_only_its_area(
    hass: HomeAssistant, mock_config_entry, mock_area_registry, mock_states, freezer
):
    """The engine evaluates each area with its own effective thresholds.

    Mold risk comes from the exposure integral (D4): the mold_medium
    override shows through accumulation over time, not instantly like the
    legacy threshold evaluation.
    """
    mock_states("sensor.living_room_temperature", "19.0")
    mock_states("sensor.living_room_humidity", "50.0")
    mock_states("sensor.bedroom_temperature", "19.0")
    mock_states("sensor.bedroom_humidity", "50.0")
    mock_states("sensor.outdoor_temperature", "19.0")
    mock_states("sensor.outdoor_humidity", "50.0")

    config = {**mock_config_entry.data, **mock_config_entry.options}
    config[CONF_OVERRIDES] = {
        "living_room": {
            CONF_TEMP: {CONF_MIN_COMFORTABLE: 20.0},
            CONF_HUMIDITY: {CONF_MOLD_MEDIUM: 45.0},
        }
    }

    coordinator = ComfortDataUpdateCoordinator(hass, config)
    await coordinator.async_setup()

    # Without a listener the coordinator never reschedules its periodic
    # refresh (HA 2025.3: _async_refresh skips _schedule_refresh when
    # _listeners is empty), so ticks would not drive the pipeline.
    @callback
    def _refreshed() -> None:
        pass

    coordinator.async_add_listener(_refreshed)

    living = coordinator.data["living_room"]
    bedroom = coordinator.data["bedroom"]

    # 19.0 is below the area override (20.0) but above the global 18.0.
    assert living.temperature_status == "cold"
    assert bedroom.temperature_status == "comfortable"

    # First evaluation: the integral starts at zero, so RH 50 above the
    # area override (45.0) has accumulated no exposure yet (divergence D4
    # against the legacy instant-threshold mold evaluation).
    assert living.mold_risk == "low"
    assert bedroom.mold_risk == "low"

    # Each tick accumulates 2.5 %*h (excess of 5 RH over 30 min, capped by
    # max_accumulation_dt); after 9 ticks E ≈ 21.3 ≥ 20 → MEDIUM, only in
    # the area with the override: the bedroom (RH 50 < 70 global) stays LOW.
    for _ in range(9):
        freezer.move_to(dt_util.utcnow() + timedelta(minutes=30))
        async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=60))
        await hass.async_block_till_done()

    assert coordinator.data["living_room"].mold_risk == "medium"
    assert coordinator.data["bedroom"].mold_risk == "low"

    await coordinator.async_shutdown()


async def test_coordinator_window_sensor(
    hass: HomeAssistant, mock_config_entry, mock_area_registry, mock_states
):
    """Test coordinator behavior with optional window sensor per area."""
    mock_states("sensor.living_room_temperature", "14.0")
    mock_states("sensor.living_room_humidity", "50.0")
    mock_states("binary_sensor.living_room_window", "on")
    mock_states("sensor.outdoor_temperature", "10.0")
    mock_states("sensor.outdoor_humidity", "50.0")

    config = {**mock_config_entry.data, **mock_config_entry.options}
    config["internal"] = {
        "areas": [
            {
                "area_id": "living_room",
                "temperature_sensor": "sensor.living_room_temperature",
                "humidity_sensor": "sensor.living_room_humidity",
                "window_sensor": "binary_sensor.living_room_window",
            }
        ]
    }

    coordinator = ComfortDataUpdateCoordinator(hass, config)
    await coordinator.async_setup()

    data = coordinator.data
    assert "living_room" in data
    living = data["living_room"]
    assert living.window_open is True
    assert isinstance(living.alerts, AreaAlerts)
    assert living.alerts.temperature == Level.LOW


async def test_area_window_sensor_entity(
    hass: HomeAssistant, mock_config_entry, mock_area_registry, mock_states
):
    """Test ComfortAreaWindowSensor entity values and attributes."""
    mock_states("binary_sensor.living_room_window", "off")
    mock_states("sensor.outdoor_temperature", "20.0")
    mock_states("sensor.outdoor_humidity", "50.0")

    config = {**mock_config_entry.data, **mock_config_entry.options}
    config["internal"] = {
        "areas": [
            {
                "area_id": "living_room",
                "window_sensor": "binary_sensor.living_room_window",
            },
            {CONF_AREA_ID: "bedroom"},
        ]
    }

    coordinator = ComfortDataUpdateCoordinator(hass, config)
    await coordinator.async_setup()

    from custom_components.comfort_assistant.entities import ComfortAreaWindowSensor

    sensor_living = ComfortAreaWindowSensor(
        coordinator, "living_room", "Living Room", "living_room", "comfort"
    )
    assert sensor_living.native_value == "closed"
    assert sensor_living.extra_state_attributes["window_open"] is False
    assert (
        sensor_living.extra_state_attributes["source_entity"]
        == "binary_sensor.living_room_window"
    )

    sensor_bedroom = ComfortAreaWindowSensor(
        coordinator, "bedroom", "Bedroom", "bedroom", "comfort"
    )
    assert sensor_bedroom.native_value == "not_configured"
    assert sensor_bedroom.extra_state_attributes["source_entity"] is None


async def test_area_advice_sensor_entity(
    hass: HomeAssistant, mock_config_entry, mock_area_registry, mock_states
):
    """Test ComfortAreaAdviceSensor entity values and attributes."""
    mock_states("sensor.living_room_temperature", "22.0")
    mock_states("sensor.living_room_humidity", "50.0")
    mock_states("binary_sensor.living_room_window", "off")
    mock_states("sensor.outdoor_temperature", "22.0")
    mock_states("sensor.outdoor_humidity", "50.0")

    config = {**mock_config_entry.data, **mock_config_entry.options}
    config["internal"] = {
        "areas": [
            {
                "area_id": "living_room",
                "temperature_sensor": "sensor.living_room_temperature",
                "humidity_sensor": "sensor.living_room_humidity",
                "window_sensor": "binary_sensor.living_room_window",
            }
        ]
    }

    coordinator = ComfortDataUpdateCoordinator(hass, config)
    await coordinator.async_setup()

    from custom_components.comfort_assistant.entities import ComfortAreaAdviceSensor

    sensor = ComfortAreaAdviceSensor(
        coordinator, "living_room", "Living Room", "living_room", "comfort"
    )
    assert sensor.native_value == "none"
    assert sensor.extra_state_attributes["count"] == 0
    assert sensor.extra_state_attributes["window_advice"] == "ok"
    assert sensor.extra_state_attributes["heating"] == "ok"
    assert sensor.extra_state_attributes["cooling"] == "ok"
    assert sensor.extra_state_attributes["dehumidification"] == "ok"
    assert sensor.extra_state_attributes["ventilation"] == "ok"
    assert sensor.icon == "mdi:check-circle-outline"


async def test_area_heating_cooling_dehumidification_sensor_entities(
    hass: HomeAssistant, mock_config_entry, mock_area_registry, mock_states
):
    """Test ComfortAreaHeatingSensor, ComfortAreaCoolingSensor, and ComfortAreaDehumidificationSensor entity values and attributes."""
    mock_states("binary_sensor.living_room_heating", "on")
    mock_states("binary_sensor.living_room_cooling", "off")
    mock_states("binary_sensor.living_room_dehumidification", "on")
    mock_states("sensor.outdoor_temperature", "20.0")
    mock_states("sensor.outdoor_humidity", "50.0")

    config = {**mock_config_entry.data, **mock_config_entry.options}
    config["internal"] = {
        "areas": [
            {
                "area_id": "living_room",
                "heating_sensor": "binary_sensor.living_room_heating",
                "cooling_sensor": "binary_sensor.living_room_cooling",
                "dehumidification_sensor": "binary_sensor.living_room_dehumidification",
            }
        ]
    }

    coordinator = ComfortDataUpdateCoordinator(hass, config)
    await coordinator.async_setup()

    from custom_components.comfort_assistant.entities import (
        ComfortAreaHeatingSensor,
        ComfortAreaCoolingSensor,
        ComfortAreaDehumidificationSensor,
    )

    sensor_heating = ComfortAreaHeatingSensor(
        coordinator, "living_room", "Living Room", "living_room", "comfort"
    )
    assert sensor_heating.native_value == "on"
    assert sensor_heating.extra_state_attributes["heating_on"] is True
    assert (
        sensor_heating.extra_state_attributes["source_entity"]
        == "binary_sensor.living_room_heating"
    )

    sensor_cooling = ComfortAreaCoolingSensor(
        coordinator, "living_room", "Living Room", "living_room", "comfort"
    )
    assert sensor_cooling.native_value == "off"
    assert sensor_cooling.extra_state_attributes["cooling_on"] is False
    assert (
        sensor_cooling.extra_state_attributes["source_entity"]
        == "binary_sensor.living_room_cooling"
    )

    sensor_dehumidification = ComfortAreaDehumidificationSensor(
        coordinator, "living_room", "Living Room", "living_room", "comfort"
    )
    assert sensor_dehumidification.native_value == "on"
    assert sensor_dehumidification.extra_state_attributes["dehumidification_on"] is True
    assert (
        sensor_dehumidification.extra_state_attributes["source_entity"]
        == "binary_sensor.living_room_dehumidification"
    )


async def test_climate_modes_are_used_for_area_hvac_states(
    hass: HomeAssistant, mock_config_entry, mock_area_registry, mock_states
):
    """Climate states map to the matching heating, cooling, and dry flags."""
    mock_states("climate.living_room_ac", "dry")
    config = {**mock_config_entry.data, **mock_config_entry.options}
    config["internal"] = {
        "areas": [
            {
                "area_id": "living_room",
                "heating_sensor": "climate.living_room_ac",
                "cooling_sensor": "climate.living_room_ac",
                "dehumidification_sensor": "climate.living_room_ac",
            }
        ]
    }

    coordinator = ComfortDataUpdateCoordinator(hass, config)
    await coordinator.async_setup()

    living = coordinator.data["living_room"]
    assert living.heating_on is False
    assert living.cooling_on is False
    assert living.dehumidification_on is True


async def test_climate_hvac_action_takes_precedence_over_selected_mode(
    hass: HomeAssistant, mock_config_entry, mock_area_registry, mock_states
):
    """Climate activity follows hvac_action when the integration exposes it."""
    mock_states(
        "climate.living_room_ac",
        "heat",
        {"hvac_action": "off"},
    )
    config = {**mock_config_entry.data, **mock_config_entry.options}
    config["internal"] = {
        "areas": [
            {
                "area_id": "living_room",
                "heating_sensor": "climate.living_room_ac",
                "cooling_sensor": "climate.living_room_ac",
                "dehumidification_sensor": "climate.living_room_ac",
            }
        ]
    }

    coordinator = ComfortDataUpdateCoordinator(hass, config)
    await coordinator.async_setup()

    living = coordinator.data["living_room"]
    assert living.heating_on is False
    assert living.cooling_on is False
    assert living.dehumidification_on is False


async def test_coordinator_co2_sensor(
    hass: HomeAssistant, mock_config_entry, mock_area_registry, mock_states
):
    """Test coordinator behavior with optional CO2 sensor per area and high CO2 ventilation advice."""
    mock_states("sensor.living_room_co2", "1200.0")
    mock_states("sensor.outdoor_temperature", "20.0")
    mock_states("sensor.outdoor_humidity", "50.0")

    config = {**mock_config_entry.data, **mock_config_entry.options}
    config["internal"] = {
        "areas": [
            {
                "area_id": "living_room",
                "co2_sensor": "sensor.living_room_co2",
            }
        ]
    }

    coordinator = ComfortDataUpdateCoordinator(hass, config)
    await coordinator.async_setup()

    data = coordinator.data
    assert "living_room" in data
    living = data["living_room"]
    assert living.co2_ppm == 1200.0
    assert living.co2_status == "high"
    assert living.alerts.co2 == Level.HIGH
    assert living.advice.ventilation == "ventilate"


async def test_area_co2_sensor_entity(
    hass: HomeAssistant, mock_config_entry, mock_area_registry, mock_states
):
    """Test ComfortAreaCo2Sensor entity values and attributes."""
    mock_states("sensor.living_room_co2", "750.0")
    mock_states("sensor.outdoor_temperature", "20.0")
    mock_states("sensor.outdoor_humidity", "50.0")

    config = {**mock_config_entry.data, **mock_config_entry.options}
    config["internal"] = {
        "areas": [
            {
                "area_id": "living_room",
                "co2_sensor": "sensor.living_room_co2",
            },
            {CONF_AREA_ID: "bedroom"},
        ]
    }

    coordinator = ComfortDataUpdateCoordinator(hass, config)
    await coordinator.async_setup()

    from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
    from homeassistant.const import UnitOfRatio

    from custom_components.comfort_assistant.entities import ComfortAreaCo2Sensor

    sensor_living = ComfortAreaCo2Sensor(
        coordinator, "living_room", "Living Room", "living_room", "comfort"
    )
    assert sensor_living.native_value == 750.0
    assert sensor_living.device_class == SensorDeviceClass.CO2
    assert sensor_living.state_class == SensorStateClass.MEASUREMENT
    assert sensor_living.native_unit_of_measurement == UnitOfRatio.PARTS_PER_MILLION
    assert sensor_living.extra_state_attributes["status"] == "optimal"
    assert sensor_living.extra_state_attributes["color"] == "green"
    assert (
        sensor_living.extra_state_attributes["source_entity"]
        == "sensor.living_room_co2"
    )

    sensor_bedroom = ComfortAreaCo2Sensor(
        coordinator, "bedroom", "Bedroom", "bedroom", "comfort"
    )
    assert sensor_bedroom.native_value == "not_configured"
    assert sensor_bedroom.device_class is None
    assert sensor_bedroom.state_class is None
    assert sensor_bedroom.native_unit_of_measurement is None
    assert sensor_bedroom.extra_state_attributes["source_entity"] is None


async def test_coordinator_presence_sensor(
    hass: HomeAssistant, mock_config_entry, mock_area_registry, mock_states
):
    """Test coordinator behavior with optional presence sensor per area."""
    mock_states("binary_sensor.living_room_presence", "on")
    mock_states("sensor.outdoor_temperature", "20.0")
    mock_states("sensor.outdoor_humidity", "50.0")

    config = {**mock_config_entry.data, **mock_config_entry.options}
    config["internal"] = {
        "areas": [
            {
                "area_id": "living_room",
                "presence_sensor": "binary_sensor.living_room_presence",
            }
        ]
    }

    coordinator = ComfortDataUpdateCoordinator(hass, config)
    await coordinator.async_setup()

    data = coordinator.data
    assert "living_room" in data
    living = data["living_room"]
    assert living.presence_detected is True


async def test_coordinator_presence_sensor_non_binary_state(
    hass: HomeAssistant, mock_config_entry, mock_area_registry, mock_states
):
    """Non-binary states (e.g. 'home') are not counted as presence detected."""
    mock_states("binary_sensor.living_room_presence", "home")
    mock_states("sensor.outdoor_temperature", "20.0")
    mock_states("sensor.outdoor_humidity", "50.0")

    config = {**mock_config_entry.data, **mock_config_entry.options}
    config["internal"] = {
        "areas": [
            {
                "area_id": "living_room",
                "presence_sensor": "binary_sensor.living_room_presence",
            }
        ]
    }

    coordinator = ComfortDataUpdateCoordinator(hass, config)
    await coordinator.async_setup()

    assert coordinator.data["living_room"].presence_detected is False


async def test_area_presence_sensor_entity(
    hass: HomeAssistant, mock_config_entry, mock_area_registry, mock_states
):
    """Test ComfortAreaPresenceSensor entity values and attributes."""
    mock_states("binary_sensor.living_room_presence", "off")
    mock_states("sensor.outdoor_temperature", "20.0")
    mock_states("sensor.outdoor_humidity", "50.0")

    config = {**mock_config_entry.data, **mock_config_entry.options}
    config["internal"] = {
        "areas": [
            {
                "area_id": "living_room",
                "presence_sensor": "binary_sensor.living_room_presence",
            },
            {CONF_AREA_ID: "bedroom"},
        ]
    }

    coordinator = ComfortDataUpdateCoordinator(hass, config)
    await coordinator.async_setup()

    from custom_components.comfort_assistant.entities import ComfortAreaPresenceSensor

    sensor_living = ComfortAreaPresenceSensor(
        coordinator, "living_room", "Living Room", "living_room", "comfort"
    )
    assert sensor_living.native_value == "clear"
    assert sensor_living.extra_state_attributes["presence_detected"] is False
    assert (
        sensor_living.extra_state_attributes["source_entity"]
        == "binary_sensor.living_room_presence"
    )

    sensor_bedroom = ComfortAreaPresenceSensor(
        coordinator, "bedroom", "Bedroom", "bedroom", "comfort"
    )
    assert sensor_bedroom.native_value == "not_configured"
    assert sensor_bedroom.extra_state_attributes["source_entity"] is None


async def test_area_score_sensor_entity(
    hass: HomeAssistant, mock_config_entry, mock_area_registry, mock_states
):
    """Test ComfortAreaScoreSensor entity state, attributes and unavailable handling."""
    mock_states("sensor.living_room_temperature", "21.0")
    mock_states("sensor.living_room_humidity", "50.0")
    mock_states("sensor.outdoor_temperature", "15.0")
    mock_states("sensor.outdoor_humidity", "60.0")

    config = {**mock_config_entry.data, **mock_config_entry.options}
    coordinator = ComfortDataUpdateCoordinator(hass, config)
    await coordinator.async_setup()

    from custom_components.comfort_assistant.entities import ComfortAreaScoreSensor

    sensor = ComfortAreaScoreSensor(
        coordinator, "living_room", "Living Room", "living_room", "comfort"
    )
    assert sensor.native_value is not None
    assert 0 <= sensor.native_value <= 100
    attrs = sensor.extra_state_attributes
    assert "level" in attrs
    assert "score_raw" in attrs
    assert "confidence" in attrs
    # Pillar details are exposed by the dedicated temperature, humidity, and
    # CO2 sensors; the aggregate score keeps only aggregate metadata.
    assert "thermal" not in attrs
    assert "air_quality" not in attrs
    assert "safety" in attrs
    assert "issues" in attrs
    assert "suggested_action" in attrs

    # Test unavailable when coordinator data is None
    coordinator.data = None
    assert sensor.native_value is None
    assert sensor.extra_state_attributes == {}


async def test_coordinator_per_area_outdoor_override(
    hass: HomeAssistant, mock_config_entry, mock_area_registry, mock_states
):
    """Per-area outdoor temperature and humidity sensors override global values for that area."""
    mock_states("sensor.living_room_temperature", "22.0")
    mock_states("sensor.living_room_humidity", "50.0")
    # Global outdoor
    mock_states("sensor.outdoor_temperature", "30.0")
    mock_states("sensor.outdoor_humidity", "80.0")
    # Area-specific override outdoor
    mock_states("sensor.balcony_temperature", "18.0")
    mock_states("sensor.balcony_humidity", "45.0")

    config = {**mock_config_entry.data, **mock_config_entry.options}
    config["internal"] = {
        "areas": [
            {
                "area_id": "living_room",
                "temperature_sensor": "sensor.living_room_temperature",
                "humidity_sensor": "sensor.living_room_humidity",
                "outdoor_temperature_sensor": "sensor.balcony_temperature",
                "outdoor_humidity_sensor": "sensor.balcony_humidity",
            }
        ]
    }

    coordinator = ComfortDataUpdateCoordinator(hass, config)
    await coordinator.async_setup()

    living = coordinator.data["living_room"]
    # Temperature delta = indoor (22.0) - outdoor (18.0 override) = 4.0
    assert living.temperature_delta == 4.0
