# Swegon CASA ILTO 300–400 Genius

Status: manufacturer-documented, hardware communication unverified. A partial OpenLVI Genius profile already exists; this development inventory does not replace it or add runtime entities.

## Equipment scope

A reported unit identifies itself as ILTO300400GENIU, running controller and panel firmware 4.3.600. Firmware 4.5.300 was offered in the application, not installed or tested here. Confirm the actual SEM/SEC gateway, controller board and sensor options before use. Application Wi-Fi connectivity is not evidence of a native Modbus TCP service.

## Sources

- [Official SCB 4.3 register list, 2025-09-10 (11 pages)](https://www.swegon.com/globalassets/digizuite/18172-en-casa_modbusregisters_en.pdf)
- [Swegon service portal register list](https://serviceportal.swegon.com/fi/docs/MB_REG_GEN) (older SCB 4.2 revision also indexed)
- [Installation documentation](https://serviceportal.swegon.com/fi/docs/W27_W30_i)

The manufacturer specifies Genius SW4.0+ with SEM/SEC Modbus connection. For the complete register map use the official PDF. [Selected machine-readable inventory](registers.json) contains 70 points, including firmware, air temperatures, CO2, humidity, optional VOC/pressure/flow, fan speed, heat recovery, heating/defrost state, alarm masks and settings. It is a research format, not a loadable OpenLVI profile. No vendor PDF or site identifiers are redistributed.

## Field validation

1. Confirm RS485 A/B, common, termination, unit ID, baud rate and parity against the physical gateway and its configuration. Use an isolated adapter where appropriate.
2. Resolve addressing with known firmware registers 3x6001–6003 (FC04). Determine whether the gateway/client expects the reference number or a zero-based PDU offset; do not assume.
3. Compare air temperatures, fan RPM, CO2 and RH with the panel. Validate signed decoding at subzero temperatures and distinguish unavailable optional sensors from legitimate zero values.
4. Read alarm summary and raw masks, retaining active and historical states separately. Confirm any alarm decoding against the manufacturer table and panel. Heating-state 8/9/10 indicates defrost stages per documentation; the reported mode and hardware availability still require verification.
5. Keep all new points read-only in development. Existing runtime write policies are unchanged. Do not write emergency stop, commissioning, alarm acknowledgement, heater protection or defrost settings. Any future comfort-control writes require explicit opt-in, exact bounds, readback and restoration on the actual unit.

For Home Assistant, integrate reviewed points into the existing Genius profile after transport and addressing verification, retaining stable IDs. Add mock tests for signed values, scale factors, missing sensors and communication failures before release.

No OpenHVAC field read, write, CI result or compatibility with firmware 4.5.300 is claimed.
