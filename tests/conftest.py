import sys
import types
import pathlib
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from enum import StrEnum

# Ensure repository root on sys.path
sys.path.append(str(pathlib.Path(__file__).resolve().parents[1]))

# Base packages
ha_pkg = types.ModuleType("homeassistant")
sys.modules["homeassistant"] = ha_pkg
helpers_pkg = types.ModuleType("homeassistant.helpers")
sys.modules["homeassistant.helpers"] = helpers_pkg
helpers_pkg.entity_registry = types.SimpleNamespace()
helpers_pkg.device_registry = types.SimpleNamespace()
components_pkg = types.ModuleType("homeassistant.components")
sys.modules["homeassistant.components"] = components_pkg

const = types.ModuleType("homeassistant.const")

class Platform(StrEnum):
    BINARY_SENSOR = "binary_sensor"
    SENSOR = "sensor"

const.Platform = Platform
const.CONF_NAME = "name"
sys.modules["homeassistant.const"] = const

# core module
core = types.ModuleType("homeassistant.core")

class _Loop:
    def call_soon_threadsafe(self, func, *args):
        func(*args)

class HomeAssistant:
    def __init__(self):
        self.data = {}
        self.loop = _Loop()
        self.config = types.SimpleNamespace(time_zone="UTC")
        self.config_entries = types.SimpleNamespace(
            async_entries=lambda domain: [],
            async_get_known_entry=lambda entry_id: getattr(
                self, "_config_entry"
            ),
            async_add_subentry=None,
            async_remove=None,
        )
    def async_create_task(self, coro, name=None):
        return coro

def callback(func):
    return func

core.HomeAssistant = HomeAssistant
core.callback = callback
sys.modules["homeassistant.core"] = core

# config_entries module
config_entries = types.ModuleType("homeassistant.config_entries")

@dataclass
class ConfigEntry:
    data: dict
    options: dict
    entry_id: str = "1"
    unique_id: str | None = None
    version: int = 4
    title: str = "Test"
    runtime_data: object = None
    subentries: dict = field(default_factory=dict)

    def __class_getitem__(cls, item):
        return cls
    def get_subentries_of_type(self, subentry_type):
        return [
            subentry
            for subentry in self.subentries.values()
            if subentry.subentry_type == subentry_type
        ]

@dataclass
class ConfigSubentry:
    data: object
    subentry_type: str
    title: str
    unique_id: str | None = None
    subentry_id: str = "subentry1"

    def get(self, key, default=None):
        return self.data.get(key, default)

class ConfigFlow:
    def __init_subclass__(cls, **kwargs):
        pass
    def async_abort(self, reason):
        return {"type": "abort", "reason": reason}

class OptionsFlow:
    @property
    def config_entry(self):
        return self.hass.config_entries.async_get_known_entry(self.handler)

    def async_show_form(self, step_id, data_schema, errors=None):
        return {
            "type": "form",
            "step_id": step_id,
            "data_schema": data_schema,
            "errors": errors or {},
        }
    def async_create_entry(self, title="", data=None):
        return {"type": "create_entry", "title": title, "data": data}

class ConfigSubentryFlow:
    async def async_create_entry(self, **kwargs):
        return {"type": "create_entry", **kwargs}
    def async_show_form(self, step_id, data_schema, errors=None):
        return {
            "type": "form",
            "step_id": step_id,
            "data_schema": data_schema,
            "errors": errors or {},
        }
    def async_update_and_abort(self, entry, subentry, **kwargs):
        if "title" in kwargs:
            object.__setattr__(subentry, "title", kwargs["title"])
        return {"type": "abort", "reason": "reconfigure_successful"}

    def async_create_entry(self, title, data):
        return {"type": "create_entry", "title": title, "data": data}

config_entries.ConfigEntry = ConfigEntry
config_entries.ConfigFlow = ConfigFlow
config_entries.OptionsFlow = OptionsFlow
config_entries.ConfigFlowResult = dict
config_entries.ConfigSubentry = ConfigSubentry
config_entries.ConfigSubentryFlow = ConfigSubentryFlow
config_entries.SubentryFlowResult = dict
sys.modules["homeassistant.config_entries"] = config_entries

exceptions = types.ModuleType("homeassistant.exceptions")

class ConfigEntryNotReady(Exception):
    pass

exceptions.ConfigEntryNotReady = ConfigEntryNotReady
sys.modules["homeassistant.exceptions"] = exceptions

# voluptuous module (schema validation) stub
vol = types.ModuleType("voluptuous")

class Schema:
    def __init__(self, schema):
        self.schema = schema
    def __call__(self, data):
        return data

def Optional(key, default=None, description=None):
    return key

def Required(key, description=None, default=None):
    return key

def In(values):
    def _validator(value):
        return value
    return _validator

def All(*args, **kwargs):
    def _validator(value):
        return value
    return _validator

def Range(min=None, max=None):
    def _validator(value):
        return value
    return _validator

vol.Schema = Schema
vol.Optional = Optional
vol.Required = Required
vol.In = In
vol.All = All
vol.Range = Range
sys.modules["voluptuous"] = vol
sys.modules["probatio"] = vol

# data_entry_flow module
data_entry_flow = types.ModuleType("homeassistant.data_entry_flow")
data_entry_flow.FlowResult = dict
sys.modules["homeassistant.data_entry_flow"] = data_entry_flow

# helpers.entity module
entity_helper = types.ModuleType("homeassistant.helpers.entity")

class DeviceInfo:
    def __init__(self, **kwargs):
        pass

class EntityCategory:
    DIAGNOSTIC = "diagnostic"

entity_helper.DeviceInfo = DeviceInfo
entity_helper.EntityCategory = EntityCategory
sys.modules["homeassistant.helpers.entity"] = entity_helper

device_registry = types.ModuleType("homeassistant.helpers.device_registry")
device_registry.DeviceInfo = DeviceInfo
sys.modules["homeassistant.helpers.device_registry"] = device_registry

entity_platform = types.ModuleType("homeassistant.helpers.entity_platform")
entity_platform.AddConfigEntryEntitiesCallback = object
sys.modules["homeassistant.helpers.entity_platform"] = entity_platform

selector = types.ModuleType("homeassistant.helpers.selector")

class Selector:
    def __init__(self, config=None):
        self.config = config

class SelectSelectorConfig(dict):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

class NumberSelectorConfig(dict):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

selector.TextSelector = Selector
selector.BooleanSelector = Selector
selector.NumberSelector = Selector
selector.NumberSelectorConfig = NumberSelectorConfig
selector.SelectSelector = Selector
selector.SelectSelectorConfig = SelectSelectorConfig
sys.modules["homeassistant.helpers.selector"] = selector

# components.binary_sensor module
bin_sensor = types.ModuleType("homeassistant.components.binary_sensor")

class BinarySensorDeviceClass:
    DOOR = "door"
    MOISTURE = "moisture"
    WINDOW = "window"
    TAMPER = "tamper"
    BATTERY = "battery"
    PROBLEM = "problem"
    CONNECTIVITY = "connectivity"

class BinarySensorEntity:
    def __init__(self):
        self.hass = None

    async def async_added_to_hass(self):
        pass

    async def async_will_remove_from_hass(self):
        pass

    def async_write_ha_state(self):
        pass
    def async_on_remove(self, remover):
        return remover

bin_sensor.BinarySensorDeviceClass = BinarySensorDeviceClass
bin_sensor.BinarySensorEntity = BinarySensorEntity
sys.modules["homeassistant.components.binary_sensor"] = bin_sensor

# components.sensor module
sensor_mod = types.ModuleType("homeassistant.components.sensor")

class SensorDeviceClass:
    TIMESTAMP = "timestamp"
    SIGNAL_STRENGTH = "signal_strength"

class SensorEntity:
    def __init__(self):
        self.hass = None

    async def async_added_to_hass(self):
        pass

    async def async_will_remove_from_hass(self):
        pass

    def async_write_ha_state(self):
        pass
    def async_on_remove(self, remover):
        return remover

sensor_mod.SensorDeviceClass = SensorDeviceClass
sensor_mod.SensorEntity = SensorEntity
class RestoreSensor:
    async def async_added_to_hass(self):
        pass
    async def async_get_last_sensor_data(self):
        state = restore_state.last_states.get(getattr(self, "entity_id", None))
        if state is None:
            return None
        return types.SimpleNamespace(native_value=state.state)
    def async_on_remove(self, remover):
        return remover
    def async_write_ha_state(self):
        pass

sensor_mod.RestoreSensor = RestoreSensor
sensor_mod.SensorStateClass = type(
    "SensorStateClass", (), {"MEASUREMENT": "measurement"}
)
sys.modules["homeassistant.components.sensor"] = sensor_mod

# helpers.dispatcher module
dispatcher = types.ModuleType("homeassistant.helpers.dispatcher")
dispatcher._signals = {}

def async_dispatcher_send(hass, signal, payload):
    for cb in dispatcher._signals.get(signal, []):
        cb(payload)

def async_dispatcher_connect(hass, signal, callback):
    dispatcher._signals.setdefault(signal, []).append(callback)
    def unsub():
        dispatcher._signals[signal].remove(callback)
    return unsub

dispatcher.async_dispatcher_send = async_dispatcher_send
dispatcher.async_dispatcher_connect = async_dispatcher_connect
sys.modules["homeassistant.helpers.dispatcher"] = dispatcher

# helpers.event module
event = types.ModuleType("homeassistant.helpers.event")

def async_track_time_interval(hass, action, interval):
    def cancel():
        pass
    return cancel

event.async_track_time_interval = async_track_time_interval
sys.modules["homeassistant.helpers.event"] = event

# helpers.restore_state module
restore_state = types.ModuleType("homeassistant.helpers.restore_state")

class State:
    def __init__(self, state):
        self.state = state

restore_state.State = State
restore_state.last_states = {}

class RestoreEntity:
    async def async_added_to_hass(self):
        pass

    async def async_get_last_state(self):
        return restore_state.last_states.get(getattr(self, "entity_id", None))

restore_state.RestoreEntity = RestoreEntity
sys.modules["homeassistant.helpers.restore_state"] = restore_state

# components.mqtt module
mqtt = types.ModuleType("homeassistant.components.mqtt")
mqtt.subscriptions = {}
mqtt.connected = True
mqtt.connection_callbacks = []

class ReceiveMessage:
    pass

async def async_wait_for_mqtt_client(hass):
    return True

async def async_subscribe(hass, topic, callback, qos=0, encoding=None):
    mqtt.subscriptions[topic] = callback
    def unsub():
        mqtt.subscriptions.pop(topic, None)
    return unsub

def async_subscribe_connection_status(hass, callback):
    mqtt.connection_callbacks.append(callback)
    def unsub():
        mqtt.connection_callbacks.remove(callback)
    return unsub

def is_connected(hass):
    return mqtt.connected

mqtt.async_wait_for_mqtt_client = async_wait_for_mqtt_client
mqtt.async_subscribe = async_subscribe
mqtt.async_subscribe_connection_status = async_subscribe_connection_status
mqtt.is_connected = is_connected
mqtt.ReceiveMessage = ReceiveMessage
components_pkg.mqtt = mqtt
sys.modules["homeassistant.components.mqtt"] = mqtt

# util.dt module
util_pkg = types.ModuleType("homeassistant.util")
sys.modules["homeassistant.util"] = util_pkg
dt = types.ModuleType("homeassistant.util.dt")

def utcnow():
    return datetime.now(timezone.utc)

def get_time_zone(name):
    class TZ:
        def __init__(self, name):
            self.name = name
        def localize(self, dt_obj):
            if self.name == "America/New_York" and dt_obj == datetime(2023, 3, 12, 2, 30, 0):
                raise ValueError("Non-existent time")
            return dt_obj.replace(tzinfo=timezone.utc)
    return TZ(name)

def parse_datetime(val: str):
    if "T" in val:
        try:
            return datetime.fromisoformat(val)
        except ValueError:
            return None
    return None

def as_utc(dt_obj: datetime):
    if dt_obj.tzinfo is None:
        return dt_obj.replace(tzinfo=timezone.utc)
    return dt_obj.astimezone(timezone.utc)

dt.utcnow = utcnow

dt.get_time_zone = get_time_zone

dt.parse_datetime = parse_datetime

dt.as_utc = as_utc
dt.UTC = timezone.utc
sys.modules["homeassistant.util.dt"] = dt

# pytest fixtures
import pytest

@pytest.fixture
def hass():
    return HomeAssistant()

class StubHub:
    def __init__(self):
        self.sensor_id = "abc"
        self.states = {}
        self.payload_retained = {}
        self.received_at = {}
        self.combined_id = self.sensor_id
        self.registry_id = self.sensor_id
        self._last_seen_utc = None
        self.mqtt_connected = True
    def signal_for(self, suffix):
        return suffix
    @property
    def last_seen_utc(self):
        return self._last_seen_utc
    @property
    def available(self):
        if not self.mqtt_connected or self._last_seen_utc is None:
            return False
        return datetime.now(timezone.utc) - self._last_seen_utc < timedelta(
            minutes=90
        )

@pytest.fixture
def stub_hub():
    return StubHub()
