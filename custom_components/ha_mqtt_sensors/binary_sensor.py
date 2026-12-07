"""Binary sensor platform for HA MQTT Sensors."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from . import MqttHub, MqttSensorsConfigEntry
from .const import (
    CONF_DEVICE_TYPE,
    CONF_NAME,
    CONF_SENSOR_SOURCE,
    CONTACT_CLOSED_EVENTS,
    CONTACT_CLOSED_STATES,
    CONTACT_OPEN_EVENTS,
    CONTACT_OPEN_STATES,
    DEFAULT_DEVICE_TYPE,
    DEFAULT_SENSOR_SOURCE,
    DOMAIN,
    SENSOR_SOURCE_EVENT,
    SENSOR_SOURCE_EXTERNAL,
    SENSOR_SOURCE_INTERNAL,
    SENSOR_SOURCE_STATE,
    SUFFIX_AVAILABILITY,
    TOPIC_ALARM,
    TOPIC_BATTOK,
    TOPIC_CONTACT,
    TOPIC_EVENT,
    TOPIC_REED,
    TOPIC_STATE,
    TOPIC_TAMPER,
)
from .util import bool_payload, parse_int

_LOGGER = logging.getLogger(__name__)

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: MqttSensorsConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up binary sensor entities."""
    manager = entry.runtime_data
    for subentry_id, hub in manager.hubs.items():
        base_name = hub.config[CONF_NAME]
        device_info = DeviceInfo(
            identifiers={(DOMAIN, hub.registry_id)},
            name=base_name,
            manufacturer="rtl_433",
            model="345 MHz receiver",
        )
        device_type = str(
            hub.config.get(CONF_DEVICE_TYPE, DEFAULT_DEVICE_TYPE)
        ).lower()
        device_class = {
            "door": BinarySensorDeviceClass.DOOR,
            "leak": BinarySensorDeviceClass.MOISTURE,
        }.get(device_type, BinarySensorDeviceClass.WINDOW)

        async_add_entities(
            [
            ContactEntity(
                hub,
                entry,
                device_info,
                device_type.title(),
                device_class,
                translation_key=device_type,
            ),
            TamperEntity(hub, entry, device_info, "Tamper", "tamper"),
            BatteryLowEntity(
                hub,
                entry,
                device_info,
                "Battery low",
                "battery",
                translation_key="battery_low",
            ),
            AlarmEntity(hub, entry, device_info, "Alarm", "alarm"),
            AvailabilityEntity(
                hub,
                entry,
                device_info,
                "Connectivity",
                "availability",
                translation_key="connectivity",
            ),
            ],
            config_subentry_id=subentry_id,
        )


class _BaseBinarySensor(RestoreEntity, BinarySensorEntity):
    """Base binary sensor with restored state."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(
        self,
        hub: MqttHub,
        entry: ConfigEntry,
        device_info: DeviceInfo,
        name: str,
        unique_suffix: str | None = None,
        *,
        translation_key: str | None = None,
        diagnostic: bool = False,
    ) -> None:
        """Initialize the entity."""
        self._hub = hub
        self._entry = entry

        unique_suffix = unique_suffix or translation_key or name.lower().replace(
            " ", "_"
        )
        self._attr_translation_key = translation_key or unique_suffix
        self._attr_unique_id = f"{hub.registry_id}_{unique_suffix}"
        self._attr_device_info = device_info
        self._attr_entity_category = (
            EntityCategory.DIAGNOSTIC if diagnostic else None
        )
        self._restored: bool | None = None
        self._subscribed_suffixes = tuple(
            getattr(type(self), "_subscribed_suffixes", ())
        )

    async def async_added_to_hass(self) -> None:
        """Restore and subscribe to topic updates."""
        await super().async_added_to_hass()
        if (last := await self.async_get_last_state()) is not None:
            if last.state == "on":
                self._restored = True
            elif last.state == "off":
                self._restored = False

        @callback
        def update(_payload: Any) -> None:
            self.async_write_ha_state()

        for suffix in self._subscribed_suffixes:
            self.async_on_remove(
                async_dispatcher_connect(
                    self.hass, self._hub.signal_for(suffix), update
                )
            )
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass, self._hub.signal_for(SUFFIX_AVAILABILITY), update
            )
        )

    @property
    def available(self) -> bool:
        """Return whether fresh device data is available."""
        return self._hub.available


class ContactEntity(_BaseBinarySensor):
    """Normalized contact state."""

    def __init__(
        self,
        hub: MqttHub,
        entry: ConfigEntry,
        device_info: DeviceInfo,
        name: str,
        device_class: BinarySensorDeviceClass,
        *,
        unique_suffix: str = "contact",
        translation_key: str | None = None,
    ) -> None:
        """Initialize the contact entity."""
        super().__init__(
            hub,
            entry,
            device_info,
            name,
            unique_suffix,
            translation_key=translation_key
            or {
                BinarySensorDeviceClass.DOOR: "door",
                BinarySensorDeviceClass.MOISTURE: "leak",
            }.get(device_class, "window"),
        )
        self._attr_device_class = device_class
        self._subscribed_suffixes = (
            TOPIC_CONTACT,
            TOPIC_REED,
            TOPIC_STATE,
            TOPIC_EVENT,
        )

    @property
    def is_on(self) -> bool | None:
        """Return the normalized contact state."""
        source = self._hub.config.get(
            CONF_SENSOR_SOURCE, DEFAULT_SENSOR_SOURCE
        )
        if source == SENSOR_SOURCE_EXTERNAL:
            return bool_payload(self._hub.states.get(TOPIC_CONTACT))
        if source == SENSOR_SOURCE_INTERNAL:
            return bool_payload(self._hub.states.get(TOPIC_REED))
        if source == SENSOR_SOURCE_EVENT:
            return self._event_value()
        if source == SENSOR_SOURCE_STATE:
            return self._state_value()

        values = {
            TOPIC_CONTACT: bool_payload(self._hub.states.get(TOPIC_CONTACT)),
            TOPIC_REED: bool_payload(self._hub.states.get(TOPIC_REED)),
            TOPIC_EVENT: self._event_value(),
            TOPIC_STATE: self._state_value(),
        }
        fresh = [
            (self._hub.received_at.get(suffix), suffix, value)
            for suffix, value in values.items()
            if value is not None
            and not self._hub.payload_retained.get(suffix, True)
        ]
        if fresh:
            timestamped = [item for item in fresh if item[0] is not None]
            if timestamped:
                return max(timestamped, key=lambda item: item[0])[2]
            # Retained status is authoritative for actual HA MQTT messages;
            # this fallback keeps old/custom hubs deterministic.
            return fresh[0][2]
        for suffix, value in values.items():
            if value is not None:
                return value
        return self._restored

    def _event_value(self) -> bool | None:
        code = parse_int(self._hub.states.get(TOPIC_EVENT))
        if code in CONTACT_OPEN_EVENTS:
            return True
        if code in CONTACT_CLOSED_EVENTS:
            return False
        if code is not None:
            _LOGGER.debug("Unknown event code %s", code)
        return None

    def _state_value(self) -> bool | None:
        value = str(self._hub.states.get(TOPIC_STATE) or "").lower().strip()
        if value in CONTACT_OPEN_STATES:
            return True
        if value in CONTACT_CLOSED_STATES:
            return False
        return None


class _TopicBinarySensor(_BaseBinarySensor):
    """A binary sensor backed by one MQTT field."""

    _topic_suffix: str
    _on_value: bool

    @property
    def is_on(self) -> bool | None:
        """Return normalized state for the configured topic."""
        value = bool_payload(self._hub.states.get(self._topic_suffix))
        if value is None:
            return self._restored
        return value is self._on_value


class TamperEntity(_TopicBinarySensor):
    """Tamper state."""

    _attr_device_class = BinarySensorDeviceClass.TAMPER
    _topic_suffix = TOPIC_TAMPER
    _on_value = True
    _subscribed_suffixes = (TOPIC_TAMPER,)


class BatteryLowEntity(_TopicBinarySensor):
    """Low battery state."""

    _attr_device_class = BinarySensorDeviceClass.BATTERY
    _topic_suffix = TOPIC_BATTOK
    _on_value = False
    _subscribed_suffixes = (TOPIC_BATTOK,)


class AlarmEntity(_TopicBinarySensor):
    """Alarm/problem state."""

    _attr_device_class = BinarySensorDeviceClass.PROBLEM
    _topic_suffix = TOPIC_ALARM
    _on_value = True
    _subscribed_suffixes = (TOPIC_ALARM,)


class AvailabilityEntity(_BaseBinarySensor):
    """Sensor connectivity."""

    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def available(self) -> bool:
        """Connectivity remains visible while the MQTT client is down."""
        return True

    @property
    def is_on(self) -> bool | None:
        """Return whether the sensor has sent a fresh message recently."""
        if not self._hub.mqtt_connected:
            return False
        if self._hub.last_seen_utc is None:
            return None
        return self._hub.available
