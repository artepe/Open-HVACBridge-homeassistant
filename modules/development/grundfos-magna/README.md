# Grundfos MAGNA / MAGNA3 development

Status: research only; no OpenHVAC runtime driver, hardware validation or downloadable package yet.

## Separate transports

| Equipment | Interface | Scope |
|---|---|---|
| Legacy MAGNA Series 2000 | GENI add-on, RS485, native GENIbus | Community protocol map and control examples exist |
| MAGNA3 + CIM 200 | Modbus RTU over RS485 | External Home Assistant integration exists |
| MAGNA3 + CIM 500 | Modbus TCP over Ethernet, configured for Modbus | External Home Assistant integration exists |

RS485 describes the electrical interface, not the application protocol. Do not send Modbus requests to the legacy GENI terminals. Confirm exact model, module, firmware, bus address and serial configuration before connection. For the legacy GENI module in the MAGNA Series 2000 wiring diagram, terminals 4/A and 6/B are the bus pair; 5/Y is the shield. Do not treat Y as a signal ground. Use a galvanically isolated adapter, follow the manufacturer's isolation/discharge instructions and verify the terminal markings on the actual module. The internal expansion connector is not a verified RS485 interface.

## Legacy GENIbus research map

The following identifiers are a selection from the community MAGNA profile. These are class/ID pairs, not Modbus register addresses. Raw byte scaling, units, sentinel values and availability must be validated independently; do not assume raw values are engineering units.

| Quantity | Class | ID (decimal) |
|---|---:|---:|
| DC link voltage | 2 | 27 |
| Electronics temperature | 2 | 28 |
| Inverter temperature | 2 | 29 |
| Motor current | 2 | 30 |
| Input power | 2 | 34 |
| Speed high / low | 2 | 35 / 36 |
| Head | 2 | 37 |
| Flow | 2 | 39 |
| Local reference | 2 | 40 |
| Actual reference | 2 | 48 |
| Water temperature | 2 | 58 |
| Operating mode bytes | 2 | 81 / 82 / 83 |
| Control source | 2 | 90 |
| Family, type, version | 2 | 148 / 149 / 150 |
| Energy high / low | 2 | 152 / 153 |
| Active alarm | 2 | 158 |
| Alarm history | 2 | 163–167 |

Community command identifiers for research only: class 3 IDs 2 (alarm acknowledgment/restart), 5 (stop), 6 (start), 7 (remote), 8 (local), 22 (constant frequency), 23 (proportional pressure), 24 (constant pressure), 25/26 (min/max curve), 52 (AutoAdapt), 66/67 (night reduction). Class 5 ID 1 is the remote reference. **Do not expose or transmit these commands in the initial adapter.** No factory reset, key locking, counter reset or alarm-log deletion is planned.

## MAGNA3 Modbus

Use the exact Grundfos functional profile for the installed CIM module and firmware. The external MAGNA3 integration supports both CIM 200 and CIM 500 and documents control and measurements. Before incorporating any address, verify function code, zero-based address versus document numbering, width, endianness, scaling, invalid-value markers and access rights. No register map is asserted to be interchangeable with older MAGNA models.

## Implementation and acceptance

1. Capture exact equipment and module labels; isolate from the production bus or coordinate with its existing master. No active scanning on an occupied bus.
2. Implement independent transport adapters for native GENIbus and Modbus; share a normalized pump telemetry model with OpenHVAC. Start with device identity and read-only telemetry; record timestamps, quality and stale-link detection.
3. Validate readings against the pump display and an independent measurement where practical. Preserve raw frames and original alarm codes; redact site identifiers.
4. Add offline protocol fixtures, timeout/CRC/error tests, scaling tests and Home Assistant entity lifecycle tests. For Modbus, test gateway-to-pump link failure separately from TCP availability.
5. Only after field validation, review bounded setpoint/mode writes with explicit opt-in, readback and restoration. Never override equipment interlocks or minimum circulation requirements. Do not automatically replay writes after reconnect.
6. Keep out of the distribution catalog until review and package tests pass.

## Sources and licensing

- [GENIBus community library](https://github.com/christoph2/GENIBus) and [MAGNA class/ID map](https://github.com/christoph2/GENIBus/blob/master/src/genibus/devices/magna.json). Its pyproject declares GPL-2.0-or-later; do not copy implementation or bundle it into the MIT project without a license review. This document records selected protocol facts only.
- [MAGNA3 community integration](https://github.com/remmob/magna3): separate existing Home Assistant implementation for CIM 200/500. Review its license and the manufacturer profile before reuse.
- [Legacy GENI module installation manual](https://www.afsupply.com/media/catalog/product/grundfos/605945.pdf): wiring reference; verify against actual module and official documentation.

Field validation: not performed by OpenHVAC. Existing upstream projects are evidence of community implementation, not evidence that OpenHVAC supports any particular pump.
