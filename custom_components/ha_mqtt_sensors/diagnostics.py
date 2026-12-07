"""Diagnostics support for HA MQTT Sensors."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from . import MqttHub
from .const import CONF_NAME

TO_REDACT = {CONF_NAME}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ConfigEntry[MqttHub]
) -> dict[str, Any]:
    """Return diagnostics for a config entry."""
    hub = entry.runtime_data
    return {
        "entry": {
            "entry_id": entry.entry_id,
            "title": "**REDACTED**",
            "version": entry.version,
            "unique_id": entry.unique_id,
            "data": async_redact_data(entry.data, TO_REDACT),
            "options": dict(entry.options),
        },
        "mqtt": {
            "base_topic": hub.base_topic,
            "connected": hub.mqtt_connected,
            "last_seen": (
                hub.last_seen_utc.isoformat() if hub.last_seen_utc else None
            ),
            "available": hub.available,
            "payloads": dict(hub.states),
            "retained": dict(hub.payload_retained),
        },
    }
