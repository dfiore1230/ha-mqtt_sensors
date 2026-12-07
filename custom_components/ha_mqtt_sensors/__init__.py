"""The HA MQTT Sensors integration."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta
import logging
from typing import Any

from homeassistant.components import mqtt
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.util import dt as dt_util

from .const import (
    CONF_AVAIL_MINUTES,
    CONF_AVAIL_TICK,
    CONF_PREFIX,
    CONF_SENSOR_ID,
    DEFAULT_AVAIL_MINUTES,
    DEFAULT_AVAIL_TICK,
    DEFAULT_PREFIX,
    DOMAIN,
    KNOWN_TOPICS,
    MAX_PAYLOAD_LENGTH,
    PLATFORMS,
    SIG_UPDATE,
    SUFFIX_AVAILABILITY,
    TOPIC_TIME,
)
from .util import parse_datetime_utc

_LOGGER = logging.getLogger(__name__)

type MqttSensorsConfigEntry = ConfigEntry[MqttHub]


async def async_setup_entry(
    hass: HomeAssistant, entry: MqttSensorsConfigEntry
) -> None:
    """Set up a sensor from a config entry."""
    hub = MqttHub(hass, entry)
    await hub.async_setup()
    entry.runtime_data = hub
    entry.async_on_unload(entry.add_update_listener(_update_listener))
    entry.async_on_unload(hub.async_unload)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)


async def async_unload_entry(
    hass: HomeAssistant, entry: MqttSensorsConfigEntry
) -> bool:
    """Unload a sensor config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def _update_listener(
    hass: HomeAssistant, entry: MqttSensorsConfigEntry
) -> None:
    """Reload an updated config entry."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_migrate_entry(
    hass: HomeAssistant, entry: ConfigEntry
) -> bool:
    """Migrate an HA MQTT Sensors config entry."""
    from .config_flow import async_migrate_entry as migrate_entry

    return await migrate_entry(hass, entry)


class MqttHub:
    """Subscribe to and cache one rtl_433 sensor's MQTT state."""

    def __init__(
        self, hass: HomeAssistant, entry: MqttSensorsConfigEntry
    ) -> None:
        """Initialize the hub."""
        self.hass = hass
        self.entry = entry
        self.sensor_id = str(entry.data[CONF_SENSOR_ID])
        self.prefix = str(
            entry.options.get(
                CONF_PREFIX, entry.data.get(CONF_PREFIX, DEFAULT_PREFIX)
            )
        )
        # Config-entry unique IDs created by old versions include the prefix.
        # Never recompute them when an option changes: registry identity must
        # survive a prefix change.
        self.registry_id = str(entry.unique_id or self.sensor_id)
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
            entry.options.get(CONF_AVAIL_TICK, DEFAULT_AVAIL_TICK)
        )

    async def async_setup(self) -> None:
        """Subscribe to MQTT and start availability updates."""
        if not await mqtt.async_wait_for_mqtt_client(self.hass):
            raise ConfigEntryNotReady("The MQTT client is not available")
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
        """Unsubscribe from MQTT and timers."""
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
        """Handle an MQTT update."""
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
        async_dispatcher_send(
            self.hass, self._signal_name(suffix), payload
        )

        # Retained messages restore the displayed state, but say nothing
        # about whether the device is alive now unless rtl_433 provided a
        # trustworthy sensor timestamp in the retained `time` field.
        if not retained:
            self._last_seen_utc = dt_util.utcnow()
            self._mqtt_connected = True
        elif suffix == TOPIC_TIME:
            reported_at = parse_datetime_utc(self.hass, payload)
            if reported_at is not None:
                if (
                    self._last_seen_utc is None
                    or reported_at > self._last_seen_utc
                ):
                    self._last_seen_utc = reported_at
            else:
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
        """Handle MQTT connection changes."""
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
        """Periodically update availability."""
        async_dispatcher_send(
            self.hass, self._signal_name(SUFFIX_AVAILABILITY), "tick"
        )

    def signal_for(self, suffix: str) -> str:
        """Return the dispatcher signal for an MQTT field."""
        return f"{SIG_UPDATE}_{self.entry.entry_id}_{suffix}"

    def _signal_name(self, suffix: str) -> str:
        return self.signal_for(suffix)

    @property
    def base_topic(self) -> str:
        """Return the subscribed base topic."""
        return self._base

    @property
    def last_seen_utc(self) -> datetime | None:
        """Return the last fresh reception time."""
        return self._last_seen_utc

    @property
    def mqtt_connected(self) -> bool:
        """Return whether the MQTT client is connected."""
        return self._mqtt_connected

    @property
    def available(self) -> bool:
        """Return whether the MQTT-connected sensor is within its timeout."""
        if not self._mqtt_connected or self._last_seen_utc is None:
            return False
        minutes = int(
            self.entry.options.get(CONF_AVAIL_MINUTES, DEFAULT_AVAIL_MINUTES)
        )
        return (dt_util.utcnow() - self._last_seen_utc) < timedelta(
            minutes=minutes
        )
