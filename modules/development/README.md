# Development modules

This index tracks unreleased driver implementations and physical evidence. It is not a supported device list or distribution catalog. See [hardware evidence](../../README.md#hardware-verified-development) and [Research](../../research/README.md).

## Development with physical evidence

| Module | Documented physical scope | Release status |
|---|---|---|
| [Ouman EH-201/V native](https://github.com/artepe/Open-HVACBridge-homeassistant/tree/feature/ouman-eh201v-native) | 1.28, native RS232, selected read routes; 17 HA Core test entities reported | Unreleased; write support and HAOS unverified |
| [NIBE Direct USB](nibe-direct-usb/README.md) | One F1355-28, 9445R7: identity, selected reads and S1 curve write/readback/restoration | Planned alpha; unreleased |
| [Thermia Genesis](thermia-genesis/README.md) | Selected field Modbus reads; separate collector report | Native HA driver unreleased; standalone diagnostics experimental |
| [Ouman Ouflex](https://github.com/artepe/Open-HVACBridge-homeassistant/tree/feature/issue-34-ouflex-tool) | Earlier one-controller/application read evidence; separate operator-reported numeric write observations | Experimental; no general compatibility claim |

## Research without OpenHVAC physical validation

[Swegon CASA ILTO 300–400 Genius](swegon-casa-genius/README.md) and [Grundfos MAGNA / MAGNA3](grundfos-magna/README.md) remain research tracks. For all other experimental profiles, prototype tools and unverified functions, see [Research](../../research/README.md).

## Release acceptance

1. Research: record exact hardware, firmware and evidence.
2. Development: implement model-specific transport, entities, tests and read-only defaults.
3. Review: verify source, licenses, privacy, failure handling, hardware scope, HA lifecycle and stable entity IDs.
4. Alpha: package reviewed files; label experimental functionality and remaining field tests.
5. Distribution: add to modules/catalog.json only when package and CI checks pass.

A passing software test is not a physical test. A documented physical read does not prove unrelated writes. Preserve source evidence and failed test results. Existing downloads remain governed by [the distribution catalog](../catalog.json) and [architecture](../../docs/ARCHITECTURE.md).
