# Changelog

All notable changes to HA MQTT Sensors are documented in this file.

This project follows Semantic Versioning. Every release must include a
corresponding changelog section and concise GitHub release notes.

## [Unreleased]

No unreleased changes.

## [2.1.1] - 2026-12-07

### Fixed

- Sensor subentry reconfiguration now updates both stored sensor data and the
  subentry title shown in the HA MQTT Sensors hub.

## [2.1.0] - 2026-12-07

### Added

- Added a one-time **Import existing MQTT sensors** action to the HA MQTT
  Sensors hub options.
- The importer reads native MQTT device subentry configuration, preserves
  names, infers device type and contact source, skips duplicates and unrelated
  topics, and leaves the originals in place for a safe cutover.

## [2.0.0] - 2026-12-07

### Added

- One visible HA MQTT Sensors hub with a global automatic-discovery toggle.
- Sensor subentries managed beneath the hub.
- Automatic creation of HA MQTT Sensors subentries for new rtl_433 sensor IDs.

### Changed

- Auto-discovery is disabled by default and only listens to the configured
  rtl_433 prefix, separate from MQTT's `homeassistant` discovery protocol.
- Existing sensor config entries migrate to the hub/subentry model in place
  while preserving entity unique IDs.

### Fixed

- HA MQTT Sensors now owns its discovered devices instead of leaving them
  visible only through the built-in MQTT integration.

## [1.0.4] - 2026-12-07

### Fixed

- Stopped attaching a custom release ZIP that Home Assistant's Marketplace
  selected instead of the standard GitHub source archive.
- Releases now rely on the generated source archive, which always includes the
  repository-root `hacs.json` required for installation.
- Release tags now match manifest versions exactly, so Home Assistant's
  Marketplace can fetch `hacs.json` from the requested version ref.

## [1.0.3] - 2026-12-07

### Fixed

- Retained rtl_433 `time` messages now establish availability from their
  actual UTC sensor timestamp, allowing newly configured and restarted
  entries to show retained state instead of remaining unavailable.
- Arbitrary retained payload fields still do not count as proof that a sensor
  is currently online.

## [1.0.2] - 2026-12-07

### Fixed

- Restored HA MQTT Sensors to the integration-level listing presentation so
  configured entries are visible from the Devices & services integration page.
- Updated the options flow to Home Assistant 2026.12's no-argument handler
  lifecycle, allowing Configure to edit existing sensor settings reliably.

## [1.0.1] - 2026-12-07

### Fixed

- Disabled unsolicited automatic MQTT discovery, preventing new setup prompts
  from appearing for every matching retained topic.
- Clarified where configured entries and their Configure/Reconfigure actions
  appear in Home Assistant.
- Added a regression test ensuring MQTT discovery stays disabled unless it is
  explicitly designed and enabled again.

## [1.0.0] - 2026-12-07

### Added

- Automatic contact-source selection with external, internal, event, and text
  state modes.
- MQTT connection status and sensor timeout availability handling.
- Config reconfiguration, diagnostics, translated entity names, and local
  integration brand assets.
- MQTT discovery for the initial 1.0.0 release.
- Hassfest and HACS validation in CI.

### Changed

- Modernized the integration for Home Assistant 2026.12 and Python 3.14.
- Moved config-entry runtime state to `ConfigEntry.runtime_data`.
- Added modern selectors and descriptions throughout config and options flows.
- Preserved stable entity registry IDs when an MQTT topic prefix changes.
- Updated installation, migration, automation, troubleshooting, and removal
  documentation.

### Fixed

- Retained MQTT messages no longer falsely mark sensors as online.
- Unknown initial contact data remains unknown instead of being reported as
  closed.
- Naive rtl_433 timestamps are treated as documented UTC values.
- RSSI accepts decimal values.
- Malformed, oversized, unknown, and non-UTF-8 MQTT payloads are ignored.
- Restored state no longer overwrites newer MQTT values.
- Legacy battery and connectivity entity IDs remain stable.

[2.1.1]: https://github.com/dfiore1230/ha-mqtt_sensors/compare/2.1.0...2.1.1
[2.1.0]: https://github.com/dfiore1230/ha-mqtt_sensors/compare/2.0.0...2.1.0
[2.0.0]: https://github.com/dfiore1230/ha-mqtt_sensors/compare/1.0.4...2.0.0
[1.0.4]: https://github.com/dfiore1230/ha-mqtt_sensors/compare/v1.0.3...v1.0.4
[1.0.3]: https://github.com/dfiore1230/ha-mqtt_sensors/compare/v1.0.2...v1.0.3
[1.0.2]: https://github.com/dfiore1230/ha-mqtt_sensors/compare/v1.0.1...v1.0.2
[1.0.1]: https://github.com/dfiore1230/ha-mqtt_sensors/compare/v1.0.0...v1.0.1
[1.0.0]: https://github.com/dfiore1230/ha-mqtt_sensors/releases/tag/v1.0.0
