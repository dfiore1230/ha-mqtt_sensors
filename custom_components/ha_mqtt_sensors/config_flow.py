"""Config flows for the HA MQTT Sensors hub and sensor subentries."""

from __future__ import annotations

from types import MappingProxyType
from typing import Any

from homeassistant import config_entries
from homeassistant.components import mqtt
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlowResult,
    ConfigSubentry,
    ConfigSubentryFlow,
    SubentryFlowResult,
)
from homeassistant.const import CONF_NAME
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.selector import (
    BooleanSelector,
    NumberSelector,
    NumberSelectorConfig,
    SelectSelector,
    SelectSelectorConfig,
    TextSelector,
)
import probatio

from .const import (
    CONF_AUTO_DISCOVERY,
    CONF_AVAIL_MINUTES,
    CONF_AVAIL_TICK,
    CONF_DEVICE_TYPE,
    CONF_IMPORT_MQTT_DEVICES,
    CONF_PREFIX,
    CONF_SENSOR_ID,
    CONF_SENSOR_SOURCE,
    CONF_USE_EXTERNAL,
    CONF_USE_INTERNAL,
    DEFAULT_AUTO_DISCOVERY,
    DEFAULT_AVAIL_MINUTES,
    DEFAULT_AVAIL_TICK,
    DEFAULT_DEVICE_TYPE,
    DEFAULT_PREFIX,
    DEFAULT_SENSOR_SOURCE,
    DEVICE_TYPES,
    DOMAIN,
    SENSOR_SOURCE_EXTERNAL,
    SENSOR_SOURCE_EVENT,
    SENSOR_SOURCE_INTERNAL,
    SENSOR_SOURCE_STATE,
    SENSOR_SOURCES,
    SUBENTRY_TYPE_SENSOR,
)
from .util import (
    InvalidConfiguration,
    validate_sensor_id,
    validate_topic_prefix,
)


def _hub_schema(defaults: dict[str, Any] | None = None) -> probatio.Schema:
    defaults = defaults or {}
    return probatio.Schema(
        {
            probatio.Required(
                CONF_AUTO_DISCOVERY,
                default=defaults.get(
                    CONF_AUTO_DISCOVERY, DEFAULT_AUTO_DISCOVERY
                ),
            ): BooleanSelector(),
            probatio.Optional(
                CONF_IMPORT_MQTT_DEVICES, default=False
            ): BooleanSelector(),
            probatio.Required(
                CONF_PREFIX, default=defaults.get(CONF_PREFIX, DEFAULT_PREFIX)
            ): TextSelector(),
            probatio.Required(
                CONF_AVAIL_MINUTES,
                default=defaults.get(
                    CONF_AVAIL_MINUTES, DEFAULT_AVAIL_MINUTES
                ),
            ): NumberSelector(
                NumberSelectorConfig(min=1, max=10080, step=1)
            ),
            probatio.Required(
                CONF_AVAIL_TICK,
                default=defaults.get(CONF_AVAIL_TICK, DEFAULT_AVAIL_TICK),
            ): NumberSelector(
                NumberSelectorConfig(min=5, max=3600, step=1)
            ),
        }
    )


def _sensor_schema(
    defaults: dict[str, Any] | None = None, *, include_identity: bool = True
) -> probatio.Schema:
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
    schema.update(
        {
            probatio.Required(
                CONF_NAME,
                description={"suggested_value": defaults.get(CONF_NAME, "")},
            ): TextSelector(),
            probatio.Required(
                CONF_DEVICE_TYPE,
                default=defaults.get(CONF_DEVICE_TYPE, DEFAULT_DEVICE_TYPE),
            ): SelectSelector(
                SelectSelectorConfig(
                    options=list(DEVICE_TYPES),
                    translation_key="device_type",
                )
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


def _validate_hub(user_input: dict[str, Any]) -> dict[str, Any]:
    values = dict(user_input)
    values[CONF_PREFIX] = validate_topic_prefix(values[CONF_PREFIX])
    values[CONF_AUTO_DISCOVERY] = bool(values[CONF_AUTO_DISCOVERY])
    return values


def _validate_sensor(
    user_input: dict[str, Any], *, include_identity: bool = True
) -> dict[str, Any]:
    values = dict(user_input)
    if include_identity:
        values[CONF_SENSOR_ID] = validate_sensor_id(values[CONF_SENSOR_ID])
    values[CONF_NAME] = str(values.get(CONF_NAME) or "").strip()
    if not values[CONF_NAME]:
        raise InvalidConfiguration("name_empty")
    return values


class ConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle the single HA MQTT Sensors hub entry."""

    VERSION = 5

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                values = _validate_hub(user_input)
            except InvalidConfiguration as err:
                errors[CONF_PREFIX] = str(err)
            else:
                if not await mqtt.async_wait_for_mqtt_client(self.hass):
                    errors["base"] = "mqtt_unavailable"
                else:
                    values.pop(CONF_IMPORT_MQTT_DEVICES, None)
                    await self.async_set_unique_id(DOMAIN)
                    self._abort_if_unique_id_configured()
                    return self.async_create_entry(
                        title="HA MQTT Sensors",
                        data={},
                        options=values,
                    )

        return self.async_show_form(
            step_id="user",
            data_schema=_hub_schema(),
            errors=errors,
        )

    @classmethod
    @callback
    def async_get_supported_subentry_types(
        cls, config_entry: ConfigEntry
    ) -> dict[str, type[ConfigSubentryFlow]]:
        return {SUBENTRY_TYPE_SENSOR: SensorSubentryFlow}

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: ConfigEntry,
    ) -> OptionsFlowHandler:
        return OptionsFlowHandler()


class OptionsFlowHandler(config_entries.OptionsFlow):
    """Edit hub-wide discovery and availability defaults."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                values = _validate_hub(user_input)
            except InvalidConfiguration as err:
                errors[CONF_PREFIX] = str(err)
            else:
                if values.pop(CONF_IMPORT_MQTT_DEVICES, False):
                    self._import_mqtt_devices()
                return self.async_create_entry(title="", data=values)
        return self.async_show_form(
            step_id="init",
            data_schema=_hub_schema(self.config_entry.options),
            errors=errors,
        )

    def _import_mqtt_devices(self) -> int:
        """Import compatible MQTT-owned devices as HA sensor subentries."""
        entry = self.config_entry
        prefix = str(entry.options.get(CONF_PREFIX, DEFAULT_PREFIX))
        existing_ids = {
            subentry.unique_id
            for subentry in entry.get_subentries_of_type(
                SUBENTRY_TYPE_SENSOR
            )
        }
        imported = 0
        for mqtt_entry in self.hass.config_entries.async_entries("mqtt"):
            for mqtt_subentry in mqtt_entry.get_subentries_of_type("device"):
                parsed = _parse_mqtt_subentry(mqtt_subentry.data, prefix)
                if parsed is None or parsed[CONF_SENSOR_ID] in existing_ids:
                    continue
                self.hass.config_entries.async_add_subentry(
                    entry,
                    ConfigSubentry(
                        data=MappingProxyType(parsed),
                        subentry_type=SUBENTRY_TYPE_SENSOR,
                        title=parsed[CONF_NAME],
                        unique_id=parsed[CONF_SENSOR_ID],
                    ),
                )
                existing_ids.add(parsed[CONF_SENSOR_ID])
                imported += 1
        return imported


class SensorSubentryFlow(ConfigSubentryFlow):
    """Add and reconfigure one sensor beneath the hub."""

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                values = _validate_sensor(user_input)
            except InvalidConfiguration as err:
                errors[
                    CONF_SENSOR_ID
                    if str(err).startswith("sensor_id")
                    else CONF_NAME
                ] = str(err)
            else:
                if self._sensor_exists(values[CONF_SENSOR_ID]):
                    errors["base"] = "already_configured"
                else:
                    return self.async_create_entry(
                        title=values[CONF_NAME],
                        data=values,
                        unique_id=values[CONF_SENSOR_ID],
                    )
        return self.async_show_form(
            step_id="user",
            data_schema=_sensor_schema(),
            errors=errors,
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        entry = self._get_entry()
        subentry = self._get_reconfigure_subentry()
        if user_input is not None:
            try:
                values = _validate_sensor(
                    user_input, include_identity=False
                )
            except InvalidConfiguration as err:
                return self.async_show_form(
                    step_id="reconfigure",
                    data_schema=_sensor_schema(
                        subentry.data, include_identity=False
                    ),
                    errors={CONF_NAME: str(err)},
                )
            return self.async_update_and_abort(
                entry,
                subentry,
                title=values[CONF_NAME],
                data_updates=values,
            )
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=_sensor_schema(
                subentry.data, include_identity=False
            ),
        )

    def _sensor_exists(self, sensor_id: str) -> bool:
        return any(
            subentry.unique_id == sensor_id
            for subentry in self._get_entry().get_subentries_of_type(
                SUBENTRY_TYPE_SENSOR
            )
        )

def _parse_mqtt_subentry(
    data: Any, prefix: str
) -> dict[str, Any] | None:
    """Return HA MQTT Sensors data from a compatible MQTT device subentry."""
    device = dict(data.get("device", {}))
    components = data.get("components", {})
    if not device or not isinstance(components, dict):
        return None
    sensor_id: str | None = None
    source = DEFAULT_SENSOR_SOURCE
    device_type = DEFAULT_DEVICE_TYPE
    prefix_root = f"{validate_topic_prefix(prefix)}/"
    for component in components.values():
        state_topic = str(component.get("state_topic", ""))
        if not state_topic.startswith(prefix_root):
            continue
        relative = state_topic[len(prefix_root) :]
        parts = relative.split("/", 1)
        if len(parts) != 2:
            continue
        if sensor_id is None:
            sensor_id = validate_sensor_id(parts[0])
        if sensor_id != parts[0]:
            continue
        suffix = parts[1]
        if suffix == "contact_open":
            source = SENSOR_SOURCE_EXTERNAL
        elif suffix == "reed_open":
            source = SENSOR_SOURCE_INTERNAL
        elif suffix == "event":
            source = SENSOR_SOURCE_EVENT
        elif suffix == "state":
            source = SENSOR_SOURCE_STATE
        component_type = component.get("device_class")
        if component_type in {"door", "window"}:
            device_type = component_type
        elif component_type == "moisture":
            device_type = "leak"
    if sensor_id is None:
        return None
    return {
        CONF_SENSOR_ID: sensor_id,
        CONF_NAME: str(device.get(CONF_NAME) or f"Sensor {sensor_id}"),
        CONF_DEVICE_TYPE: device_type,
        CONF_SENSOR_SOURCE: source,
    }


async def async_migrate_entry(
    hass: HomeAssistant, config_entry: ConfigEntry
) -> bool:
    """Migrate a legacy sensor entry into a hub with one sensor subentry."""
    if config_entry.version > ConfigFlow.VERSION:
        return False
    if config_entry.version == ConfigFlow.VERSION:
        return True

    old_data = dict(config_entry.data)
    old_options = dict(config_entry.options)
    if CONF_SENSOR_ID not in old_data:
        return False

    sensor_id = validate_sensor_id(old_data[CONF_SENSOR_ID])
    name = str(old_data.get(CONF_NAME) or f"Sensor {sensor_id}")
    if CONF_SENSOR_SOURCE not in old_options:
        if old_options.get(CONF_USE_EXTERNAL):
            old_options[CONF_SENSOR_SOURCE] = SENSOR_SOURCE_EXTERNAL
        elif old_options.get(CONF_USE_INTERNAL, True):
            old_options[CONF_SENSOR_SOURCE] = SENSOR_SOURCE_INTERNAL
        else:
            old_options[CONF_SENSOR_SOURCE] = DEFAULT_SENSOR_SOURCE

    migrated_hub = next(
        (
            entry
            for entry in hass.config_entries.async_entries(DOMAIN)
            if entry.version == ConfigFlow.VERSION
            and entry.unique_id == DOMAIN
        ),
        None,
    )
    legacy_entries = [
        entry
        for entry in hass.config_entries.async_entries(DOMAIN)
        if entry.version < ConfigFlow.VERSION
        and CONF_SENSOR_ID in entry.data
    ]
    canonical = migrated_hub or min(
        legacy_entries or [config_entry], key=lambda entry: entry.entry_id
    )
    sensor_data = {
        CONF_SENSOR_ID: sensor_id,
        CONF_NAME: name,
        CONF_DEVICE_TYPE: old_options.get(
            CONF_DEVICE_TYPE, DEFAULT_DEVICE_TYPE
        ),
        CONF_SENSOR_SOURCE: old_options.get(
            CONF_SENSOR_SOURCE, DEFAULT_SENSOR_SOURCE
        ),
        CONF_PREFIX: validate_topic_prefix(
            old_options.get(CONF_PREFIX, old_data.get(CONF_PREFIX))
        ),
        CONF_AVAIL_MINUTES: old_options.get(
            CONF_AVAIL_MINUTES, DEFAULT_AVAIL_MINUTES
        ),
        CONF_AVAIL_TICK: old_options.get(
            CONF_AVAIL_TICK, DEFAULT_AVAIL_TICK
        ),
        "registry_id": str(config_entry.unique_id or sensor_id),
    }
    subentry = ConfigSubentry(
        data=MappingProxyType(sensor_data),
        subentry_type=SUBENTRY_TYPE_SENSOR,
        title=name,
        unique_id=sensor_id,
    )
    if config_entry is canonical:
        existing_subentries = dict(canonical.subentries)
        existing_subentries[subentry.subentry_id] = subentry
        hass.config_entries.async_update_entry(
            config_entry,
            title="HA MQTT Sensors",
            unique_id=DOMAIN,
            data={},
            options={
                CONF_AUTO_DISCOVERY: DEFAULT_AUTO_DISCOVERY,
                CONF_PREFIX: validate_topic_prefix(
                    old_options.get(
                        CONF_PREFIX, old_data.get(CONF_PREFIX, DEFAULT_PREFIX)
                    )
                ),
                CONF_AVAIL_MINUTES: old_options.get(
                    CONF_AVAIL_MINUTES, DEFAULT_AVAIL_MINUTES
                ),
                CONF_AVAIL_TICK: old_options.get(
                    CONF_AVAIL_TICK, DEFAULT_AVAIL_TICK
                ),
            },
            version=ConfigFlow.VERSION,
        )
        for existing in existing_subentries.values():
            if existing.subentry_id not in config_entry.subentries:
                hass.config_entries.async_add_subentry(config_entry, existing)
    else:
        hass.config_entries.async_add_subentry(canonical, subentry)
        entity_registry = er.async_get(hass)
        for registry_entry in er.async_entries_for_config_entry(
            entity_registry, config_entry.entry_id
        ):
            entity_registry.async_update_entity(
                registry_entry.entity_id,
                config_entry_id=canonical.entry_id,
                config_subentry_id=subentry.subentry_id,
            )
        device_registry = dr.async_get(hass)
        for device_entry in dr.async_entries_for_config_entry(
            device_registry, config_entry.entry_id
        ):
            device_registry.async_update_device(
                device_entry.id,
                new_config_entry_id=canonical.entry_id,
                new_config_subentry_id=subentry.subentry_id,
            )
        hass.async_create_task(
            hass.config_entries.async_remove(config_entry.entry_id),
            f"remove migrated HA MQTT Sensors entry {config_entry.entry_id}",
        )
    return True
