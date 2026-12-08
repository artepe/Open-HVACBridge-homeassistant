# Open HVAC development modules

This directory indexes independent development tracks. It is not the distribution catalog. Source implementations remain on their respective development branches until reviewed. No field logs, customer settings or vendor firmware belong in distributable packages.

| Module | Track | Planned first release | Current evidence |
|---|---|---|---|
| [NIBE Direct USB](nibe-direct-usb/README.md) | Service Studio / Bridge | nibe-direct-usb-v0.1.0-alpha.1 | One F1355-28, 9445R7: USB identity, selected register reads, S1 curve write and readback restoration |
| [Thermia Genesis](thermia-genesis/README.md) | Service Studio / Bridge | thermia-genesis-v0.1.0-alpha.1 | Field Modbus reads on selected Genesis equipment; candidate module and simulator tests |

## Release lifecycle

1. Research: record exact hardware, firmware and evidence.
2. Development: implement a standalone module with tests and read-only defaults.
3. Review: verify source, licenses, privacy, failure handling and hardware scope.
4. Alpha: package only reviewed files; publish clearly marked pre-release artifacts.
5. Distribution: add to modules/catalog.json only when package and CI checks pass.

Existing downloads remain governed exclusively by [the distribution catalog](../catalog.json). See [architecture](../../docs/ARCHITECTURE.md).
