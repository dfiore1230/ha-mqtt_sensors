"""Sensor platform for HA MQTT Sensors."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from homeassistant.components.sensor import (
    RestoreSensor,
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity
from homeassistant.util import dt as dt_util

from . import MqttHub, MqttSensorsConfigEntry
from .const import (
    CONF_NAME,
    DOMAIN,
    SUFFIX_AVAILABILITY,
    TOPIC_CHANNEL,
    TOPIC_EVENT,
    TOPIC_HEARTBEAT,
    TOPIC_ID,
    TOPIC_MIC,
    TOPIC_RSSI,
    TOPIC_STATE,
    TOPIC_TIME,
)
from .util import parse_datetime_utc

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: MqttSensorsConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up sensor entities."""
    manager = entry.runtime_data
    for subentry_id, hub in manager.hubs.items():
        base_name = hub.config[CONF_NAME]
        device_info = DeviceInfo(
            identifiers={(DOMAIN, hub.registry_id)},
            name=base_name,
            manufacturer="rtl_433",
            model="345 MHz receiver",
        )
        async_add_entities(
            [
            LastSeenSensor(hub, entry, device_info, "Last seen", "last_seen"),
            IntTopicSensor(
                hub, entry, device_info, "Event", TOPIC_EVENT, diagnostic=True
            ),
            IntTopicSensor(
                hub, entry, device_info, "Channel", TOPIC_CHANNEL, diagnostic=True
            ),
            IntTopicSensor(
                hub,
                entry,
                device_info,
                "Heartbeat",
                TOPIC_HEARTBEAT,
                diagnostic=True,
            ),
            SignalStrengthSensor(
                hub, entry, device_info, "RSSI", TOPIC_RSSI
            ),
            TextTopicSensor(
                hub,
                entry,
                device_info,
                "State text",
                TOPIC_STATE,
                diagnostic=True,
            ),
            TextTopicSensor(
                hub, entry, device_info, "MIC", TOPIC_MIC, diagnostic=True
            ),
            TextTopicSensor(
                hub, entry, device_info, "Sensor ID", TOPIC_ID, diagnostic=True
            ),
            ],
            config_subentry_id=subentry_id,
        )


class _BaseSensor(RestoreEntity, SensorEntity):
    """Base MQTT topic sensor."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(
        self,
        hub: MqttHub,
        entry: ConfigEntry,
        device_info: DeviceInfo,
        name: str,
        unique_suffix: str,
        *,
        diagnostic: bool = False,
    ) -> None:
        """Initialize the entity."""
        self._hub = hub
        self._entry = entry
        self._attr_translation_key = unique_suffix.replace("-", "_")
        self._attr_unique_id = f"{hub.registry_id}_{unique_suffix}"
        self._attr_device_info = device_info
        self._attr_entity_category = (
            EntityCategory.DIAGNOSTIC if diagnostic else None
        )
        self._subscribed_suffix = unique_suffix

    async def async_added_to_hass(self) -> None:
        """Restore state and subscribe to updates."""
        await super().async_added_to_hass()
        last = await self.async_get_last_state()
        if last is not None and last.state not in {"unknown", "unavailable"}:
            self._restore_state(last.state)

        @callback
        def update(_payload: Any) -> None:
            self.async_write_ha_state()

        self.async_on_remove(
            async_dispatcher_connect(
                self.hass, self._hub.signal_for(self._subscribed_suffix), update
            )
        )
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass,
                self._hub.signal_for(SUFFIX_AVAILABILITY),
                update,
            )
        )

    def _restore_state(self, state: str) -> None:
        """Restore the topic value."""
        self._hub.states.setdefault(self._subscribed_suffix, state)

    @property
    def available(self) -> bool:
        """Return whether fresh device data is available."""
        return self._hub.available


class LastSeenSensor(RestoreSensor):
    """Sensor timestamp of the most recently reported payload."""

    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_has_entity_name = True
    _attr_translation_key = "last_seen"
    _attr_should_poll = False

    def __init__(
        self,
        hub: MqttHub,
        entry: ConfigEntry,
        device_info: DeviceInfo,
        name: str,
        unique_suffix: str = "last_seen",
    ) -> None:
        """Initialize the timestamp sensor."""
        self._hub = hub
        self._entry = entry
        self._attr_unique_id = f"{hub.registry_id}_{unique_suffix}"
        self._attr_device_info = device_info

    async def async_added_to_hass(self) -> None:
        """Restore and subscribe to time updates."""
        await super().async_added_to_hass()
        restored = await self.async_get_last_sensor_data()
        if restored is not None and restored.native_value is not None:
            self._hub.states.setdefault(TOPIC_TIME, str(restored.native_value))

        @callback
        def update(_payload: Any) -> None:
            self.async_write_ha_state()

        self.async_on_remove(
            async_dispatcher_connect(
                self.hass, self._hub.signal_for(TOPIC_TIME), update
            )
        )
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass,
                self._hub.signal_for(SUFFIX_AVAILABILITY),
                update,
            )
        )

    @property
    def native_value(self) -> datetime | None:
        """Return the sensor's reported timestamp."""
        parsed = parse_datetime_utc(self.hass, self._hub.states.get(TOPIC_TIME))
        if parsed is None:
            return None
        now = dt_util.utcnow()
        return min(parsed, now)

    @property
    def available(self) -> bool:
        """Return whether fresh device data is available."""
        return self._hub.available


class IntTopicSensor(_BaseSensor):
    """Integer MQTT topic sensor."""

    def __init__(
        self,
        hub: MqttHub,
        entry: ConfigEntry,
        device_info: DeviceInfo,
        name: str,
        topic_suffix: str,
        *,
        diagnostic: bool = False,
    ) -> None:
        """Initialize the integer sensor."""
        super().__init__(
            hub,
            entry,
            device_info,
            name,
            topic_suffix,
            diagnostic=diagnostic,
        )
        self._topic_suffix = topic_suffix

    @property
    def native_value(self) -> int | float | None:
        """Return an integer from the MQTT payload."""
        value = self._hub.states.get(self._topic_suffix)
        if value is None:
            return None
        try:
            return int(value, 0)
        except (TypeError, ValueError):
            return None


class SignalStrengthSensor(IntTopicSensor):
    """Signal strength sensor."""

    _attr_device_class = SensorDeviceClass.SIGNAL_STRENGTH
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_native_unit_of_measurement = "dB"
    _attr_state_class = SensorStateClass.MEASUREMENT

    @property
    def native_value(self) -> float | None:
        """Return a decimal-capable RSSI value."""
        value = self._hub.states.get(self._topic_suffix)
        if value is None:
            return None
        try:
            return float(value)
        except (TypeError, ValueError):
            return None


class TextTopicSensor(_BaseSensor):
    """Text MQTT topic sensor."""

    def __init__(
        self,
        hub: MqttHub,
        entry: ConfigEntry,
        device_info: DeviceInfo,
        name: str,
        topic_suffix: str,
        *,
        diagnostic: bool = False,
    ) -> None:
        """Initialize the text sensor."""
        super().__init__(
            hub,
            entry,
            device_info,
            name,
            topic_suffix,
            diagnostic=diagnostic,
        )
        self._topic_suffix = topic_suffix

    @property
    def native_value(self) -> str | None:
        """Return the text MQTT payload."""
        return self._hub.states.get(self._topic_suffix)
