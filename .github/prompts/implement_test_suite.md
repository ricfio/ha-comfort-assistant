# Prompt: Implement Automated Test Suite for Comfort Integration

## Objective
Establish a robust unit and integration test suite under a `tests/` directory using `pytest` and `pytest-homeassistant-custom-component` to ensure high reliability, correctness of psychrometric formulas, and robustness of evaluation engines.

## Requirements & Scope

1. **Test Environment Setup**:
   - Configure `conftest.py` with required Home Assistant fixtures (`hass`, `enable_custom_integrations`).
   - Add test dependencies (`pytest`, `pytest-homeassistant-custom-component`, `pytest-asyncio`).

2. **Unit Tests for Psychrometrics (`tests/test_psychrometrics.py`)**:
   - Test `calculate_absolute_humidity` with known temperature and humidity inputs.
   - Test `calculate_dew_point` against reference psychrometric values.
   - Test `calculate_delta_absolute_humidity` under various indoor/outdoor differential conditions.

3. **Unit Tests for Engine Rules (`tests/test_engine.py`)**:
   - Test `evaluate_temperature_status` (too cold, comfortable, too hot).
   - Test `evaluate_humidity_status` (too dry, comfortable, too humid).
   - Test `evaluate_mold_risk` across humidity and temperature thresholds.
   - Test `evaluate_ventilation_advice` 5-tier priority hierarchy logic (`docs/decision_model.md`).

4. **Integration Tests for Coordinator & Entities (`tests/test_coordinator.py` & `tests/test_sensors.py`)**:
   - Test `ComfortDataUpdateCoordinator` initialization and area registry discovery mapping.
   - Test entity states and attributes for area sensors (`ComfortAreaTemperatureSensor`, etc.) and home status (`ComfortHomeStatusSensor`).

5. **CI / Execution**:
   - Provide instructions or workflow setup to run pytest locally and in CI.
