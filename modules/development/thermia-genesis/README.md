# Thermia Genesis

**Status:** development / field-read evidence; candidate implementation not fully hardware accepted. Planned release: `thermia-genesis-v0.1.0-alpha.1` (not released).

## Source and evidence

- [Genesis diagnostics module PR #38](https://github.com/artepe/Open-HVACBridge-homeassistant/pull/38)
- [Module source](https://github.com/artepe/Open-HVACBridge-homeassistant/tree/feature/thermia-genesis-diagnostics/modules/thermia-genesis)
- [Field diagnostics PR #39](https://github.com/artepe/Open-HVACBridge-homeassistant/pull/39)
- [Field diagnostics development branch](https://github.com/artepe/Open-HVACBridge-homeassistant/tree/docs/thermia-genesis-readonly-diagnostics)

The PR descriptions report a separate field collector read 445/445 addresses in one Genesis 12 inventory and simulated tests for the proposed tools. That does not prove all register semantics or validate the complete integration. Genesis 9.01, 12, 14 and 17.1 maps must remain version-specific. Experimental write tools do not establish physical write compatibility.

## Target module layout

- Firmware-specific Modbus TCP maps and transport.
- Read-only telemetry, alarm interpretation, quality flags, SQLite history and CSV/JSON exports.
- Native Home Assistant configuration, coordinated polling, device and sensor/alarm entities, and diagnostics/dashboard support. Existing MQTT discovery and CLI tools may be optional transport or research aids. Use HA recorder for normal installation history.
- Tests, installation guide, compatibility matrix, changelog and independent ZIP.

## Alpha gates

Consolidate PR #38 and #39 without duplicating transports or conflicting register maps. Confirm field evidence and exact firmware, review scaling/sentinels, test stale data and reconnect handling, and run CI, Home Assistant config-entry lifecycle and package validation. Verify stable entity IDs, restart/reload, unavailable states and duplicate connection prevention. Preserve existing integration domains. Keep unverified writes out of the distributed module. Do not expose Modbus to the public internet.

No download branch or release is created by this index.
