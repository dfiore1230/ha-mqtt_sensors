# HA MQTT Sensors

Home Assistant custom integration for 345 MHz contact, door, window, and leak
sensors published by `rtl_433` through MQTT.

## Requirements

- Home Assistant 2026.12 or newer
- Home Assistant MQTT integration configured
- An `rtl_433` publisher using individual MQTT fields

## Features

- Door, window, and moisture device classes
- Normalized contact, tamper, battery, alarm, and connectivity entities
- Last-seen timestamp, RSSI, event, channel, heartbeat, state, MIC, and ID
  diagnostics
- Automatic source selection plus explicit external, internal, event, or state
  selection
- Retained-state-safe availability tracking
- Explicit sensor creation without unsolicited MQTT discovery prompts
- Config and reconfigure flows, translated entity names, and diagnostics export

## Install

### HACS

1. Add `https://github.com/dfiore1230/ha-mqtt_sensors` as a custom integration
   repository.
2. Install **HA MQTT Sensors**.
3. Restart Home Assistant.

### Manual

Copy `custom_components/ha_mqtt_sensors` into the Home Assistant
`config/custom_components` directory and restart Home Assistant.

## rtl_433 example

```yaml
services:
  rtl345:
    restart: unless-stopped
    image: hertzg/rtl_433
    container_name: rtl345
    devices:
      - /dev/bus/usb
    environment:
      PUID: "1001"
      PGID: "1001"
      EXTRA_GID: "20"
    command:
      - "-Fmqtt://BROKER_HOST,retain=1,devices=sensors_345[/id]"
      - "-M"
      - "utc"
      - "-f"
      - "344975000"
```

Replace `BROKER_HOST`. Retaining state is supported; retained messages restore
entity values but never count as proof that the radio sensor is currently
online.

## Configure

Open **Settings > Devices & services > Add integration > HA MQTT Sensors**.

- **Sensor ID:** radio identifier, such as `702442`
- **Topic prefix:** topic root, such as `sensors_345`
- **Sensor type:** door, window, or leak
- **Contact source:** automatic, external, internal, event, or state
- **Availability window:** timeout before device entities become unavailable
- **Availability check interval:** seconds between timeout checks

Automatic MQTT discovery is intentionally disabled. Install the integration,
then add each sensor manually from **Settings > Devices & services > Add
integration > HA MQTT Sensors**. This prevents MQTT traffic from continuously
creating discovery prompts for devices or topic formats you do not use.

After the first sensor is configured, HA MQTT Sensors appears as a configured
integration on the main **Devices & services** page. Use its three-dot menu to
open **Configure** for topic, availability, type, and source options, or
**Reconfigure** to change setup values.

## Topics

```text
<prefix>/<id>/time
<prefix>/<id>/id
<prefix>/<id>/channel
<prefix>/<id>/event
<prefix>/<id>/state
<prefix>/<id>/contact_open
<prefix>/<id>/reed_open
<prefix>/<id>/alarm
<prefix>/<id>/tamper
<prefix>/<id>/battery_ok
<prefix>/<id>/heartbeat
<prefix>/<id>/mic
<prefix>/<id>/rssi
```

## Interpretation

- `contact_open` and `reed_open`: `1` means open
- `event`: known open codes are `160`, `168`, `192`, `200`, and `232`; known
  closed codes are `128`, `40`, `64`, and `104`
- `state`: recognizes `open`, `opened`, `wet`, `leak`, `close`, `closed`, and
  `dry`
- `battery_ok`: `0` means battery low
- `tamper` and `alarm`: `1` means active
- Connectivity requires a fresh, non-retained MQTT transmission within the
  configured window and an active MQTT client

Unknown or malformed values remain unknown rather than being forced to closed
or off.

## Troubleshooting

1. Verify the MQTT integration is connected.
2. Listen with:

   ```bash
   mosquitto_sub -h BROKER_HOST -t 'sensors_345/+/+' -v
   ```

3. Confirm the sensor ID and prefix exactly match the published topic.
4. Check Developer Tools for the diagnostic Connectivity entity.
5. Download diagnostics from the integration entry when reporting an issue.
6. If timestamps are shifted, confirm rtl_433 uses UTC output.

## Automations

```yaml
automation:
  - alias: Leak warning
    triggers:
      - trigger: state
        entity_id: binary_sensor.basement_leak
        to: "on"
    actions:
      - action: notify.mobile_app_phone
        data:
          message: Basement leak detected
```

Use Battery low, Tamper, Alarm, and Connectivity as additional automation
triggers.

## Remove

Remove each HA MQTT Sensors config entry from **Settings > Devices & services**.
Then remove the custom component through HACS or delete its
`custom_components/ha_mqtt_sensors` directory and restart Home Assistant.

## Supported devices and limitations

This release targets Honeywell/Ademco-style 345 MHz payloads emitted in the
individual topic layout shown above. Other rtl_433 protocols may need a
different topic format or event-code mapping. Custom broker prefixes are
manual configuration only.

## License

MIT

## Release history

See [CHANGELOG.md](CHANGELOG.md) for all changes and the `release-notes`
directory for version-specific release notes and upgrade details.
