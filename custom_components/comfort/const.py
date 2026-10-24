NAME = "Comfort Assistant"
DOMAIN = "comfort"

# Entry id under which the YAML platforms share their coordinator in
# hass.data (config entries use the real entry id).
YAML_ENTRY_ID = "comfort_yaml"

SERVICE_FORCE_REFRESH = "force_refresh"

CONF_ROOT = "Home"

# Structural configuration (stored in config entry data).
CONF_OUTDOOR = "outdoor"
CONF_OUTDOOR_WEATHER_ENTITY = "weather"
CONF_OUTDOOR_TEMPERATURE_SENSOR = "outdoor_temperature_sensor"
CONF_OUTDOOR_HUMIDITY_SENSOR = "outdoor_humidity_sensor"
CONF_INTERNAL = "internal"
CONF_INTERNAL_AREAS = "areas"
CONF_AREA_ID = "area_id"
CONF_AREA_NAME = "area_name"
CONF_AREA_SLUG = "area_slug"

# Per-area sensors (keys of each item of CONF_INTERNAL_AREAS).
CONF_TEMPERATURE_SENSOR = "temperature_sensor"
CONF_HUMIDITY_SENSOR = "humidity_sensor"
CONF_CO2_SENSOR = "co2_sensor"
CONF_PRESENCE_SENSOR = "presence_sensor"
CONF_WINDOW_SENSOR = "window_sensor"
CONF_HEATING_SENSOR = "heating_sensor"
CONF_COOLING_SENSOR = "cooling_sensor"
CONF_DEHUMIDIFICATION_SENSOR = "dehumidification_sensor"

AREA_SENSOR_KEYS = (
    CONF_OUTDOOR_TEMPERATURE_SENSOR,
    CONF_OUTDOOR_HUMIDITY_SENSOR,
    CONF_TEMPERATURE_SENSOR,
    CONF_HUMIDITY_SENSOR,
    CONF_CO2_SENSOR,
    CONF_PRESENCE_SENSOR,
    CONF_WINDOW_SENSOR,
    CONF_HEATING_SENSOR,
    CONF_COOLING_SENSOR,
    CONF_DEHUMIDIFICATION_SENSOR,
)

# Legacy aliases used by old YAML / config entry area configurations.
AREA_SENSOR_LEGACY_ALIASES = {
    CONF_OUTDOOR_TEMPERATURE_SENSOR: "outdoor_temperature",
    CONF_OUTDOOR_HUMIDITY_SENSOR: "outdoor_humidity",
    CONF_TEMPERATURE_SENSOR: "temperature",
    CONF_HUMIDITY_SENSOR: "humidity",
    CONF_CO2_SENSOR: "co2",
    CONF_PRESENCE_SENSOR: "presence",
    CONF_WINDOW_SENSOR: "window",
    CONF_HEATING_SENSOR: "heating",
    CONF_COOLING_SENSOR: "cooling",
    CONF_DEHUMIDIFICATION_SENSOR: "dehumidification",
}

# Editable settings (stored in config entry options).
CONF_THRESHOLDS = "thresholds"
CONF_TEMP = "temperature"
CONF_HUMIDITY = "humidity"
CONF_VENTILATION = "ventilation"
CONF_WINDOW = "window"
CONF_MIN_COMFORTABLE = "min_comfortable"
CONF_MAX_COMFORTABLE = "max_comfortable"
CONF_MIN_CRITICAL = "min_critical"
CONF_MAX_CRITICAL = "max_critical"
CONF_MOLD_MEDIUM = "mold_medium"
CONF_MOLD_HIGH = "mold_high"
CONF_TOLERANCE = "tolerance"
CONF_MIN_HUMIDITY = "min_humidity"
CONF_MAX_OPEN_DURATION = "max_open_duration"
CONF_OVERRIDES = "overrides"

# Defaults.
DEFAULT_WEATHER_ENTITY = "weather.forecast_home"
DEFAULT_MAX_OPEN_DURATION = 1800.0

DEFAULT_THRESHOLDS: dict[str, dict[str, float]] = {
    CONF_TEMP: {
        CONF_MIN_COMFORTABLE: 18.0,
        CONF_MAX_COMFORTABLE: 26.0,
        CONF_MIN_CRITICAL: 16.0,
        CONF_MAX_CRITICAL: 28.0,
    },
    CONF_HUMIDITY: {
        CONF_MIN_COMFORTABLE: 40.0,
        CONF_MAX_COMFORTABLE: 60.0,
        CONF_MOLD_MEDIUM: 70.0,
        CONF_MOLD_HIGH: 75.0,
    },
    CONF_VENTILATION: {
        CONF_TOLERANCE: 1.5,
        CONF_MIN_HUMIDITY: 60.0,
    },
    CONF_WINDOW: {
        CONF_MAX_OPEN_DURATION: DEFAULT_MAX_OPEN_DURATION,
    },
}
