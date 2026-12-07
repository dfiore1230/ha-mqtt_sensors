import asyncio

from custom_components.ha_mqtt_sensors import config_flow
from custom_components.ha_mqtt_sensors.const import (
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


def test_options_flow_changes_device_type(hass):
    entry = ConfigEntry(data={}, options={CONF_DEVICE_TYPE: DEFAULT_DEVICE_TYPE})
    hass._config_entry = entry
    handler = config_flow.ConfigFlow.async_get_options_flow(entry)
    handler.hass = hass
    handler.handler = entry.entry_id

    result = asyncio.run(handler.async_step_init())
    assert result["type"] == "form"
    assert CONF_DEVICE_TYPE in result["data_schema"].schema

    result2 = asyncio.run(handler.async_step_init({CONF_DEVICE_TYPE: "door"}))
    assert result2["type"] == "create_entry"
    assert result2["data"][CONF_DEVICE_TYPE] == "door"
    assert CONF_NAME not in result2["data"]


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

    hass.config_entries.async_update_entry = update

    assert asyncio.run(config_flow.async_migrate_entry(hass, entry)) is True
    assert entry.version == 4
    assert entry.unique_id == "sensors_345_abc123"
    assert entry.options[CONF_SENSOR_SOURCE] == SENSOR_SOURCE_INTERNAL
    assert CONF_USE_EXTERNAL not in entry.options
    assert CONF_USE_INTERNAL not in entry.options
    assert calls
