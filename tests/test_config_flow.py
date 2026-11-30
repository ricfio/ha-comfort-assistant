from __future__ import annotations

from homeassistant import config_entries, data_entry_flow
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.comfort_assistant.const import (
    CONF_AREA_ID,
    CONF_HUMIDITY,
    CONF_HUMIDITY_SENSOR,
    CONF_INTERNAL,
    CONF_INTERNAL_AREAS,
    CONF_MAX_COMFORTABLE,
    CONF_MIN_COMFORTABLE,
    CONF_MOLD_MEDIUM,
    CONF_OVERRIDES,
    CONF_OUTDOOR,
    CONF_OUTDOOR_HUMIDITY_SENSOR,
    CONF_OUTDOOR_TEMPERATURE_SENSOR,
    CONF_OUTDOOR_WEATHER_ENTITY,
    CONF_TEMP,
    CONF_TEMPERATURE_SENSOR,
    CONF_THRESHOLDS,
    CONF_WINDOW_SENSOR,
    DOMAIN,
)


def _schema_default(result, field: str):
    """Return the default value of a form field (vol.UNDEFINED if empty)."""
    for marker in result["data_schema"].schema:
        if marker.schema == field:
            default = marker.default
            return default() if callable(default) else default
    raise AssertionError(f"Field {field} not found in schema")


def _schema_suggested(result, field: str):
    """Return the suggested value of a form field (None if not suggested)."""
    for marker in result["data_schema"].schema:
        if marker.schema == field:
            return (marker.description or {}).get("suggested_value")
    raise AssertionError(f"Field {field} not found in schema")


def _thresholds_input(**overrides) -> dict:
    """Build the thresholds form input as the frontend would submit it."""
    base = {
        "temperature_min_comfortable": 18.0,
        "temperature_max_comfortable": 26.0,
        "temperature_min_critical": 16.0,
        "temperature_max_critical": 28.0,
        "humidity_min_comfortable": 40.0,
        "humidity_max_comfortable": 60.0,
        "humidity_mold_medium": 70.0,
        "humidity_mold_high": 75.0,
        "ventilation_tolerance": 1.5,
        "ventilation_min_humidity": 60.0,
        "window_max_open_duration": 1800,
    }
    base.update(overrides)
    return base


async def test_config_flow_user_with_areas(
    hass: HomeAssistant, enable_custom_integrations, mock_area_registry
):
    """Test the config flow with area selection and per-area sensors."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}
    )
    assert result["type"] == data_entry_flow.FlowResultType.FORM
    assert result["step_id"] == "user"

    areas = [area.id for area in mock_area_registry.async_list_areas()]

    result2 = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            CONF_OUTDOOR_WEATHER_ENTITY: "weather.forecast_home",
            CONF_INTERNAL_AREAS: areas,
        },
    )
    assert result2["type"] == data_entry_flow.FlowResultType.FORM
    assert result2["step_id"] == "area"
    assert result2["description_placeholders"]["area_name"] == "Living Room"

    result3 = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {"window_sensor": "binary_sensor.living_room_window"},
    )
    assert result3["type"] == data_entry_flow.FlowResultType.FORM
    assert result3["step_id"] == "area"
    assert result3["description_placeholders"]["area_name"] == "Bedroom"

    result4 = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {},
    )
    assert result4["type"] == data_entry_flow.FlowResultType.CREATE_ENTRY
    assert result4["title"] == "Home"
    assert result4["data"] == {
        CONF_OUTDOOR: {
            CONF_OUTDOOR_WEATHER_ENTITY: "weather.forecast_home",
            CONF_OUTDOOR_TEMPERATURE_SENSOR: "",
            CONF_OUTDOOR_HUMIDITY_SENSOR: "",
        },
        CONF_INTERNAL: {
            CONF_INTERNAL_AREAS: [
                {
                    CONF_AREA_ID: "living_room",
                    CONF_WINDOW_SENSOR: "binary_sensor.living_room_window",
                },
                {CONF_AREA_ID: "bedroom"},
            ]
        },
    }


async def test_config_flow_without_areas(
    hass: HomeAssistant, enable_custom_integrations, mock_area_registry
):
    """Test the config flow with no areas selected."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}
    )
    result2 = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {CONF_OUTDOOR_WEATHER_ENTITY: "weather.forecast_home"},
    )
    assert result2["type"] == data_entry_flow.FlowResultType.CREATE_ENTRY
    assert result2["data"][CONF_INTERNAL][CONF_INTERNAL_AREAS] == []


async def test_config_flow_area_temperature_humidity_sensors(
    hass: HomeAssistant, enable_custom_integrations, mock_area_registry
):
    """Test the per-area temperature and humidity sensors in the area step."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}
    )
    result2 = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            CONF_OUTDOOR_WEATHER_ENTITY: "weather.forecast_home",
            CONF_INTERNAL_AREAS: ["living_room"],
        },
    )
    assert result2["step_id"] == "area"

    result3 = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            CONF_TEMPERATURE_SENSOR: "sensor.living_room_climate_temp",
            CONF_HUMIDITY_SENSOR: "sensor.living_room_climate_hum",
            CONF_WINDOW_SENSOR: "binary_sensor.living_room_window",
        },
    )
    assert result3["type"] == data_entry_flow.FlowResultType.CREATE_ENTRY
    assert result3["data"][CONF_INTERNAL][CONF_INTERNAL_AREAS] == [
        {
            CONF_AREA_ID: "living_room",
            CONF_TEMPERATURE_SENSOR: "sensor.living_room_climate_temp",
            CONF_HUMIDITY_SENSOR: "sensor.living_room_climate_hum",
            CONF_WINDOW_SENSOR: "binary_sensor.living_room_window",
        }
    ]


async def test_config_flow_area_prefills_detected_sensors(
    hass: HomeAssistant, enable_custom_integrations, mock_area_registry
):
    """The area step proposes the sensors detected from the area."""
    entity_reg = er.async_get(hass)
    temp = entity_reg.async_get_or_create(
        "sensor",
        "test",
        "lr_temp",
        original_device_class="temperature",
        suggested_object_id="living_room_detected_temperature",
    )
    entity_reg.async_update_entity(temp.entity_id, area_id="living_room")
    window = entity_reg.async_get_or_create(
        "binary_sensor",
        "test",
        "lr_window",
        original_device_class="window",
        suggested_object_id="living_room_detected_window",
    )
    entity_reg.async_update_entity(window.entity_id, area_id="living_room")

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}
    )
    result2 = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            CONF_OUTDOOR_WEATHER_ENTITY: "weather.forecast_home",
            CONF_INTERNAL_AREAS: ["living_room", "bedroom"],
        },
    )
    assert result2["type"] == data_entry_flow.FlowResultType.FORM
    assert result2["step_id"] == "area"
    assert (
        _schema_suggested(result2, CONF_TEMPERATURE_SENSOR)
        == "sensor.living_room_detected_temperature"
    )
    assert (
        _schema_suggested(result2, CONF_WINDOW_SENSOR)
        == "binary_sensor.living_room_detected_window"
    )
    assert _schema_suggested(result2, CONF_HUMIDITY_SENSOR) is None

    # Submitting the proposal persists it (as the frontend would).
    result3 = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            CONF_TEMPERATURE_SENSOR: "sensor.living_room_detected_temperature",
            CONF_WINDOW_SENSOR: "binary_sensor.living_room_detected_window",
        },
    )
    assert result3["type"] == data_entry_flow.FlowResultType.FORM
    assert result3["step_id"] == "area"
    # Bedroom has no detected sensors: the fields start empty.
    assert _schema_suggested(result3, CONF_TEMPERATURE_SENSOR) is None
    assert _schema_suggested(result3, CONF_HUMIDITY_SENSOR) is None
    assert _schema_suggested(result3, CONF_WINDOW_SENSOR) is None

    result4 = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result4["type"] == data_entry_flow.FlowResultType.CREATE_ENTRY
    assert result4["data"][CONF_INTERNAL][CONF_INTERNAL_AREAS] == [
        {
            CONF_AREA_ID: "living_room",
            CONF_TEMPERATURE_SENSOR: "sensor.living_room_detected_temperature",
            CONF_WINDOW_SENSOR: "binary_sensor.living_room_detected_window",
        },
        {CONF_AREA_ID: "bedroom"},
    ]


async def test_reconfigure_configured_sensor_wins_over_detected(
    hass: HomeAssistant, enable_custom_integrations, mock_area_registry
):
    """A configured sensor is prefilled even when detection proposes another one."""
    entity_reg = er.async_get(hass)
    detected = entity_reg.async_get_or_create(
        "sensor",
        "test",
        "lr_temp",
        original_device_class="temperature",
        suggested_object_id="living_room_detected_temperature",
    )
    entity_reg.async_update_entity(detected.entity_id, area_id="living_room")

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Home",
        data={
            CONF_OUTDOOR: {CONF_OUTDOOR_WEATHER_ENTITY: "weather.forecast_home"},
            CONF_INTERNAL: {
                CONF_INTERNAL_AREAS: [
                    {
                        CONF_AREA_ID: "living_room",
                        CONF_TEMPERATURE_SENSOR: "sensor.living_room_configured_temp",
                    }
                ]
            },
        },
        unique_id="comfort_assistant_reconfigure_prefill",
    )
    entry.add_to_hass(hass)

    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={
            "source": config_entries.SOURCE_RECONFIGURE,
            "entry_id": entry.entry_id,
        },
    )
    result2 = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            CONF_OUTDOOR_WEATHER_ENTITY: "weather.forecast_home",
            CONF_INTERNAL_AREAS: ["living_room"],
        },
    )
    assert result2["step_id"] == "area"
    assert (
        _schema_suggested(result2, CONF_TEMPERATURE_SENSOR)
        == "sensor.living_room_configured_temp"
    )


async def test_config_flow_single_instance_allowed(
    hass: HomeAssistant, enable_custom_integrations
):
    """Test only a single config entry is allowed."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Home",
        data={
            CONF_OUTDOOR: {CONF_OUTDOOR_WEATHER_ENTITY: "weather.forecast_home"},
            CONF_INTERNAL: {CONF_INTERNAL_AREAS: []},
        },
        unique_id="comfort_assistant_existing",
    )
    entry.add_to_hass(hass)

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}
    )
    assert result["type"] == data_entry_flow.FlowResultType.ABORT
    assert result["reason"] == "single_instance_allowed"


async def test_area_selectors_exclude_comfort_entities(
    hass: HomeAssistant, enable_custom_integrations, mock_area_registry
):
    """The entity selectors exclude the sensors of this integration."""
    entity_reg = er.async_get(hass)
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Home",
        data={
            CONF_OUTDOOR: {CONF_OUTDOOR_WEATHER_ENTITY: "weather.forecast_home"},
            CONF_INTERNAL: {
                CONF_INTERNAL_AREAS: [
                    {
                        CONF_AREA_ID: "living_room",
                        CONF_HUMIDITY_SENSOR: "sensor.living_room_humidity",
                    }
                ]
            },
        },
        unique_id="comfort_assistant_exclude_test",
    )
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    comfort_sensor = entity_reg.async_get("sensor.comfort_living_room_humidity")
    assert comfort_sensor is not None

    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={
            "source": config_entries.SOURCE_RECONFIGURE,
            "entry_id": entry.entry_id,
        },
    )
    schema = result["data_schema"].schema
    # The outdoor temperature selector must not propose the comfort sensors.
    temp_selector = None
    for marker in schema:
        if marker.schema == CONF_OUTDOOR_TEMPERATURE_SENSOR:
            temp_selector = schema[marker]
    assert temp_selector is not None
    assert (
        "sensor.comfort_living_room_humidity"
        in (temp_selector.config["exclude_entities"])
    )


async def test_area_selectors_exclude_other_areas(
    hass: HomeAssistant, enable_custom_integrations, mock_area_registry
):
    """The area entity selectors exclude sensors belonging to other areas."""
    entity_reg = er.async_get(hass)
    bedroom_sensor = entity_reg.async_get_or_create(
        "sensor",
        "test",
        "bedroom_temp",
        original_device_class="temperature",
        suggested_object_id="bedroom_temperature",
    )
    entity_reg.async_update_entity(bedroom_sensor.entity_id, area_id="bedroom")

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}
    )
    result2 = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            CONF_OUTDOOR_WEATHER_ENTITY: "weather.forecast_home",
            CONF_INTERNAL_AREAS: ["living_room"],
        },
    )
    assert result2["step_id"] == "area"
    assert result2["description_placeholders"]["area_name"] == "Living Room"

    temp_selector = None
    for marker in result2["data_schema"].schema:
        if marker.schema == CONF_TEMPERATURE_SENSOR:
            temp_selector = result2["data_schema"].schema[marker]
            break
    assert temp_selector is not None
    assert bedroom_sensor.entity_id in temp_selector.config["exclude_entities"]

    outdoor_temp_selector = None
    for marker in result2["data_schema"].schema:
        if marker.schema == CONF_OUTDOOR_TEMPERATURE_SENSOR:
            outdoor_temp_selector = result2["data_schema"].schema[marker]
            break
    assert outdoor_temp_selector is not None
    assert (
        bedroom_sensor.entity_id not in outdoor_temp_selector.config["exclude_entities"]
    )


async def test_reconfigure_flow(
    hass: HomeAssistant, enable_custom_integrations, mock_area_registry
):
    """Test the reconfigure step updates the structural configuration."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Home",
        data={
            CONF_OUTDOOR: {CONF_OUTDOOR_WEATHER_ENTITY: "weather.forecast_home"},
            CONF_INTERNAL: {
                CONF_INTERNAL_AREAS: [
                    {
                        CONF_AREA_ID: "living_room",
                        CONF_WINDOW_SENSOR: "binary_sensor.living_room_window",
                    }
                ]
            },
            # Legacy settings stored in data must survive reconfiguration.
            CONF_THRESHOLDS: {"temperature": {"min_comfortable": 17.0}},
        },
        options={
            CONF_OVERRIDES: {"living_room": {CONF_TEMP: {CONF_MIN_COMFORTABLE: 19.0}}}
        },
        unique_id="comfort_assistant_reconfigure_test",
    )
    entry.add_to_hass(hass)

    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={
            "source": config_entries.SOURCE_RECONFIGURE,
            "entry_id": entry.entry_id,
        },
    )
    assert result["type"] == data_entry_flow.FlowResultType.FORM
    assert result["step_id"] == "user"

    result2 = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            CONF_OUTDOOR_WEATHER_ENTITY: "weather.forecast_home",
            CONF_INTERNAL_AREAS: ["living_room", "bedroom"],
        },
    )
    assert result2["step_id"] == "area"
    # Existing sensors are pre-filled (as suggestions).
    assert (
        _schema_suggested(result2, "window_sensor")
        == "binary_sensor.living_room_window"
    )

    result3 = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            CONF_WINDOW_SENSOR: "binary_sensor.living_room_window",
            "co2_sensor": "sensor.living_room_co2",
        },
    )
    assert result3["step_id"] == "area"

    result4 = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result4["type"] == data_entry_flow.FlowResultType.ABORT
    assert result4["reason"] == "reconfigure_successful"
    # Let the entry reload triggered by the reconfiguration finish.
    await hass.async_block_till_done()

    assert entry.title == "Home"
    areas = entry.data[CONF_INTERNAL][CONF_INTERNAL_AREAS]
    assert [area[CONF_AREA_ID] for area in areas] == ["living_room", "bedroom"]
    assert areas[0] == {
        CONF_AREA_ID: "living_room",
        CONF_WINDOW_SENSOR: "binary_sensor.living_room_window",
        "co2_sensor": "sensor.living_room_co2",
    }
    assert areas[1] == {CONF_AREA_ID: "bedroom"}
    # Settings (legacy data keys and options) are untouched.
    assert entry.data[CONF_THRESHOLDS]["temperature"]["min_comfortable"] == 17.0
    assert (
        entry.options[CONF_OVERRIDES]["living_room"][CONF_TEMP][CONF_MIN_COMFORTABLE]
        == 19.0
    )


async def test_options_flow_thresholds_without_areas(
    hass: HomeAssistant, enable_custom_integrations
):
    """Test the options flow saves thresholds and skips overrides without areas."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Home",
        data={
            CONF_OUTDOOR: {CONF_OUTDOOR_WEATHER_ENTITY: "weather.forecast_home"},
            CONF_INTERNAL: {CONF_INTERNAL_AREAS: []},
        },
        options={},
        unique_id="comfort_assistant_options_no_areas",
    )
    entry.add_to_hass(hass)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] == data_entry_flow.FlowResultType.FORM
    assert result["step_id"] == "init"

    result2 = await hass.config_entries.options.async_configure(
        result["flow_id"],
        user_input=_thresholds_input(
            temperature_min_comfortable=17.5,
            window_max_open_duration=900,
        ),
    )
    assert result2["type"] == data_entry_flow.FlowResultType.CREATE_ENTRY

    thresholds = entry.options[CONF_THRESHOLDS]
    assert thresholds["temperature"]["min_comfortable"] == 17.5
    assert thresholds["window"]["max_open_duration"] == 900
    assert entry.options[CONF_OVERRIDES] == {}
    # Structural data is untouched.
    assert CONF_THRESHOLDS not in entry.data


async def test_options_flow_overrides(
    hass: HomeAssistant, enable_custom_integrations, mock_area_registry
):
    """Test per-area overrides: prefill, edit and order preservation."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Home",
        data={
            CONF_OUTDOOR: {CONF_OUTDOOR_WEATHER_ENTITY: "weather.forecast_home"},
            CONF_INTERNAL: {
                CONF_INTERNAL_AREAS: [
                    {CONF_AREA_ID: "living_room"},
                    {CONF_AREA_ID: "bedroom"},
                ]
            },
        },
        options={
            CONF_THRESHOLDS: {},
            CONF_OVERRIDES: {"bedroom": {CONF_TEMP: {CONF_MIN_COMFORTABLE: 20.0}}},
        },
        unique_id="comfort_assistant_options_overrides",
    )
    entry.add_to_hass(hass)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["step_id"] == "init"

    result2 = await hass.config_entries.options.async_configure(
        result["flow_id"], user_input=_thresholds_input()
    )
    assert result2["type"] == data_entry_flow.FlowResultType.FORM
    assert result2["step_id"] == "overrides"
    # Areas with existing overrides are pre-selected.
    assert _schema_default(result2, "areas") == ["bedroom"]

    result3 = await hass.config_entries.options.async_configure(
        result["flow_id"], user_input={"areas": ["living_room", "bedroom"]}
    )
    assert result3["step_id"] == "area"
    assert result3["description_placeholders"]["area_name"] == "Living Room"
    # No existing override: fields start empty.
    assert _schema_suggested(result3, "temperature_min_comfortable") is None

    result4 = await hass.config_entries.options.async_configure(
        result["flow_id"],
        user_input={"temperature_min_comfortable": 19.0},
    )
    assert result4["step_id"] == "area"
    assert result4["description_placeholders"]["area_name"] == "Bedroom"
    # Existing override values are pre-filled (as suggestions), not lost.
    assert _schema_suggested(result4, "temperature_min_comfortable") == 20.0

    result5 = await hass.config_entries.options.async_configure(
        result["flow_id"],
        user_input={
            "temperature_min_comfortable": 20.0,
            "temperature_max_comfortable": 27.5,
            "humidity_min_comfortable": 42.0,
        },
    )
    assert result5["type"] == data_entry_flow.FlowResultType.CREATE_ENTRY

    overrides = entry.options[CONF_OVERRIDES]
    assert list(overrides) == ["living_room", "bedroom"]
    assert overrides["living_room"] == {CONF_TEMP: {CONF_MIN_COMFORTABLE: 19.0}}
    assert overrides["bedroom"] == {
        CONF_TEMP: {CONF_MIN_COMFORTABLE: 20.0, CONF_MAX_COMFORTABLE: 27.5},
        CONF_HUMIDITY: {CONF_MIN_COMFORTABLE: 42.0},
    }


async def test_options_flow_override_deselected_dropped(
    hass: HomeAssistant, enable_custom_integrations, mock_area_registry
):
    """Test that deselecting an area drops its override, keeping the others."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Home",
        data={
            CONF_OUTDOOR: {CONF_OUTDOOR_WEATHER_ENTITY: "weather.forecast_home"},
            CONF_INTERNAL: {
                CONF_INTERNAL_AREAS: [
                    {CONF_AREA_ID: "living_room"},
                    {CONF_AREA_ID: "bedroom"},
                ]
            },
        },
        options={
            CONF_THRESHOLDS: {},
            CONF_OVERRIDES: {
                "living_room": {CONF_TEMP: {CONF_MIN_COMFORTABLE: 19.0}},
                "bedroom": {CONF_TEMP: {CONF_MIN_COMFORTABLE: 20.0}},
            },
        },
        unique_id="comfort_assistant_options_deselect",
    )
    entry.add_to_hass(hass)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    result2 = await hass.config_entries.options.async_configure(
        result["flow_id"], user_input=_thresholds_input()
    )
    assert result2["step_id"] == "overrides"
    assert _schema_default(result2, "areas") == ["living_room", "bedroom"]

    # Deselect bedroom: only living_room keeps an override.
    result3 = await hass.config_entries.options.async_configure(
        result["flow_id"], user_input={"areas": ["living_room"]}
    )
    assert result3["step_id"] == "area"
    assert _schema_suggested(result3, "temperature_min_comfortable") == 19.0

    result4 = await hass.config_entries.options.async_configure(
        result["flow_id"],
        user_input={"temperature_min_comfortable": 19.5},
    )
    assert result4["type"] == data_entry_flow.FlowResultType.CREATE_ENTRY

    assert entry.options[CONF_OVERRIDES] == {
        "living_room": {CONF_TEMP: {CONF_MIN_COMFORTABLE: 19.5}}
    }


async def test_options_flow_preserves_untouched_overrides(
    hass: HomeAssistant, enable_custom_integrations, mock_area_registry
):
    """Regression test for the override wipe: clicking through without edits keeps them.

    The old options flow had `if k in []` in its no-areas branch, silently
    dropping every per-area override on save. The redesigned flow must keep
    them unless the user explicitly deselects the area or clears the values.
    """
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Home",
        data={
            CONF_OUTDOOR: {CONF_OUTDOOR_WEATHER_ENTITY: "weather.forecast_home"},
            CONF_INTERNAL: {
                CONF_INTERNAL_AREAS: [
                    {CONF_AREA_ID: "living_room"},
                    {CONF_AREA_ID: "bedroom"},
                ]
            },
        },
        options={
            CONF_THRESHOLDS: {},
            CONF_OVERRIDES: {
                "living_room": {CONF_TEMP: {CONF_MIN_COMFORTABLE: 19.0}},
                "bedroom": {CONF_HUMIDITY: {CONF_MAX_COMFORTABLE: 65.0}},
            },
        },
        unique_id="comfort_assistant_options_untouched",
    )
    entry.add_to_hass(hass)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    # Submit the global thresholds unchanged.
    result2 = await hass.config_entries.options.async_configure(
        result["flow_id"], user_input=_thresholds_input()
    )
    assert result2["step_id"] == "overrides"
    # Areas with existing overrides are pre-selected...
    assert _schema_default(result2, CONF_INTERNAL_AREAS) == [
        "living_room",
        "bedroom",
    ]
    # ...and the user keeps them.
    result3 = await hass.config_entries.options.async_configure(
        result["flow_id"],
        user_input={CONF_INTERNAL_AREAS: ["living_room", "bedroom"]},
    )
    assert result3["step_id"] == "area"
    assert _schema_suggested(result3, "temperature_min_comfortable") == 19.0

    # The forms are submitted with their pre-filled values, unchanged.
    result4 = await hass.config_entries.options.async_configure(
        result["flow_id"], user_input={"temperature_min_comfortable": 19.0}
    )
    assert result4["step_id"] == "area"
    assert _schema_suggested(result4, "humidity_max_comfortable") == 65.0

    result5 = await hass.config_entries.options.async_configure(
        result["flow_id"], user_input={"humidity_max_comfortable": 65.0}
    )
    assert result5["type"] == data_entry_flow.FlowResultType.CREATE_ENTRY

    assert entry.options[CONF_OVERRIDES] == {
        "living_room": {CONF_TEMP: {CONF_MIN_COMFORTABLE: 19.0}},
        "bedroom": {CONF_HUMIDITY: {CONF_MAX_COMFORTABLE: 65.0}},
    }


async def test_options_flow_override_deselect_all(
    hass: HomeAssistant, enable_custom_integrations, mock_area_registry
):
    """Deselecting every area explicitly drops all the overrides."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Home",
        data={
            CONF_OUTDOOR: {CONF_OUTDOOR_WEATHER_ENTITY: "weather.forecast_home"},
            CONF_INTERNAL: {
                CONF_INTERNAL_AREAS: [
                    {CONF_AREA_ID: "living_room"},
                    {CONF_AREA_ID: "bedroom"},
                ]
            },
        },
        options={
            CONF_THRESHOLDS: {},
            CONF_OVERRIDES: {
                "living_room": {CONF_TEMP: {CONF_MIN_COMFORTABLE: 19.0}},
                "bedroom": {CONF_TEMP: {CONF_MIN_COMFORTABLE: 20.0}},
            },
        },
        unique_id="comfort_assistant_options_deselect_all",
    )
    entry.add_to_hass(hass)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    result2 = await hass.config_entries.options.async_configure(
        result["flow_id"], user_input=_thresholds_input()
    )
    assert result2["step_id"] == "overrides"

    # The user deselects both areas: no per-area form is shown.
    result3 = await hass.config_entries.options.async_configure(
        result["flow_id"], user_input={CONF_INTERNAL_AREAS: []}
    )
    assert result3["type"] == data_entry_flow.FlowResultType.CREATE_ENTRY
    assert entry.options[CONF_OVERRIDES] == {}


async def test_options_flow_without_areas_wipes_stale_overrides(
    hass: HomeAssistant, enable_custom_integrations
):
    """Overrides without configured areas are dropped on save (decided behaviour).

    An entry without areas has no use for per-area overrides: saving the
    options wipes them instead of keeping invisible state around.
    """
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Home",
        data={
            CONF_OUTDOOR: {CONF_OUTDOOR_WEATHER_ENTITY: "weather.forecast_home"},
            CONF_INTERNAL: {CONF_INTERNAL_AREAS: []},
        },
        options={
            CONF_THRESHOLDS: {},
            # Stale: the area was removed from the structure earlier.
            CONF_OVERRIDES: {"living_room": {CONF_TEMP: {CONF_MIN_COMFORTABLE: 19.0}}},
        },
        unique_id="comfort_assistant_options_no_areas_stale",
    )
    entry.add_to_hass(hass)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    result2 = await hass.config_entries.options.async_configure(
        result["flow_id"], user_input=_thresholds_input()
    )
    # Without configured areas there is no overrides step at all.
    assert result2["type"] == data_entry_flow.FlowResultType.CREATE_ENTRY
    assert entry.options[CONF_OVERRIDES] == {}


async def test_options_flow_drops_overrides_for_removed_areas(
    hass: HomeAssistant, enable_custom_integrations, mock_area_registry
):
    """Overrides of areas no longer in the structure are dropped on save."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Home",
        data={
            CONF_OUTDOOR: {CONF_OUTDOOR_WEATHER_ENTITY: "weather.forecast_home"},
            # Bedroom was removed from the structure via reconfigure.
            CONF_INTERNAL: {CONF_INTERNAL_AREAS: [{CONF_AREA_ID: "living_room"}]},
        },
        options={
            CONF_THRESHOLDS: {},
            CONF_OVERRIDES: {
                "living_room": {CONF_TEMP: {CONF_MIN_COMFORTABLE: 19.0}},
                "bedroom": {CONF_HUMIDITY: {CONF_MAX_COMFORTABLE: 65.0}},
            },
        },
        unique_id="comfort_assistant_options_removed_area",
    )
    entry.add_to_hass(hass)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    result2 = await hass.config_entries.options.async_configure(
        result["flow_id"], user_input=_thresholds_input()
    )
    assert result2["step_id"] == "overrides"
    # Only the configured area is offered and pre-selected.
    assert _schema_default(result2, CONF_INTERNAL_AREAS) == ["living_room"]

    result3 = await hass.config_entries.options.async_configure(
        result["flow_id"], user_input={CONF_INTERNAL_AREAS: ["living_room"]}
    )
    assert result3["step_id"] == "area"
    assert _schema_suggested(result3, "temperature_min_comfortable") == 19.0

    result4 = await hass.config_entries.options.async_configure(
        result["flow_id"], user_input={"temperature_min_comfortable": 19.0}
    )
    assert result4["type"] == data_entry_flow.FlowResultType.CREATE_ENTRY

    # The stale bedroom override is cleaned up; living_room survives.
    assert entry.options[CONF_OVERRIDES] == {
        "living_room": {CONF_TEMP: {CONF_MIN_COMFORTABLE: 19.0}}
    }


async def test_reconfigure_proposes_detected_sensors_for_area_without_keys(
    hass: HomeAssistant, enable_custom_integrations, mock_area_registry
):
    """An existing area without configured sensors gets the detected proposal."""
    entity_reg = er.async_get(hass)
    temp = entity_reg.async_get_or_create(
        "sensor",
        "test",
        "lr_temp",
        original_device_class="temperature",
        suggested_object_id="living_room_detected_temperature",
    )
    entity_reg.async_update_entity(temp.entity_id, area_id="living_room")
    humidity = entity_reg.async_get_or_create(
        "sensor",
        "test",
        "lr_hum",
        original_device_class="humidity",
        suggested_object_id="living_room_detected_humidity",
    )
    entity_reg.async_update_entity(humidity.entity_id, area_id="living_room")

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Home",
        data={
            CONF_OUTDOOR: {CONF_OUTDOOR_WEATHER_ENTITY: "weather.forecast_home"},
            CONF_INTERNAL: {CONF_INTERNAL_AREAS: [{CONF_AREA_ID: "living_room"}]},
        },
        unique_id="comfort_assistant_reconfigure_detection",
    )
    entry.add_to_hass(hass)

    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={
            "source": config_entries.SOURCE_RECONFIGURE,
            "entry_id": entry.entry_id,
        },
    )
    result2 = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            CONF_OUTDOOR_WEATHER_ENTITY: "weather.forecast_home",
            CONF_INTERNAL_AREAS: ["living_room"],
        },
    )
    assert result2["step_id"] == "area"
    # The area has no configured sensors: the detected ones are proposed.
    assert (
        _schema_suggested(result2, CONF_TEMPERATURE_SENSOR)
        == "sensor.living_room_detected_temperature"
    )
    assert (
        _schema_suggested(result2, CONF_HUMIDITY_SENSOR)
        == "sensor.living_room_detected_humidity"
    )

    result3 = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            CONF_TEMPERATURE_SENSOR: "sensor.living_room_detected_temperature",
            CONF_HUMIDITY_SENSOR: "sensor.living_room_detected_humidity",
        },
    )
    assert result3["type"] == data_entry_flow.FlowResultType.ABORT
    assert result3["reason"] == "reconfigure_successful"
    await hass.async_block_till_done()

    assert entry.data[CONF_INTERNAL][CONF_INTERNAL_AREAS] == [
        {
            CONF_AREA_ID: "living_room",
            CONF_TEMPERATURE_SENSOR: "sensor.living_room_detected_temperature",
            CONF_HUMIDITY_SENSOR: "sensor.living_room_detected_humidity",
        }
    ]


async def test_options_flow_legacy_data_fallback(
    hass: HomeAssistant, enable_custom_integrations, mock_area_registry
):
    """Test that thresholds/overrides stored in data are not lost."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Home",
        data={
            CONF_OUTDOOR: {CONF_OUTDOOR_WEATHER_ENTITY: "weather.forecast_home"},
            CONF_INTERNAL: {CONF_INTERNAL_AREAS: [{CONF_AREA_ID: "living_room"}]},
            CONF_THRESHOLDS: {"temperature": {"min_comfortable": 17.0}},
            CONF_OVERRIDES: {"living_room": {CONF_TEMP: {CONF_MIN_COMFORTABLE: 21.0}}},
        },
        options={},
        unique_id="comfort_assistant_options_legacy",
    )
    entry.add_to_hass(hass)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    # Thresholds stored in data are pre-filled.
    assert _schema_default(result, "temperature_min_comfortable") == 17.0

    result2 = await hass.config_entries.options.async_configure(
        result["flow_id"],
        user_input=_thresholds_input(temperature_min_comfortable=17.0),
    )
    assert result2["step_id"] == "overrides"
    assert _schema_default(result2, "areas") == ["living_room"]

    result3 = await hass.config_entries.options.async_configure(
        result["flow_id"], user_input={"areas": ["living_room"]}
    )
    assert result3["step_id"] == "area"
    assert _schema_suggested(result3, "temperature_min_comfortable") == 21.0

    result4 = await hass.config_entries.options.async_configure(
        result["flow_id"], user_input={"temperature_min_comfortable": 21.0}
    )
    assert result4["type"] == data_entry_flow.FlowResultType.CREATE_ENTRY

    # Settings are promoted from data to options without value loss.
    assert entry.options[CONF_THRESHOLDS]["temperature"]["min_comfortable"] == 17.0
    assert entry.options[CONF_OVERRIDES] == {
        "living_room": {CONF_TEMP: {CONF_MIN_COMFORTABLE: 21.0}}
    }


async def test_options_flow_preserves_number_set_mold_override(
    hass: HomeAssistant, enable_custom_integrations, mock_area_registry
):
    """A mold override set through a number entity survives saving the options.

    The per-area number entities write CONF_OVERRIDES keys the options
    area form must pre-fill: with only the four comfort fields the form
    silently dropped a number-set mold override on save.
    """
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Home",
        data={
            CONF_OUTDOOR: {CONF_OUTDOOR_WEATHER_ENTITY: "weather.forecast_home"},
            CONF_INTERNAL: {CONF_INTERNAL_AREAS: [{CONF_AREA_ID: "living_room"}]},
        },
        options={
            CONF_THRESHOLDS: {},
            # As written by the per-area mold number entity.
            CONF_OVERRIDES: {"living_room": {CONF_HUMIDITY: {CONF_MOLD_MEDIUM: 80.0}}},
        },
        unique_id="comfort_assistant_options_number_mold",
    )
    entry.add_to_hass(hass)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    result2 = await hass.config_entries.options.async_configure(
        result["flow_id"], user_input=_thresholds_input()
    )
    assert result2["step_id"] == "overrides"
    assert _schema_default(result2, CONF_INTERNAL_AREAS) == ["living_room"]

    result3 = await hass.config_entries.options.async_configure(
        result["flow_id"], user_input={CONF_INTERNAL_AREAS: ["living_room"]}
    )
    assert result3["step_id"] == "area"
    # The number-set mold override is pre-filled by the area form.
    assert _schema_suggested(result3, "humidity_mold_medium") == 80.0

    # Click through with the pre-filled value, unchanged.
    result4 = await hass.config_entries.options.async_configure(
        result["flow_id"], user_input={"humidity_mold_medium": 80.0}
    )
    assert result4["type"] == data_entry_flow.FlowResultType.CREATE_ENTRY

    assert entry.options[CONF_OVERRIDES] == {
        "living_room": {CONF_HUMIDITY: {CONF_MOLD_MEDIUM: 80.0}}
    }


async def test_reconfigure_cleared_sensor_is_dropped(
    hass: HomeAssistant, enable_custom_integrations, mock_area_registry
):
    """Clearing a sensor field is equivalent to never setting it.

    The configured sensor is shown as a suggestion (not a default), so
    submitting the form without it drops the key: the coordinator then
    falls back to the area registry assignment, never to a stale value.
    """
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Home",
        data={
            CONF_OUTDOOR: {CONF_OUTDOOR_WEATHER_ENTITY: "weather.forecast_home"},
            CONF_INTERNAL: {
                CONF_INTERNAL_AREAS: [
                    {
                        CONF_AREA_ID: "living_room",
                        CONF_TEMPERATURE_SENSOR: "sensor.living_room_configured_temp",
                        CONF_WINDOW_SENSOR: "binary_sensor.living_room_window",
                    }
                ]
            },
        },
        unique_id="comfort_assistant_reconfigure_clear_sensor",
    )
    entry.add_to_hass(hass)

    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={
            "source": config_entries.SOURCE_RECONFIGURE,
            "entry_id": entry.entry_id,
        },
    )
    result2 = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            CONF_OUTDOOR_WEATHER_ENTITY: "weather.forecast_home",
            CONF_INTERNAL_AREAS: ["living_room"],
        },
    )
    assert result2["step_id"] == "area"
    assert (
        _schema_suggested(result2, CONF_TEMPERATURE_SENSOR)
        == "sensor.living_room_configured_temp"
    )

    # The user clears the temperature sensor and keeps the window one.
    result3 = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {CONF_WINDOW_SENSOR: "binary_sensor.living_room_window"},
    )
    assert result3["type"] == data_entry_flow.FlowResultType.ABORT
    assert result3["reason"] == "reconfigure_successful"
    await hass.async_block_till_done()

    assert entry.data[CONF_INTERNAL][CONF_INTERNAL_AREAS] == [
        {
            CONF_AREA_ID: "living_room",
            CONF_WINDOW_SENSOR: "binary_sensor.living_room_window",
        }
    ]


async def test_options_flow_cleared_override_field_is_dropped(
    hass: HomeAssistant, enable_custom_integrations, mock_area_registry
):
    """Clearing an override field drops that key, keeping the others."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Home",
        data={
            CONF_OUTDOOR: {CONF_OUTDOOR_WEATHER_ENTITY: "weather.forecast_home"},
            CONF_INTERNAL: {CONF_INTERNAL_AREAS: [{CONF_AREA_ID: "living_room"}]},
        },
        options={
            CONF_THRESHOLDS: {},
            CONF_OVERRIDES: {
                "living_room": {
                    CONF_TEMP: {CONF_MIN_COMFORTABLE: 19.0, CONF_MAX_COMFORTABLE: 27.0}
                }
            },
        },
        unique_id="comfort_assistant_options_clear_override",
    )
    entry.add_to_hass(hass)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    result2 = await hass.config_entries.options.async_configure(
        result["flow_id"], user_input=_thresholds_input()
    )
    assert result2["step_id"] == "overrides"
    result3 = await hass.config_entries.options.async_configure(
        result["flow_id"], user_input={CONF_INTERNAL_AREAS: ["living_room"]}
    )
    assert result3["step_id"] == "area"
    assert _schema_suggested(result3, "temperature_min_comfortable") == 19.0
    assert _schema_suggested(result3, "temperature_max_comfortable") == 27.0

    # The user clears the max field (absent from the submitted input).
    result4 = await hass.config_entries.options.async_configure(
        result["flow_id"], user_input={"temperature_min_comfortable": 19.0}
    )
    assert result4["type"] == data_entry_flow.FlowResultType.CREATE_ENTRY

    assert entry.options[CONF_OVERRIDES] == {
        "living_room": {CONF_TEMP: {CONF_MIN_COMFORTABLE: 19.0}}
    }
