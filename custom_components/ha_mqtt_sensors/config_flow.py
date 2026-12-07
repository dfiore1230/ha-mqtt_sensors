"""Config flow for HA MQTT Sensors."""

from __future__ import annotations

from typing import Any

from homeassistant import config_entries
from homeassistant.components import mqtt
from homeassistant.config_entries import ConfigEntry, ConfigFlowResult
from homeassistant.const import CONF_NAME
from homeassistant.core import HomeAssistant
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    SelectSelector,
    SelectSelectorConfig,
    TextSelector,
)
import probatio

from .const import (
    CONF_AVAIL_MINUTES,
    CONF_AVAIL_TICK,
    CONF_DEVICE_TYPE,
    CONF_PREFIX,
    CONF_SENSOR_ID,
    CONF_SENSOR_SOURCE,
    CONF_USE_EXTERNAL,
    CONF_USE_INTERNAL,
    DEFAULT_AVAIL_MINUTES,
    DEFAULT_AVAIL_TICK,
    DEFAULT_DEVICE_TYPE,
    DEFAULT_PREFIX,
    DEFAULT_SENSOR_SOURCE,
    DEVICE_TYPES,
    DOMAIN,
    SENSOR_SOURCE_EXTERNAL,
    SENSOR_SOURCE_INTERNAL,
    SENSOR_SOURCES,
)
from .util import (
    InvalidConfiguration,
    validate_sensor_id,
    validate_topic_prefix,
)


def _schema(
    defaults: dict[str, Any] | None = None,
    *,
    include_identity: bool = True,
    include_name: bool = True,
) -> probatio.Schema:
    """Build a config/options schema with shared validation."""
    defaults = defaults or {}
    schema: dict[Any, Any] = {}
    if include_identity:
        schema[
            probatio.Required(
                CONF_SENSOR_ID,
                description={
                    "suggested_value": defaults.get(CONF_SENSOR_ID, "")
                },
            )
        ] = TextSelector()
    if include_name:
        schema[
            probatio.Optional(
                CONF_NAME,
                default=defaults.get(CONF_NAME, ""),
                description={"suggested_value": defaults.get(CONF_NAME, "")},
            )
        ] = TextSelector()
    schema.update(
        {
            probatio.Optional(
                CONF_PREFIX,
                default=defaults.get(CONF_PREFIX, DEFAULT_PREFIX),
            ): TextSelector(),
            probatio.Optional(
                CONF_DEVICE_TYPE,
                default=defaults.get(CONF_DEVICE_TYPE, DEFAULT_DEVICE_TYPE),
            ): SelectSelector(
                SelectSelectorConfig(
                    options=list(DEVICE_TYPES),
                    translation_key="device_type",
                )
            ),
            probatio.Optional(
                CONF_AVAIL_MINUTES,
                default=defaults.get(
                    CONF_AVAIL_MINUTES, DEFAULT_AVAIL_MINUTES
                ),
            ): NumberSelector(
                NumberSelectorConfig(min=1, max=10080, step=1)
            ),
            probatio.Optional(
                CONF_AVAIL_TICK,
                default=defaults.get(CONF_AVAIL_TICK, DEFAULT_AVAIL_TICK),
            ): NumberSelector(
                NumberSelectorConfig(min=5, max=3600, step=1)
            ),
            probatio.Required(
                CONF_SENSOR_SOURCE,
                default=defaults.get(
                    CONF_SENSOR_SOURCE, DEFAULT_SENSOR_SOURCE
                ),
            ): SelectSelector(
                SelectSelectorConfig(
                    options=list(SENSOR_SOURCES),
                    translation_key="sensor_source",
                )
            ),
        }
    )
    return probatio.Schema(schema)


def _validate(
    user_input: dict[str, Any], *, include_identity: bool = True
) -> dict[str, Any]:
    """Normalize config input and raise field-specific errors."""
    normalized = dict(user_input)
    if include_identity:
        normalized[CONF_SENSOR_ID] = validate_sensor_id(
            user_input[CONF_SENSOR_ID]
        )
    normalized[CONF_PREFIX] = validate_topic_prefix(
        user_input.get(CONF_PREFIX, DEFAULT_PREFIX)
    )
    normalized[CONF_NAME] = str(user_input.get(CONF_NAME) or "").strip()
    return normalized


class ConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow."""

    VERSION = 4

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle a user-initiated flow."""
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                values = _validate(user_input)
            except InvalidConfiguration as err:
                errors[
                    CONF_SENSOR_ID
                    if str(err).startswith("sensor_id")
                    else CONF_PREFIX
                ] = str(err)
            else:
                sensor_id = values[CONF_SENSOR_ID]
                if self._has_sensor_entry(sensor_id):
                    return self.async_abort(reason="already_configured")
                if not await mqtt.async_wait_for_mqtt_client(self.hass):
                    errors["base"] = "mqtt_unavailable"
                else:
                    await self.async_set_unique_id(sensor_id)
                    self._abort_if_unique_id_configured()
                    return self.async_create_entry(
                        title=values[CONF_NAME]
                        or f"MQTT Sensor {sensor_id}",
                        data=self._entry_data(values),
                        options=self._entry_options(values),
                    )

        return self.async_show_form(
            step_id="user",
            data_schema=_schema(),
            errors=errors,
        )

    async def async_step_mqtt(
        self, discovery_info: Any
    ) -> ConfigFlowResult:
        """Handle a sensor found on the default rtl_433 topic."""
        topic = str(discovery_info.topic)
        parts = topic.split("/")
        if len(parts) < 3 or parts[-1] != "id":
            return self.async_abort(reason="not_supported")

        sensor_id = parts[-2]
        prefix = "/".join(parts[:-2])
        try:
            sensor_id = validate_sensor_id(sensor_id)
            prefix = validate_topic_prefix(prefix)
        except InvalidConfiguration:
            return self.async_abort(reason="not_supported")
        if self._has_sensor_entry(sensor_id):
            return self.async_abort(reason="already_configured")

        await self.async_set_unique_id(sensor_id)
        self._abort_if_unique_id_configured()
        self.context["title_placeholders"] = {"name": sensor_id}
        self._discovery_defaults = {
            CONF_SENSOR_ID: sensor_id,
            CONF_NAME: f"Sensor {sensor_id}",
            CONF_PREFIX: prefix,
        }
        return await self.async_step_discovery_confirm()

    async def async_step_discovery_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Confirm or customize a discovered sensor."""
        defaults = self._discovery_defaults
        if user_input is not None:
            combined = defaults | user_input
            return await self.async_step_user(combined)
        return self.async_show_form(
            step_id="discovery_confirm",
            data_schema=_schema(defaults),
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Update setup values without changing the sensor identity."""
        entry = self._get_reconfigure_entry()
        defaults = {**entry.data, **entry.options}
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                values = _validate(
                    user_input, include_identity=False
                )
            except InvalidConfiguration as err:
                errors[CONF_PREFIX] = str(err)
            else:
                if not await mqtt.async_wait_for_mqtt_client(self.hass):
                    errors["base"] = "mqtt_unavailable"
                else:
                    return self.async_update_and_abort(
                        entry,
                        data_updates={
                            CONF_NAME: values[CONF_NAME]
                            or entry.data[CONF_NAME]
                        },
                        options={
                            **entry.options,
                            **self._entry_options(values),
                        },
                    )
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=_schema(defaults, include_identity=False),
            errors=errors,
        )

    @staticmethod
    def async_get_options_flow(
        config_entry: ConfigEntry,
    ) -> OptionsFlowHandler:
        """Return the options flow."""
        return OptionsFlowHandler(config_entry)

    def _has_sensor_entry(self, sensor_id: str) -> bool:
        """Return whether an old or new entry already owns this sensor."""
        return any(
            entry.data.get(CONF_SENSOR_ID) == sensor_id
            for entry in self.hass.config_entries.async_entries(DOMAIN)
        )

    @staticmethod
    def _entry_data(values: dict[str, Any]) -> dict[str, Any]:
        return {
            CONF_SENSOR_ID: values[CONF_SENSOR_ID],
            CONF_NAME: values[CONF_NAME] or f"Sensor {values[CONF_SENSOR_ID]}",
        }

    @staticmethod
    def _entry_options(values: dict[str, Any]) -> dict[str, Any]:
        return {
            CONF_PREFIX: values.get(CONF_PREFIX, DEFAULT_PREFIX),
            CONF_DEVICE_TYPE: values.get(
                CONF_DEVICE_TYPE, DEFAULT_DEVICE_TYPE
            ),
            CONF_AVAIL_MINUTES: values.get(
                CONF_AVAIL_MINUTES, DEFAULT_AVAIL_MINUTES
            ),
            CONF_AVAIL_TICK: values.get(
                CONF_AVAIL_TICK, DEFAULT_AVAIL_TICK
            ),
            CONF_SENSOR_SOURCE: values.get(
                CONF_SENSOR_SOURCE, DEFAULT_SENSOR_SOURCE
            ),
        }


class OptionsFlowHandler(config_entries.OptionsFlow):
    """Handle integration options."""

    def __init__(self, entry: ConfigEntry) -> None:
        """Initialize the options flow."""
        self.entry = entry

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Manage HA MQTT Sensors options."""
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                values = _validate(user_input, include_identity=False)
            except InvalidConfiguration as err:
                errors[CONF_PREFIX] = str(err)
            else:
                values.pop(CONF_NAME, None)
                return self.async_create_entry(title="", data=values)

        return self.async_show_form(
            step_id="init",
            data_schema=_schema(
                {**self.entry.data, **self.entry.options},
                include_identity=False,
                include_name=False,
            ),
            errors=errors,
        )


async def async_migrate_entry(
    hass: HomeAssistant, config_entry: ConfigEntry
) -> bool:
    """Migrate old config entries."""
    if config_entry.version > ConfigFlow.VERSION:
        return False

    data = dict(config_entry.data)
    options = dict(config_entry.options)
    data.setdefault(CONF_PREFIX, options.get(CONF_PREFIX, DEFAULT_PREFIX))
    options.setdefault(CONF_PREFIX, data[CONF_PREFIX])

    if CONF_SENSOR_SOURCE not in options:
        if options.get(CONF_USE_EXTERNAL):
            options[CONF_SENSOR_SOURCE] = SENSOR_SOURCE_EXTERNAL
        elif options.get(CONF_USE_INTERNAL, True):
            options[CONF_SENSOR_SOURCE] = SENSOR_SOURCE_INTERNAL
        else:
            options[CONF_SENSOR_SOURCE] = DEFAULT_SENSOR_SOURCE
    options.pop(CONF_USE_EXTERNAL, None)
    options.pop(CONF_USE_INTERNAL, None)

    # Preserve old unique IDs. They are stable and changing them now would
    # orphan entity registry entries and automations.
    hass.config_entries.async_update_entry(
        config_entry,
        data=data,
        options=options,
        version=ConfigFlow.VERSION,
    )
    return True
