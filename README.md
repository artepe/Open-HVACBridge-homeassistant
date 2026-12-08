# OpenHVAC

Local, manufacturer-independent HVAC protocols and diagnostics.

OpenHVAC is an experimental open-source project for understanding and integrating heat pumps, heating controllers and building automation using local device interfaces. Its next architectural target is a platform-independent core with protocol adapters and versioned device profiles. Home Assistant is an optional integration target, not a required dependency of that future core.

**Status:** the standalone core is a development goal, not a completed release. Existing Home Assistant integrations remain available where documented. Hardware evidence is limited to specific devices, firmware and operations.

## Active device work

| Device | Interface | Evidence and status |
|---|---|---|
| Ouman EH-800B | USB CDC | Legacy v0.1.2 tested on one controller |
| Mango Energy R290 | Local Tuya 3.5 | Captured profile; selected physical writes; other routes unverified |
| NIBE F1355-28 | EMMY USB | Firmware 9445R7: selected reads; S1 curve 47007 write/readback and restoration |
| Thermia Genesis | Modbus TCP | Selected field reads; exact firmware profiles and write validation still required |

NIBE and Thermia are development tracks, not released integrations. See [development index](modules/development/README.md).

## Downloads

| Module | Status | Download |
|---|---|---|
| Mango Tuya Local | Beta, device-specific | [ZIP branch](https://github.com/artepe/Open-HVACBridge-homeassistant/tree/download/mango-tuya-local) |
| Ouman EH-800B legacy | Hardware-tested on one controller | [ZIP branch](https://github.com/artepe/Open-HVACBridge-homeassistant/tree/download/ouman-eh800b-legacy) |

[Installation and downloads](docs/DOWNLOADS.md) · [Mango documentation](docs/MANGO_TUYA_LOCAL.md) · [Ouman legacy instructions](docs/STABLE_RELEASE_v0.1.2.md)

## Architecture direction

Physical devices → independent protocol adapters → model/firmware-specific profiles → unified data model → optional applications and interfaces.

The intended consumers include Home Assistant, standalone service tools, and building gateways such as Service Pro and Raksense. These are development targets, not claims of released compatibility.

[Architecture and migration plan](docs/ARCHITECTURE.md)

## Legacy and research

The previous experimental multi-vendor Home Assistant bridge, Lovelace card, ESP32 demo, and standalone automation/wiring examples are retired from the active package catalog. Source, research, stable entity identifiers and previous distribution snapshots are retained for existing installations and future driver extraction. Old download branches are historical snapshots, not maintained releases.

Do not uninstall or replace a working integration solely because of this repository change. No existing device configuration is migrated automatically.

Other manufacturer research is not a compatibility promise. [Engineering references](docs/ENGINEERING_REFERENCE.md) · [Register sources](docs/REGISTER_AND_CONTROL_SOURCE_MAP.md).

## Safety and contribution

Read-only by default. Write access requires an explicitly approved model, firmware, operation and safe bounds. Never expose raw controller ports publicly or disable native safety functions.

Contributors with real equipment and reproducible, redacted measurements are welcome. [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [Open an issue](https://github.com/artepe/Open-HVACBridge-homeassistant/issues/new).

MIT-licensed independent community project; not manufacturer-endorsed.
