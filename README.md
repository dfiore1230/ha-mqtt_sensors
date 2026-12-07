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
- One visible HA MQTT Sensors hub with configurable automatic rtl_433 discovery
- Sensors managed as subentries beneath the hub
- Retained-state-safe availability tracking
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

Open **Settings > Devices & services > Add integration > HA MQTT Sensors** once.
The hub configuration controls:

- **Enable automatic discovery:** add newly observed sensor IDs
- **Import existing MQTT sensors:** copy compatible existing MQTT integration
  devices into HA MQTT Sensors without deleting the originals
- **Topic prefix:** topic root, such as `sensors_345`
- **Availability window:** timeout before device entities become unavailable
- **Availability check interval:** seconds between timeout checks

After the hub exists, open HA MQTT Sensors and choose **Add sensor** to add a
sensor manually. Its sensor fields include ID, name, device type, and contact
source.

Automatic rtl_433 discovery is disabled by default. Enable it from the
integration's **Configure** action only when the configured prefix is dedicated
to sensors you want to import. Discovered IDs become HA MQTT Sensors
subentries rather than built-in MQTT discovery devices.

To migrate devices already owned by MQTT, open the hub Configure action, enable
**Import existing MQTT sensors**, and submit. The import is idempotent: devices
already present in HA MQTT Sensors are skipped, and the original MQTT devices
remain until you explicitly remove them.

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
