"""The HA MQTT Sensors hub integration."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta
import logging
from types import MappingProxyType
from typing import Any

from homeassistant.components import mqtt
from homeassistant.config_entries import ConfigEntry, ConfigSubentry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.util import dt as dt_util

from .const import (
    CONF_AUTO_DISCOVERY,
    CONF_AVAIL_MINUTES,
    CONF_AVAIL_TICK,
    CONF_DEVICE_TYPE,
    CONF_NAME,
    CONF_PREFIX,
    CONF_SENSOR_ID,
    CONF_SENSOR_SOURCE,
    DEFAULT_AUTO_DISCOVERY,
    DEFAULT_AVAIL_MINUTES,
    DEFAULT_AVAIL_TICK,
    DEFAULT_DEVICE_TYPE,
    DEFAULT_PREFIX,
    DEFAULT_SENSOR_SOURCE,
    DOMAIN,
    KNOWN_TOPICS,
    MAX_PAYLOAD_LENGTH,
    PLATFORMS,
    SIG_UPDATE,
    SUBENTRY_TYPE_SENSOR,
    SUFFIX_AVAILABILITY,
    TOPIC_TIME,
)
from .util import parse_datetime_utc, validate_sensor_id

_LOGGER = logging.getLogger(__name__)

type MqttSensorsConfigEntry = ConfigEntry[MqttSensorManager]


async def async_setup_entry(
    hass: HomeAssistant, entry: MqttSensorsConfigEntry
) -> None:
    """Set up the HA MQTT Sensors hub."""
    manager = MqttSensorManager(hass, entry)
    await manager.async_setup()
    entry.runtime_data = manager
    entry.async_on_unload(entry.add_update_listener(_update_listener))
    entry.async_on_unload(manager.async_unload)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)


async def async_unload_entry(
    hass: HomeAssistant, entry: MqttSensorsConfigEntry
) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def _update_listener(
    hass: HomeAssistant, entry: MqttSensorsConfigEntry
) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_migrate_entry(
    hass: HomeAssistant, entry: ConfigEntry
) -> bool:
    from .config_flow import async_migrate_entry as migrate_entry

    return await migrate_entry(hass, entry)


class MqttSensorManager:
    """Manage all rtl_433 sensor subentries and optional discovery."""

    def __init__(
        self, hass: HomeAssistant, entry: MqttSensorsConfigEntry
    ) -> None:
        self.hass = hass
        self.entry = entry
        self.hubs: dict[str, MqttHub] = {}
        self._unsub_discovery: Callable[[], None] | None = None
        self._pending_ids: set[str] = set()

    async def async_setup(self) -> None:
        if not await mqtt.async_wait_for_mqtt_client(self.hass):
            raise ConfigEntryNotReady("The MQTT client is not available")
        for subentry in self.entry.get_subentries_of_type(SUBENTRY_TYPE_SENSOR):
            hub = MqttHub(self.hass, self.entry, subentry)
            await hub.async_setup()
            self.hubs[subentry.subentry_id] = hub
        if self.auto_discovery:
            self._unsub_discovery = await mqtt.async_subscribe(
                self.hass,
                f"{self.prefix}/+/id",
                self._discovery_message,
                qos=0,
            )

    @callback
    def async_unload(self) -> None:
        if self._unsub_discovery is not None:
            self._unsub_discovery()
            self._unsub_discovery = None
        for hub in self.hubs.values():
            hub.async_unload()
        self.hubs.clear()

    @property
    def auto_discovery(self) -> bool:
        return bool(
            self.entry.options.get(
                CONF_AUTO_DISCOVERY, DEFAULT_AUTO_DISCOVERY
            )
        )

    @property
    def prefix(self) -> str:
        return str(
            self.entry.options.get(CONF_PREFIX, DEFAULT_PREFIX)
        )

    @callback
    def _discovery_message(self, msg: mqtt.ReceiveMessage) -> None:
        prefix = f"{self.prefix}/"
        if not msg.topic.startswith(prefix) or not msg.topic.endswith("/id"):
            return
        sensor_id = msg.topic[len(prefix) : -len("/id")]
        try:
            sensor_id = validate_sensor_id(sensor_id)
        except ValueError:
            return
        if self._sensor_exists(sensor_id) or sensor_id in self._pending_ids:
            return
        self._pending_ids.add(sensor_id)
        name = f"Sensor {sensor_id}"
        data = {
            CONF_SENSOR_ID: sensor_id,
            CONF_NAME: name,
            CONF_DEVICE_TYPE: DEFAULT_DEVICE_TYPE,
            CONF_SENSOR_SOURCE: DEFAULT_SENSOR_SOURCE,
        }
        self.hass.config_entries.async_add_subentry(
            self.entry,
            ConfigSubentry(
                data=MappingProxyType(data),
                subentry_type=SUBENTRY_TYPE_SENSOR,
                title=name,
                unique_id=sensor_id,
            ),
        )
        _LOGGER.info("Discovered rtl_433 sensor %s on %s", sensor_id, self.prefix)

    def _sensor_exists(self, sensor_id: str) -> bool:
        return any(
            subentry.unique_id == sensor_id
            for subentry in self.entry.get_subentries_of_type(
                SUBENTRY_TYPE_SENSOR
            )
        )


class MqttHub:
    """Subscribe to and cache one rtl_433 sensor subentry."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: MqttSensorsConfigEntry,
        subentry: ConfigSubentry | None = None,
    ) -> None:
        if subentry is None:
            legacy_data = {**entry.data, **entry.options}
            legacy_data.setdefault(
                "registry_id",
                str(
                    entry.unique_id
                    or legacy_data.get(CONF_SENSOR_ID)
                    or entry.entry_id
                ),
            )
            subentry = ConfigSubentry(
                data=MappingProxyType(legacy_data),
                subentry_type=SUBENTRY_TYPE_SENSOR,
                title=str(
                    legacy_data.get(CONF_NAME)
                    or legacy_data.get(CONF_SENSOR_ID)
                    or "Sensor"
                ),
                unique_id=str(
                    legacy_data.get(CONF_SENSOR_ID) or entry.entry_id
                ),
                subentry_id=f"legacy-{entry.entry_id}",
            )
        self.hass = hass
        self.entry = entry
        self.subentry = subentry
        self.config = dict(subentry.data)
        self.sensor_id = str(self.config[CONF_SENSOR_ID])
        self.prefix = str(
            self.config.get(
                CONF_PREFIX, entry.options.get(CONF_PREFIX, DEFAULT_PREFIX)
            )
        )
        self.registry_id = str(
            self.config.get("registry_id")
            or subentry.unique_id
            or self.sensor_id
        )
        self.combined_id = self.registry_id
        self._base = f"{self.prefix}/{self.sensor_id}"
        self.states: dict[str, str] = {}
        self.payload_retained: dict[str, bool] = {}
        self.received_at: dict[str, datetime] = {}
        self._unsub_mqtt: Callable[[], None] | None = None
        self._unsub_connection: Callable[[], None] | None = None
        self._unsub_timer: Callable[[], None] | None = None
        self._last_seen_utc: datetime | None = None
        self._mqtt_connected = False
        self._tick_seconds = int(
            self.config.get(
                CONF_AVAIL_TICK,
                entry.options.get(CONF_AVAIL_TICK, DEFAULT_AVAIL_TICK),
            )
        )

    async def async_setup(self) -> None:
        self._mqtt_connected = mqtt.is_connected(self.hass)
        self._unsub_connection = mqtt.async_subscribe_connection_status(
            self.hass, self._connection_status
        )
        self._unsub_mqtt = await mqtt.async_subscribe(
            self.hass, f"{self._base}/+", self._message_received, qos=0
        )
        self._unsub_timer = async_track_time_interval(
            self.hass,
            self._availability_tick,
            timedelta(seconds=self._tick_seconds),
        )

    @callback
    def async_unload(self) -> None:
        for remover in (
            self._unsub_mqtt,
            self._unsub_connection,
            self._unsub_timer,
        ):
            if remover is not None:
                remover()
        self._unsub_mqtt = None
        self._unsub_connection = None
        self._unsub_timer = None

    @callback
    def _message_received(self, msg: mqtt.ReceiveMessage) -> None:
        if not msg.topic.startswith(f"{self._base}/"):
            return
        suffix = msg.topic[len(self._base) + 1 :]
        if suffix not in KNOWN_TOPICS:
            _LOGGER.debug("Ignoring unknown MQTT suffix %s on %s", suffix, msg.topic)
            return
        payload = msg.payload
        if isinstance(payload, bytes):
            try:
                payload = payload.decode("utf-8")
            except UnicodeDecodeError:
                _LOGGER.warning("Ignoring non-UTF-8 payload on %s", msg.topic)
                return
        payload = str(payload).strip()
        if len(payload) > MAX_PAYLOAD_LENGTH:
            _LOGGER.warning("Ignoring oversized MQTT payload on %s", msg.topic)
            return

        self.states[suffix] = payload
        retained = bool(getattr(msg, "retain", False))
        self.payload_retained[suffix] = retained
        self.received_at[suffix] = dt_util.utcnow()
        async_dispatcher_send(self.hass, self._signal_name(suffix), payload)

        if not retained:
            self._last_seen_utc = dt_util.utcnow()
            self._mqtt_connected = True
        elif suffix == TOPIC_TIME:
            reported_at = parse_datetime_utc(self.hass, payload)
            if reported_at is not None and (
                self._last_seen_utc is None
                or reported_at > self._last_seen_utc
            ):
                self._last_seen_utc = reported_at
            elif reported_at is None:
                _LOGGER.warning(
                    "Ignoring invalid retained timestamp on %s", msg.topic
                )
        if not retained or (
            suffix == TOPIC_TIME and self._last_seen_utc is not None
        ):
            async_dispatcher_send(
                self.hass, self._signal_name(SUFFIX_AVAILABILITY), "tick"
            )

    @callback
    def _connection_status(self, connected: bool) -> None:
        changed = self._mqtt_connected != connected
        self._mqtt_connected = connected
        if changed:
            _LOGGER.info(
                "MQTT connection %s for %s",
                "restored" if connected else "lost",
                self._base,
            )
        async_dispatcher_send(
            self.hass, self._signal_name(SUFFIX_AVAILABILITY), "tick"
        )

    @callback
    def _availability_tick(self, _now: datetime) -> None:
        async_dispatcher_send(
            self.hass, self._signal_name(SUFFIX_AVAILABILITY), "tick"
        )

    def signal_for(self, suffix: str) -> str:
        return (
            f"{SIG_UPDATE}_{self.entry.entry_id}_"
            f"{self.subentry.subentry_id}_{suffix}"
        )

    def _signal_name(self, suffix: str) -> str:
        return self.signal_for(suffix)

    @property
    def base_topic(self) -> str:
        return self._base

    @property
    def last_seen_utc(self) -> datetime | None:
        return self._last_seen_utc

    @property
    def mqtt_connected(self) -> bool:
        return self._mqtt_connected

    @property
    def available(self) -> bool:
        if not self._mqtt_connected or self._last_seen_utc is None:
            return False
        minutes = int(
            self.config.get(
                CONF_AVAIL_MINUTES,
                self.entry.options.get(
                    CONF_AVAIL_MINUTES, DEFAULT_AVAIL_MINUTES
                ),
            )
        )
        return (dt_util.utcnow() - self._last_seen_utc) < timedelta(
            minutes=minutes
        )
