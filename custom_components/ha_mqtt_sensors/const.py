"""Constants for HA MQTT Sensors."""

from homeassistant.const import Platform

DOMAIN = "ha_mqtt_sensors"
PLATFORMS = [Platform.BINARY_SENSOR, Platform.SENSOR]

CONF_SENSOR_ID = "sensor_id"
CONF_NAME = "name"
CONF_PREFIX = "topic_prefix"
DEFAULT_PREFIX = "sensors_345"
CONF_AUTO_DISCOVERY = "auto_discovery"
DEFAULT_AUTO_DISCOVERY = False
CONF_IMPORT_MQTT_DEVICES = "import_mqtt_devices"
SUBENTRY_TYPE_SENSOR = "sensor"

CONF_DEVICE_TYPE = "device_type"
DEFAULT_DEVICE_TYPE = "window"
DEVICE_TYPES = ("door", "window", "leak")

CONF_AVAIL_MINUTES = "availability_minutes"
DEFAULT_AVAIL_MINUTES = 90
CONF_AVAIL_TICK = "availability_tick_seconds"
DEFAULT_AVAIL_TICK = 30

CONF_SENSOR_SOURCE = "sensor_source"
SENSOR_SOURCE_AUTO = "auto"
SENSOR_SOURCE_EXTERNAL = "external"
SENSOR_SOURCE_INTERNAL = "internal"
SENSOR_SOURCE_EVENT = "event"
SENSOR_SOURCE_STATE = "state"
SENSOR_SOURCES = (
    SENSOR_SOURCE_AUTO,
    SENSOR_SOURCE_EXTERNAL,
    SENSOR_SOURCE_INTERNAL,
    SENSOR_SOURCE_EVENT,
    SENSOR_SOURCE_STATE,
)
DEFAULT_SENSOR_SOURCE = SENSOR_SOURCE_AUTO

# Deprecated options retained for migration.
CONF_USE_EXTERNAL = "use_external_sensor"
CONF_USE_INTERNAL = "use_internal_sensor"
DEFAULT_USE_EXTERNAL = False
DEFAULT_USE_INTERNAL = True

TOPIC_TIME = "time"
TOPIC_ID = "id"
TOPIC_CHANNEL = "channel"
TOPIC_EVENT = "event"
TOPIC_STATE = "state"
TOPIC_CONTACT = "contact_open"
TOPIC_REED = "reed_open"
TOPIC_ALARM = "alarm"
TOPIC_TAMPER = "tamper"
TOPIC_BATTOK = "battery_ok"
TOPIC_HEARTBEAT = "heartbeat"
TOPIC_MIC = "mic"
TOPIC_RSSI = "rssi"
KNOWN_TOPICS = frozenset(
    {
        TOPIC_TIME,
        TOPIC_ID,
        TOPIC_CHANNEL,
        TOPIC_EVENT,
        TOPIC_STATE,
        TOPIC_CONTACT,
        TOPIC_REED,
        TOPIC_ALARM,
        TOPIC_TAMPER,
        TOPIC_BATTOK,
        TOPIC_HEARTBEAT,
        TOPIC_MIC,
        TOPIC_RSSI,
    }
)

SIG_UPDATE = "ha_mqtt_sensors_update"
SUFFIX_AVAILABILITY = "availability"
MAX_PAYLOAD_LENGTH = 1024

CONTACT_OPEN_STATES = frozenset({"open", "opened", "wet", "leak"})
CONTACT_CLOSED_STATES = frozenset({"close", "closed", "dry"})
CONTACT_OPEN_EVENTS = frozenset({160, 168, 192, 200, 232})
CONTACT_CLOSED_EVENTS = frozenset({128, 40, 64, 104})
