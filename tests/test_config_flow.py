from __future__ import annotations

from homeassistant.core import HomeAssistant
from homeassistant import data_entry_flow

from custom_components.comfort.const import DOMAIN, CONF_OUTDOOR_WEATHER_ENTITY


async def test_config_flow_user(hass: HomeAssistant, enable_custom_integrations):
    """Test initial user step of config flow."""
    hass.states.async_set(
        "weather.forecast_home", "sunny", {"temperature": 20, "humidity": 50}
    )

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}
    )
    assert result["type"] == data_entry_flow.FlowResultType.FORM
    assert result["step_id"] == "user"

    # Submit user step
    result2 = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            "name": "Home",
            CONF_OUTDOOR_WEATHER_ENTITY: "weather.forecast_home",
        },
    )
    assert result2["type"] == data_entry_flow.FlowResultType.FORM
    assert result2["step_id"] == "temperature_thresholds"

    # Submit temperature thresholds
    result3 = await hass.config_entries.flow.async_configure(
        result2["flow_id"],
        {
            "min_comfortable": 18.0,
            "max_comfortable": 26.0,
            "min_critical": 16.0,
            "max_critical": 28.0,
        },
    )
    assert result3["type"] == data_entry_flow.FlowResultType.FORM
    assert result3["step_id"] == "humidity_thresholds"

    # Submit humidity thresholds
    result4 = await hass.config_entries.flow.async_configure(
        result3["flow_id"],
        {
            "min_humidity_comfortable": 40.0,
            "max_humidity_comfortable": 60.0,
            "mold_medium": 70.0,
            "mold_high": 75.0,
        },
    )
    assert result4["type"] == data_entry_flow.FlowResultType.FORM
    assert result4["step_id"] == "ventilation_thresholds"

    # Submit ventilation thresholds and create entry
    result5 = await hass.config_entries.flow.async_configure(
        result4["flow_id"],
        {
            "ventilation_tolerance": 1.5,
            "ventilation_min_humidity": 60.0,
        },
    )
    assert result5["type"] == data_entry_flow.FlowResultType.CREATE_ENTRY
    assert result5["title"] == "Home"
    assert DOMAIN in result5["data"] or "outdoor" in result5["data"]
