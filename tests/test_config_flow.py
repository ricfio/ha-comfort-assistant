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

    # Submit user step and create entry directly
    result2 = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            "name": "Home",
            CONF_OUTDOOR_WEATHER_ENTITY: "weather.forecast_home",
        },
    )
    assert result2["type"] == data_entry_flow.FlowResultType.CREATE_ENTRY
    assert result2["title"] == "Home"
    assert DOMAIN in result2["data"] or "outdoor" in result2["data"]
