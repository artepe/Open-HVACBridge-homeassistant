# Open HVAC development modules

This directory indexes vendor-driver development for the planned platform-independent core and optional Home Assistant integration. Independent alpha packages are staging milestones, not separate primary products. It is not the distribution catalog. Source implementations remain on their respective development branches until reviewed. No field logs, customer settings or vendor firmware belong in distributable packages.

| Module | Track | Planned first release | Current evidence |
|---|---|---|---|
| [NIBE Direct USB](nibe-direct-usb/README.md) | Standalone driver / optional HA | nibe-direct-usb-v0.1.0-alpha.1 | One F1355-28, 9445R7: USB identity, selected register reads, S1 curve write and readback restoration |
| [Thermia Genesis](thermia-genesis/README.md) | Home Assistant | thermia-genesis-v0.1.0-alpha.1 | Field Modbus reads on selected Genesis equipment; candidate module and simulator tests |

## Release lifecycle

1. Research: record exact hardware, firmware and evidence.
2. Development: implement a protocol adapter and versioned device profile with standalone tests and read-only defaults. Native Home Assistant setup is an optional consumer.
3. Review: verify source, licenses, privacy, failure handling, hardware scope, standalone lifecycle and, where applicable, Home Assistant lifecycle and stable entity IDs.
4. Alpha: package only reviewed files; publish clearly marked pre-release artifacts.
5. Distribution: add to modules/catalog.json only when package and CI checks pass.

Existing downloads remain governed exclusively by [the distribution catalog](../catalog.json). See [architecture](../../docs/ARCHITECTURE.md).
