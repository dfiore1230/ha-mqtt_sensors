import asyncio
import logging
from datetime import timedelta

from custom_components.ha_mqtt_sensors import MqttHub, MqttSensorManager
from custom_components.ha_mqtt_sensors.const import (
    CONF_SENSOR_ID,
    CONF_NAME,
    CONF_PREFIX,
    DEFAULT_PREFIX,
    CONF_SENSOR_SOURCE,
    CONF_AVAIL_MINUTES,
    CONF_AUTO_DISCOVERY,
    SENSOR_SOURCE_EXTERNAL,
    SENSOR_SOURCE_INTERNAL,
    MAX_PAYLOAD_LENGTH,
    TOPIC_EVENT,
    TOPIC_STATE,
)
from custom_components.ha_mqtt_sensors.binary_sensor import (
    AvailabilityEntity,
    BatteryLowEntity,
    ContactEntity,
)
from custom_components.ha_mqtt_sensors.sensor import IntTopicSensor, LastSeenSensor, SignalStrengthSensor
from custom_components.ha_mqtt_sensors.util import parse_datetime_utc
from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.components.binary_sensor import BinarySensorDeviceClass
from homeassistant.components.mqtt import subscriptions
import homeassistant.helpers.restore_state as restore_state
from homeassistant.util import dt as dt_util


def test_contact_entity_state_updates(hass):
    sensor_id = "abc123"
    entry = ConfigEntry(
        data={CONF_SENSOR_ID: sensor_id, CONF_NAME: "Test", CONF_PREFIX: DEFAULT_PREFIX},
        options={},
        entry_id="entry1",
    )
    hub = MqttHub(hass, entry)
    asyncio.run(hub.async_setup())

    entity = ContactEntity(hub, entry, DeviceInfo(), "Test Door", BinarySensorDeviceClass.DOOR)
    entity.hass = hass
    asyncio.run(entity.async_added_to_hass())

    assert entity.is_on is None

    topic = f"{DEFAULT_PREFIX}/{sensor_id}/state"
    callback = subscriptions[f"{DEFAULT_PREFIX}/{sensor_id}/+"]

    class Msg:
        def __init__(self, topic, payload):
            self.topic = topic
            self.payload = payload

    callback(Msg(topic, "open"))
    assert entity.is_on is True


def test_contact_entity_event_updates(hass):
    sensor_id = "abc123"
    entry = ConfigEntry(
        data={CONF_SENSOR_ID: sensor_id, CONF_NAME: "Test", CONF_PREFIX: DEFAULT_PREFIX},
        options={},
        entry_id="entry1",
    )
    hub = MqttHub(hass, entry)
    asyncio.run(hub.async_setup())

    entity = ContactEntity(hub, entry, DeviceInfo(), "Test Window", BinarySensorDeviceClass.WINDOW)
    entity.hass = hass
    asyncio.run(entity.async_added_to_hass())

    assert entity.is_on is None

    topic = f"{DEFAULT_PREFIX}/{sensor_id}/event"
    callback = subscriptions[f"{DEFAULT_PREFIX}/{sensor_id}/+"]

    class Msg:
        def __init__(self, topic, payload):
            self.topic = topic
            self.payload = payload

    for code in (160, 168, 192, 200, 232):
        callback(Msg(topic, str(code)))
        assert entity.is_on is True
    for code in (128, 40, 64, 104):
        callback(Msg(topic, str(code)))
        assert entity.is_on is False


def test_contact_auto_prefers_direct_topics(hass):
    sensor_id = "abc123"
    entry = ConfigEntry(
        data={CONF_SENSOR_ID: sensor_id, CONF_NAME: "Test", CONF_PREFIX: DEFAULT_PREFIX},
        options={},
        entry_id="entry1",
    )
    hub = MqttHub(hass, entry)
    asyncio.run(hub.async_setup())

    entity = ContactEntity(hub, entry, DeviceInfo(), "Test Window", BinarySensorDeviceClass.WINDOW)
    entity.hass = hass
    asyncio.run(entity.async_added_to_hass())

    callback = subscriptions[f"{DEFAULT_PREFIX}/{sensor_id}/+"]

    class Msg:
        def __init__(self, topic, payload):
            self.topic = topic
            self.payload = payload

    callback(Msg(f"{DEFAULT_PREFIX}/{sensor_id}/contact_open", "1"))
    assert entity.is_on is True
    callback(Msg(f"{DEFAULT_PREFIX}/{sensor_id}/event", "128"))
    assert entity.is_on is False
    callback(Msg(f"{DEFAULT_PREFIX}/{sensor_id}/reed_open", "1"))
    assert entity.is_on is True


def test_contact_topic_enabled_option(hass):
    sensor_id = "abc123"
    entry = ConfigEntry(
        data={CONF_SENSOR_ID: sensor_id, CONF_NAME: "Test", CONF_PREFIX: DEFAULT_PREFIX},
        options={CONF_SENSOR_SOURCE: SENSOR_SOURCE_EXTERNAL},
        entry_id="entry1",
    )
    hub = MqttHub(hass, entry)
    asyncio.run(hub.async_setup())

    entity = ContactEntity(hub, entry, DeviceInfo(), "Test Window", BinarySensorDeviceClass.WINDOW)
    entity.hass = hass
    asyncio.run(entity.async_added_to_hass())

    callback = subscriptions[f"{DEFAULT_PREFIX}/{sensor_id}/+"]

    class Msg:
        def __init__(self, topic, payload):
            self.topic = topic
            self.payload = payload

    callback(Msg(f"{DEFAULT_PREFIX}/{sensor_id}/contact_open", "1"))
    assert entity.is_on is True
    callback(Msg(f"{DEFAULT_PREFIX}/{sensor_id}/contact_open", "0"))
    assert entity.is_on is False


def test_reed_topic_enabled_option(hass):
    sensor_id = "abc123"
    entry = ConfigEntry(
        data={CONF_SENSOR_ID: sensor_id, CONF_NAME: "Test", CONF_PREFIX: DEFAULT_PREFIX},
        options={CONF_SENSOR_SOURCE: SENSOR_SOURCE_INTERNAL},
        entry_id="entry1",
    )
    hub = MqttHub(hass, entry)
    asyncio.run(hub.async_setup())

    entity = ContactEntity(hub, entry, DeviceInfo(), "Test Window", BinarySensorDeviceClass.WINDOW)
    entity.hass = hass
    asyncio.run(entity.async_added_to_hass())

    callback = subscriptions[f"{DEFAULT_PREFIX}/{sensor_id}/+"]

    class Msg:
        def __init__(self, topic, payload):
            self.topic = topic
            self.payload = payload

    callback(Msg(f"{DEFAULT_PREFIX}/{sensor_id}/reed_open", "1"))
    assert entity.is_on is True
    callback(Msg(f"{DEFAULT_PREFIX}/{sensor_id}/reed_open", "0"))
    assert entity.is_on is False

def test_contact_event_updates_after_restore(hass):
    sensor_id = "abc123"
    entry = ConfigEntry(
        data={CONF_SENSOR_ID: sensor_id, CONF_NAME: "Test", CONF_PREFIX: DEFAULT_PREFIX},
        options={},
        entry_id="entry1",
    )
    hub = MqttHub(hass, entry)
    asyncio.run(hub.async_setup())

    entity = ContactEntity(hub, entry, DeviceInfo(), "Test Window", BinarySensorDeviceClass.WINDOW)
    entity.hass = hass
    entity.entity_id = "binary_sensor.test_window"
    restore_state.last_states[entity.entity_id] = restore_state.State("off")
    asyncio.run(entity.async_added_to_hass())

    assert entity.is_on is False

    topic = f"{DEFAULT_PREFIX}/{sensor_id}/event"
    callback = subscriptions[f"{DEFAULT_PREFIX}/{sensor_id}/+"]

    class Msg:
        def __init__(self, topic, payload):
            self.topic = topic
            self.payload = payload

    callback(Msg(topic, "160"))
    assert entity.is_on is True


def test_unique_id_does_not_change_with_prefix(hass):
    sensor_id = "abc123"
    prefix = "testp"
    entry = ConfigEntry(
        data={CONF_SENSOR_ID: sensor_id, CONF_NAME: "Test", CONF_PREFIX: prefix},
        options={},
        entry_id="entry2",
    )
    hub = MqttHub(hass, entry)
    entity = ContactEntity(hub, entry, DeviceInfo(), "Test Door", BinarySensorDeviceClass.DOOR)
    assert entity._attr_unique_id == f"{sensor_id}_contact"


def test_legacy_diagnostic_unique_ids_are_preserved(hass):
    entry = ConfigEntry(
        data={CONF_SENSOR_ID: "abc123", CONF_NAME: "Test"},
        options={},
        entry_id="entry1",
    )
    hub = MqttHub(hass, entry)

    battery = BatteryLowEntity(
        hub,
        entry,
        DeviceInfo(),
        "Battery low",
        "battery",
        translation_key="battery_low",
    )
    availability = AvailabilityEntity(
        hub,
        entry,
        DeviceInfo(),
        "Connectivity",
        "availability",
        translation_key="connectivity",
    )

    assert battery._attr_unique_id == "abc123_battery"
    assert availability._attr_unique_id == "abc123_availability"


def test_hub_uses_prefix_from_options(hass):
    entry = ConfigEntry(
        data={CONF_SENSOR_ID: "abc123", CONF_PREFIX: "data_prefix"},
        options={CONF_PREFIX: "opt_prefix"},
        entry_id="entry2",
    )
    hub = MqttHub(hass, entry)
    assert hub.base_topic == "opt_prefix/abc123"


def test_contact_entity_restores_state(hass):
    sensor_id = "abc123"
    entry = ConfigEntry(
        data={CONF_SENSOR_ID: sensor_id, CONF_NAME: "Test", CONF_PREFIX: DEFAULT_PREFIX},
        options={},
        entry_id="entry1",
    )
    hub = MqttHub(hass, entry)
    asyncio.run(hub.async_setup())

    entity = ContactEntity(hub, entry, DeviceInfo(), "Test Door", BinarySensorDeviceClass.DOOR)
    entity.hass = hass
    entity.entity_id = "binary_sensor.test_door"
    restore_state.last_states[entity.entity_id] = restore_state.State("on")
    asyncio.run(entity.async_added_to_hass())

    assert entity.is_on is True


def test_int_sensor_restores_state(hass):
    sensor_id = "abc123"
    entry = ConfigEntry(
        data={CONF_SENSOR_ID: sensor_id, CONF_NAME: "Test", CONF_PREFIX: DEFAULT_PREFIX},
        options={},
        entry_id="entry1",
    )
    hub = MqttHub(hass, entry)
    asyncio.run(hub.async_setup())

    entity = IntTopicSensor(hub, entry, DeviceInfo(), "Test Event", "event")
    entity.hass = hass
    entity.entity_id = "sensor.test_event"
    restore_state.last_states[entity.entity_id] = restore_state.State("5")
    asyncio.run(entity.async_added_to_hass())

    assert entity.native_value == 5


def test_restored_state_does_not_replace_mqtt_state(hass):
    entry = ConfigEntry(
        data={CONF_SENSOR_ID: "abc123", CONF_NAME: "Test"},
        options={},
        entry_id="entry1",
    )
    hub = MqttHub(hass, entry)
    hub.states["event"] = "160"
    entity = IntTopicSensor(hub, entry, DeviceInfo(), "Test Event", "event")
    entity.hass = hass
    entity.entity_id = "sensor.test_event"
    restore_state.last_states[entity.entity_id] = restore_state.State("128")

    asyncio.run(entity.async_added_to_hass())

    assert entity.native_value == 160


def test_last_seen_sensor_restores_value_without_faking_liveness(hass):
    sensor_id = "abc123"
    entry = ConfigEntry(
        data={CONF_SENSOR_ID: sensor_id, CONF_NAME: "Test", CONF_PREFIX: DEFAULT_PREFIX},
        options={},
        entry_id="entry1",
    )
    hub = MqttHub(hass, entry)
    asyncio.run(hub.async_setup())

    entity = LastSeenSensor(hub, entry, DeviceInfo(), "Test Last Seen")
    entity.hass = hass
    entity.entity_id = "sensor.test_last_seen"
    ts = "2024-01-02 03:04:05"
    restore_state.last_states[entity.entity_id] = restore_state.State(ts)
    asyncio.run(entity.async_added_to_hass())

    parsed = parse_datetime_utc(hass, ts)
    assert entity.native_value == parsed
    assert hub.last_seen_utc is None


def test_rssi_sensor_updates(hass):
    sensor_id = "abc123"
    entry = ConfigEntry(
        data={CONF_SENSOR_ID: sensor_id, CONF_NAME: "Test", CONF_PREFIX: DEFAULT_PREFIX},
        options={},
        entry_id="entry1",
    )
    hub = MqttHub(hass, entry)
    asyncio.run(hub.async_setup())

    entity = SignalStrengthSensor(hub, entry, DeviceInfo(), "Test RSSI", "rssi")
    entity.hass = hass
    asyncio.run(entity.async_added_to_hass())

    assert entity.native_value is None

    callback = subscriptions[f"{DEFAULT_PREFIX}/{sensor_id}/+"]

    class Msg:
        def __init__(self, topic, payload):
            self.topic = topic
            self.payload = payload

    callback(Msg(f"{DEFAULT_PREFIX}/{sensor_id}/rssi", "-42"))
    assert entity.native_value == -42


def test_unknown_event_logs_debug(hass, caplog):
    sensor_id = "abc123"
    entry = ConfigEntry(
        data={CONF_SENSOR_ID: sensor_id, CONF_NAME: "Test", CONF_PREFIX: DEFAULT_PREFIX},
        options={},
        entry_id="entry1",
    )
    hub = MqttHub(hass, entry)
    asyncio.run(hub.async_setup())

    entity = ContactEntity(hub, entry, DeviceInfo(), "Test", BinarySensorDeviceClass.DOOR)
    entity.hass = hass
    asyncio.run(entity.async_added_to_hass())

    topic = f"{DEFAULT_PREFIX}/{sensor_id}/event"
    callback = subscriptions[f"{DEFAULT_PREFIX}/{sensor_id}/+"]

    class Msg:
        def __init__(self, topic, payload):
            self.topic = topic
            self.payload = payload

    with caplog.at_level(logging.DEBUG, logger="custom_components.ha_mqtt_sensors.binary_sensor"):
        callback(Msg(topic, "999"))
        _ = entity.is_on
        assert "Unknown event code 999" in caplog.text


def test_retained_message_restores_value_without_marking_online(hass):
    entry = ConfigEntry(
        data={CONF_SENSOR_ID: "abc123", CONF_NAME: "Test"},
        options={CONF_PREFIX: DEFAULT_PREFIX},
        entry_id="entry1",
    )
    hub = MqttHub(hass, entry)
    asyncio.run(hub.async_setup())
    callback = subscriptions[f"{DEFAULT_PREFIX}/abc123/+"]

    class RetainedMessage:
        topic = f"{DEFAULT_PREFIX}/abc123/state"
        payload = "open"
        retain = True

    callback(RetainedMessage())

    assert hub.states[TOPIC_STATE] == "open"
    assert hub.payload_retained[TOPIC_STATE] is True
    assert hub.last_seen_utc is None
    assert hub.available is False


def test_retained_time_uses_reported_timestamp_for_availability(hass):
    entry = ConfigEntry(
        data={CONF_SENSOR_ID: "abc123", CONF_NAME: "Test"},
        options={
            CONF_PREFIX: DEFAULT_PREFIX,
            CONF_AVAIL_MINUTES: 90,
        },
        entry_id="entry1",
    )
    hub = MqttHub(hass, entry)
    asyncio.run(hub.async_setup())
    callback = subscriptions[f"{DEFAULT_PREFIX}/abc123/+"]

    class RetainedTime:
        topic = f"{DEFAULT_PREFIX}/abc123/time"
        payload = dt_util.utcnow().isoformat()
        retain = True

    callback(RetainedTime())

    assert hub.last_seen_utc is not None
    assert hub.available is True


def test_stale_retained_time_remains_unavailable(hass):
    entry = ConfigEntry(
        data={CONF_SENSOR_ID: "abc123", CONF_NAME: "Test"},
        options={
            CONF_PREFIX: DEFAULT_PREFIX,
            CONF_AVAIL_MINUTES: 5,
        },
        entry_id="entry1",
    )
    hub = MqttHub(hass, entry)
    asyncio.run(hub.async_setup())
    callback = subscriptions[f"{DEFAULT_PREFIX}/abc123/+"]

    class StaleRetainedTime:
        topic = f"{DEFAULT_PREFIX}/abc123/time"
        payload = (dt_util.utcnow() - timedelta(minutes=10)).isoformat()
        retain = True

    callback(StaleRetainedTime())

    assert hub.last_seen_utc is not None
    assert hub.available is False


def test_fresh_message_marks_sensor_online(hass):
    entry = ConfigEntry(
        data={CONF_SENSOR_ID: "abc123", CONF_NAME: "Test"},
        options={CONF_PREFIX: DEFAULT_PREFIX},
        entry_id="entry1",
    )
    hub = MqttHub(hass, entry)
    asyncio.run(hub.async_setup())
    callback = subscriptions[f"{DEFAULT_PREFIX}/abc123/+"]

    class FreshMessage:
        topic = f"{DEFAULT_PREFIX}/abc123/event"
        payload = "160"
        retain = False

    callback(FreshMessage())

    assert hub.states[TOPIC_EVENT] == "160"
    assert hub.last_seen_utc is not None
    assert hub.available is True


def test_unknown_and_oversized_payloads_are_ignored(hass):
    entry = ConfigEntry(
        data={CONF_SENSOR_ID: "abc123", CONF_NAME: "Test"},
        options={CONF_PREFIX: DEFAULT_PREFIX},
        entry_id="entry1",
    )
    hub = MqttHub(hass, entry)
    asyncio.run(hub.async_setup())
    callback = subscriptions[f"{DEFAULT_PREFIX}/abc123/+"]

    class Message:
        retain = False

        def __init__(self, suffix, payload):
            self.topic = f"{DEFAULT_PREFIX}/abc123/{suffix}"
            self.payload = payload

    callback(Message("unknown", "value"))
    callback(Message("state", "x" * (MAX_PAYLOAD_LENGTH + 1)))

    assert "unknown" not in hub.states
    assert "state" not in hub.states
    assert hub.last_seen_utc is None


def test_prefix_option_change_preserves_registry_identity(hass):
    entry = ConfigEntry(
        data={
            CONF_SENSOR_ID: "abc123",
            CONF_NAME: "Test",
            CONF_PREFIX: "old_prefix",
        },
        options={CONF_PREFIX: "new_prefix"},
        entry_id="entry1",
        unique_id="old_prefix_abc123",
    )
    hub = MqttHub(hass, entry)

    assert hub.base_topic == "new_prefix/abc123"
    assert hub.registry_id == "old_prefix_abc123"


def test_mqtt_disconnect_updates_availability(hass):
    entry = ConfigEntry(
        data={CONF_SENSOR_ID: "abc123", CONF_NAME: "Test"},
        options={CONF_PREFIX: DEFAULT_PREFIX},
        entry_id="entry1",
    )
    hub = MqttHub(hass, entry)
    asyncio.run(hub.async_setup())
    hub._last_seen_utc = dt_util.utcnow()

    hub._connection_status(False)

    assert hub.mqtt_connected is False
    assert hub.available is False


def test_stale_sensor_is_unavailable(hass):
    entry = ConfigEntry(
        data={CONF_SENSOR_ID: "abc123", CONF_NAME: "Test"},
        options={
            CONF_PREFIX: DEFAULT_PREFIX,
            CONF_AVAIL_MINUTES: 5,
        },
        entry_id="entry1",
    )
    hub = MqttHub(hass, entry)
    hub._mqtt_connected = True
    hub._last_seen_utc = dt_util.utcnow() - timedelta(minutes=6)

    assert hub.available is False


def test_discovery_adds_sensor_subentry_when_enabled(hass):
    entry = ConfigEntry(
        data={},
        options={
            CONF_AUTO_DISCOVERY: True,
            CONF_PREFIX: DEFAULT_PREFIX,
        },
        entry_id="hub1",
    )
    added = []
    manager = MqttSensorManager(hass, entry)
    hass.config_entries.async_add_subentry = lambda parent, subentry: added.append(
        subentry
    )

    class Message:
        topic = f"{DEFAULT_PREFIX}/702442/id"

    manager._discovery_message(Message())
    manager._discovery_message(Message())

    assert len(added) == 1
    assert added[0].unique_id == "702442"
    assert added[0].data[CONF_SENSOR_ID] == "702442"


