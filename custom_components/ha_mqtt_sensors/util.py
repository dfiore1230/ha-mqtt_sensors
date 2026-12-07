"""Utility helpers for HA MQTT Sensors."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from .const import DEFAULT_PREFIX


class InvalidConfiguration(ValueError):
    """Raised when an MQTT identifier is unsafe."""


def validate_sensor_id(value: Any) -> str:
    """Validate and normalize a sensor ID."""
    sensor_id = str(value).strip()
    if not sensor_id:
        raise InvalidConfiguration("sensor_id_empty")
    if any(char in sensor_id for char in ("/", "+", "#", "\0")):
        raise InvalidConfiguration("sensor_id_invalid")
    if len(sensor_id) > 128:
        raise InvalidConfiguration("sensor_id_too_long")
    return sensor_id


def validate_topic_prefix(value: Any) -> str:
    """Validate and normalize an MQTT topic prefix."""
    prefix = str(DEFAULT_PREFIX if value is None else value).strip()
    if not prefix:
        raise InvalidConfiguration("topic_prefix_empty")
    if any(char in prefix for char in ("+", "#", "\0")):
        raise InvalidConfiguration("topic_prefix_invalid")
    if prefix.startswith("/") or prefix.endswith("/") or "//" in prefix:
        raise InvalidConfiguration("topic_prefix_invalid")
    if len(prefix.encode()) > 4096:
        raise InvalidConfiguration("topic_prefix_too_long")
    return prefix


def parse_datetime_utc(hass: HomeAssistant, value: str | None) -> datetime | None:
    """Parse an ISO timestamp or rtl_433's documented naïve UTC timestamp."""
    if not value:
        return None

    parsed = dt_util.parse_datetime(value)
    if parsed is not None:
        try:
            return dt_util.as_utc(
                parsed if parsed.tzinfo is not None else parsed.replace(tzinfo=dt_util.UTC)
            )
        except (TypeError, ValueError):
            return None

    try:
        parsed = datetime.strptime(value, "%Y-%m-%d %H:%M:%S")
    except (TypeError, ValueError):
        return None

    # rtl_433 is documented with -M utc for this integration. Treat its
    # timezone-less format as UTC rather than silently applying HA's zone.
    return dt_util.as_utc(parsed.replace(tzinfo=dt_util.UTC))


def bool_payload(value: Any) -> bool | None:
    """Return a normalized boolean from a common MQTT payload."""
    if isinstance(value, bool):
        return value
    normalized = str(value).strip().lower()
    if normalized in {"1", "true", "on", "open", "yes"}:
        return True
    if normalized in {"0", "false", "off", "closed", "close", "no"}:
        return False
    return None


def parse_int(value: Any) -> int | None:
    """Parse decimal or Python-style prefixed integer payloads."""
    if value is None:
        return None
    try:
        return int(str(value).strip(), 0)
    except (TypeError, ValueError):
        return None
