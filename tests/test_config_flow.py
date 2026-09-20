from __future__ import annotations

from homeassistant.core import HomeAssistant
from homeassistant import data_entry_flow

from custom_components.comfort.const import DOMAIN, CONF_OUTDOOR_WEATHER_ENTITY


async def test_config_flow_user_with_areas(
    hass: HomeAssistant, enable_custom_integrations, mock_area_registry
):
    """Test initial user step of config flow with area selection."""
    hass.states.async_set(
        "weather.forecast_home", "sunny", {"temperature": 20, "humidity": 50}
    )

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}
    )
    assert result["type"] == data_entry_flow.FlowResultType.FORM
    assert result["step_id"] == "user"

    areas = [area.id for area in mock_area_registry.async_list_areas()]

    result2 = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            "name": "Home",
            CONF_OUTDOOR_WEATHER_ENTITY: "weather.forecast_home",
            "areas": areas,
        },
    )
    assert result2["type"] == data_entry_flow.FlowResultType.FORM
    assert result2["step_id"] == "area_window"

    result3 = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {"window_sensor": "binary_sensor.living_room_window"},
    )
    assert result3["type"] == data_entry_flow.FlowResultType.FORM
    assert result3["step_id"] == "area_window"

    result4 = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {},
    )
    assert result4["type"] == data_entry_flow.FlowResultType.CREATE_ENTRY
    assert result4["title"] == "Home"
