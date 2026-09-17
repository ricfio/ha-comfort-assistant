# Prompt: Implement UI Config Flow for Comfort Integration

## Objective
Implement a standard Home Assistant `config_flow.py` for the `comfort` custom integration to enable UI-based setup and configuration via Home Assistant's frontend (Settings -> Devices & Services), replacing or complementing YAML configuration.

## Requirements & Scope

1. **Config Flow (`config_flow.py`)**:
   - Create `config_flow.py` in `custom_components/comfort/`.
   - Define a config flow handler `ComfortConfigFlow` inheriting from `config_entries.ConfigFlow` with `DOMAIN = "comfort"`.
   - Step user: Allow selecting target areas dynamically from Home Assistant's Area Registry (`ar.async_get(hass).async_list_areas()`).
   - Step external sensors / weather: Allow selecting the weather entity (default `weather.forecast_home`) and optional temperature/humidity sensors.
   - Step thresholds: Allow configuring custom temperature and humidity thresholds (or use defaults from `const.py`).

2. **Options Flow (`async_get_options_flow`)**:
   - Implement an options flow handler (`ComfortOptionsFlowHandler`) to allow users to modify thresholds, toggle areas, or update weather entities post-setup without deleting and re-adding the integration.

3. **Integration Entry Setup**:
   - Update `__init__.py` to support `async_setup_entry` alongside or replacing YAML setup (or migrating gracefully).
   - Ensure `coordinator.py` accepts config entries or data entries.

4. **Localization (`translations/en.json`, `translations/it.json`)**:
   - Add localized step titles, descriptions, and field labels for both English and Italian.

5. **Testing**:
   - Verify config flow steps work correctly in Home Assistant UI.
