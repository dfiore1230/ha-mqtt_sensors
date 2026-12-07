import asyncio

from custom_components.ha_mqtt_sensors import config_flow
from custom_components.ha_mqtt_sensors.const import (
    CONF_AUTO_DISCOVERY,
    CONF_AVAIL_MINUTES,
    CONF_AVAIL_TICK,
    CONF_DEVICE_TYPE,
    CONF_NAME,
    CONF_PREFIX,
    CONF_SENSOR_ID,
    CONF_SENSOR_SOURCE,
    CONF_USE_EXTERNAL,
    CONF_USE_INTERNAL,
    DEFAULT_DEVICE_TYPE,
    DEFAULT_PREFIX,
    SENSOR_SOURCE_INTERNAL,
)
from homeassistant.config_entries import ConfigEntry
from types import MappingProxyType
from homeassistant.config_entries import ConfigSubentry


def test_options_flow_changes_discovery(hass):
    entry = ConfigEntry(data={}, options={CONF_DEVICE_TYPE: DEFAULT_DEVICE_TYPE})
    hass._config_entry = entry
    handler = config_flow.ConfigFlow.async_get_options_flow(entry)
    handler.hass = hass
    handler.handler = entry.entry_id

    result = asyncio.run(handler.async_step_init())
    assert result["type"] == "form"
    assert CONF_AUTO_DISCOVERY in result["data_schema"].schema

    result2 = asyncio.run(
        handler.async_step_init(
            {
                CONF_AUTO_DISCOVERY: True,
                CONF_PREFIX: DEFAULT_PREFIX,
                CONF_AVAIL_MINUTES: 90,
                CONF_AVAIL_TICK: 30,
            }
        )
    )
    assert result2["type"] == "create_entry"
    assert result2["data"][CONF_AUTO_DISCOVERY] is True


def test_options_flow_reads_entry_from_home_assistant(hass):
    entry = ConfigEntry(
        data={CONF_NAME: "Test"},
        options={CONF_DEVICE_TYPE: "door"},
    )
    hass._config_entry = entry
    handler = config_flow.ConfigFlow.async_get_options_flow(entry)
    handler.hass = hass
    handler.handler = entry.entry_id

    result = asyncio.run(handler.async_step_init())

    assert result["type"] == "form"
    assert result["data_schema"].schema


def test_migration_preserves_legacy_unique_id_and_source(hass):
    entry = ConfigEntry(
        data={
            CONF_SENSOR_ID: "abc123",
            CONF_NAME: "Test",
            CONF_PREFIX: DEFAULT_PREFIX,
        },
        options={
            CONF_USE_EXTERNAL: False,
            CONF_USE_INTERNAL: True,
        },
        version=2,
        unique_id="sensors_345_abc123",
    )
    calls = []

    def update(config_entry, **kwargs):
        calls.append((config_entry, kwargs))
        config_entry.data = kwargs["data"]
        config_entry.options = kwargs["options"]
        config_entry.version = kwargs["version"]
        config_entry.unique_id = kwargs["unique_id"]
        config_entry.title = kwargs["title"]
    def add_subentry(config_entry, subentry):
        config_entry.subentries[subentry.subentry_id] = subentry

    hass.config_entries.async_update_entry = update
    hass.config_entries.async_add_subentry = add_subentry

    assert asyncio.run(config_flow.async_migrate_entry(hass, entry)) is True
    assert entry.version == 5
    assert entry.unique_id == "ha_mqtt_sensors"
    subentry = next(iter(entry.subentries.values()))
    assert subentry.unique_id == "abc123"
    assert subentry.data[CONF_SENSOR_SOURCE] == SENSOR_SOURCE_INTERNAL
    assert subentry.data["registry_id"] == "sensors_345_abc123"
    assert calls


def test_parse_existing_mqtt_device():
    parsed = config_flow._parse_mqtt_subentry(
        {
            "device": {"name": "Front Door"},
            "components": {
                "window": {
                    "device_class": "door",
                    "state_topic": "sensors_345/702442/reed_open",
                },
                "battery": {
                    "state_topic": "sensors_345/702442/battery_ok"
                },
            },
        },
        DEFAULT_PREFIX,
    )

    assert parsed == {
        CONF_SENSOR_ID: "702442",
        CONF_NAME: "Front Door",
        CONF_DEVICE_TYPE: "door",
        CONF_SENSOR_SOURCE: SENSOR_SOURCE_INTERNAL,
    }


def test_reconfigure_updates_subentry_title(hass):
    subentry = ConfigSubentry(
        data=MappingProxyType(
            {
                CONF_SENSOR_ID: "702442",
                CONF_NAME: "Old name",
                CONF_DEVICE_TYPE: "window",
                CONF_SENSOR_SOURCE: SENSOR_SOURCE_INTERNAL,
            }
        ),
        subentry_type="sensor",
        title="Old name",
        unique_id="702442",
    )
    hub_entry = ConfigEntry(data={}, options={})
    hass._config_entry = hub_entry
    flow = config_flow.SensorSubentryFlow()
    flow.hass = hass
    flow._get_entry = lambda: hub_entry
    flow._get_reconfigure_subentry = lambda: subentry

    result = asyncio.run(
        flow.async_step_reconfigure(
            {
                CONF_NAME: "New name",
                CONF_DEVICE_TYPE: "window",
                CONF_SENSOR_SOURCE: SENSOR_SOURCE_INTERNAL,
            }
        )
    )

    assert result["type"] == "abort"
    assert subentry.title == "New name"


def test_import_skips_existing_and_unrelated_mqtt_devices(hass):
    hub_entry = ConfigEntry(data={}, options={CONF_PREFIX: DEFAULT_PREFIX})
    hub_entry.subentries = {
        "existing": ConfigSubentry(
            data=MappingProxyType({CONF_SENSOR_ID: "702442"}),
            subentry_type="sensor",
            title="Existing",
            unique_id="702442",
            subentry_id="existing",
        )
    }
    mqtt_entry = ConfigEntry(
        data={},
        options={},
        entry_id="mqtt1",
        subentries={},
    )
    mqtt_entry.subentries = {
        "existing": ConfigSubentry(
            data=MappingProxyType(
                {
                    "device": {"name": "Existing"},
                    "components": {
                        "a": {
                            "state_topic": "sensors_345/702442/reed_open"
                        }
                    },
                }
            ),
            subentry_type="device",
            title="Existing",
            subentry_id="existing",
        ),
        "new": ConfigSubentry(
            data=MappingProxyType(
                {
                    "device": {"name": "New Window"},
                    "components": {
                        "a": {
                            "device_class": "window",
                            "state_topic": "sensors_345/1001503/reed_open",
                        }
                    },
                }
            ),
            subentry_type="device",
            title="New Window",
            subentry_id="new",
        ),
        "other": ConfigSubentry(
            data=MappingProxyType(
                {
                    "device": {"name": "Other"},
                    "components": {
                        "a": {"state_topic": "other/123/state"}
                    },
                }
            ),
            subentry_type="device",
            title="Other",
            subentry_id="other",
        ),
    }
    hass.config_entries.async_entries = lambda domain: [mqtt_entry]
    added = []
    hass.config_entries.async_add_subentry = lambda entry, subentry: (
        added.append(subentry)
    )
    hass._config_entry = hub_entry
    handler = config_flow.OptionsFlowHandler()
    handler.hass = hass
    handler.handler = hub_entry.entry_id

    assert handler._import_mqtt_devices() == 1
    assert len(added) == 1
    assert added[0].unique_id == "1001503"
