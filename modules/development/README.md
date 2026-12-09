# Open HVAC development modules

This directory indexes vendor-driver development for the primary Home Assistant integration. Independent alpha packages are staging milestones, not separate primary products. It is not the distribution catalog. Source implementations remain on their respective development branches until reviewed. No field logs, customer settings or vendor firmware belong in distributable packages.

| Module | Track | Planned first release | Current evidence |
|---|---|---|---|
| [NIBE Direct USB](nibe-direct-usb/README.md) | Home Assistant | nibe-direct-usb-v0.1.0-alpha.1 | One F1355-28, 9445R7: USB identity, selected register reads, S1 curve write and readback restoration |
| [Thermia Genesis](thermia-genesis/README.md) | Home Assistant | thermia-genesis-v0.1.0-alpha.1 | Field Modbus reads on selected Genesis equipment; candidate module and simulator tests |
| [Swegon CASA ILTO 300–400 Genius](swegon-casa-genius/README.md) | SEM/SEC Modbus research | Not scheduled | Official SCB 4.3 source; 70 selected register references; no hardware communication test |
| [Grundfos MAGNA / MAGNA3](grundfos-magna/README.md) | GENIbus and Modbus research | Not scheduled | Community protocol maps and external integrations; no OpenHVAC hardware validation or runtime driver |

## Release lifecycle

1. Research: record exact hardware, firmware and evidence.
2. Development: implement a vendor adapter with native Home Assistant setup, entities, tests and read-only defaults. CLI tools are optional research aids.
3. Review: verify source, licenses, privacy, failure handling, hardware scope, Home Assistant lifecycle and stable entity IDs.
4. Alpha: package only reviewed files; publish clearly marked pre-release artifacts.
5. Distribution: add to modules/catalog.json only when package and CI checks pass.

Existing downloads remain governed exclusively by [the distribution catalog](../catalog.json). See [architecture](../../docs/ARCHITECTURE.md).
