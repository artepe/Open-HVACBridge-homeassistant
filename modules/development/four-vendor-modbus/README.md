# Four-vendor Modbus development track

Candidate read-only profiles in OpenLVI, not a released or field-validated module. The existing generic JSON profile remains available. Do not select a candidate unless the exact controller and its register convention are confirmed. No new write operations, coils or automatic control of safety functions are enabled.

| Equipment | Transport | Application key | Evidence |
| --- | --- | --- | --- |
| Lämpöässä VSi / VMi ÄssäControl | Confirmed pCO5+ Ethernet Modbus TCP | PCO5PLUS-VERIFIED-OFFSETS | Community RTU/ESPHome observations; target TCP mapping unverified |
| Dimplex WPM / NWPM | Classic NWPM TCP, port 502, unit 1 | NWPM-CLASSIC | Vendor docs and upstream implementation; H/J/L/M family specific diagnostics |
| Swegon CASA Smart (W5 and matching Smart devices) | RTU or verified TCP gateway | SMART-1.2 | Manufacturer Smart register list revision 1.2; separate from Genius |
| VTS HMI VOLCANO EC | RTU or verified TCP gateway | VOLCANO-EC-ZERO-BASED | Secondary register map and vendor manual reference; verify EC hardware revision |

Enter the actual firmware version, not the application key, in the firmware field. For Dimplex use the WPM software version, not the NWPM card version. The firmware string and application key are manual attestations, not automatic hardware identification. Do not use Dimplex Touch maps for classic NWPM. Swegon Smart defaults to 38400 8N1, VTS EC to 9600 8E1; confirm physical settings. Use an isolated RS485 adapter where required. Never attach an Ethernet NIC to an RS485 RJ45 service connector. Existing vendor BMS masters must not contend for a serial bus.

## Source inventory and independent implementation

- Dimplex official classic NWPM reference: https://dimplex.atlassian.net/wiki/spaces/DW/pages/2900361221/NWPM%2BModbus%2BTCP%2BEN
- H/J firmware references: https://dimplex.atlassian.net/wiki/spaces/DW/pages/3583508481 and https://dimplex.atlassian.net/wiki/spaces/DW/pages/3640524830
- https://github.com/nb3rt/DimplexModbusHACS (GPL-3.0): reviewed README, register table and coordinator; useful independent cross-check of holding-register offsets and firmware-specific status registers. Do not copy GPL implementation into the MIT OpenLVI core. Upstream claims about ~100 points, coils, energy and estimated COP are not OpenLVI capabilities.
- https://github.com/nb3rt/DimplexModbusHA : YAML examples; inverter frequency 114 is community reverse-engineered, not included. Do not use estimated COP as measured.
- https://github.com/dmatscheko/modbus_connect : additional Dimplex SI 11TU device-file reference, not LAK 14ITR validation.
- Swegon manufacturer Smart map: https://serviceportal.swegon.com/fi/docs/smartmodbusregisterfull (revision 1.2); product manuals https://www.swegon.com/fi/tuotteet/ilmanvaihto/ilmanvaihtokoneetilmankasittelylaitteet/casa/casa-w5/
- https://github.com/majorfrog/swegon_modbus (MIT): reviewed README and constants; RTU settings and register ranges. Confirm one-based reference interpretation against the installed gateway and displayed temperatures.
- https://github.com/TMschar/ha-swegon-casa-smart-access (Apache-2.0): local HTTP/WebSocket implementation for separately installed Smart Access module. Existing upstream is an alternative; no HTTP/WebSocket adapter added here.
- https://www.maalampofoorumi.fi/index.php?topic=6355.40 : pCO5+ Ethernet report, ESPHome RTU examples, curve setpoints 166–179 and a linked Oilon register list. Earlier attempts at curve writes were overwritten by the controller. TCP offsets must be checked independently.
- https://www.maalampofoorumi.fi/index.php?topic=13196.0 : community reports room setpoint 5203, tank bounds 71/72/77/78 and DHW boost timer observations. No validated full open-source adapter located. Keep all raw points read-only; exact scale and addresses unknown on target TCP controller.
- https://vtsgroup.com/in/download/6/48 : VTS WING/VOLCANO HMI BMS manual index.
- https://easymodbus.com/modbus-register-maps/vts/hmi-volcano-ec : secondary EC map, zero-based addresses; input 0 room temperature (0.01 C, 0x8000 invalid), input 1 schedule, holding 21 mode, 22 fan, 23 target. No confirmed open-source target-specific implementation located. Do not assume HY, WiFi or another HMI revision uses these points.

## Acceptance

1. Confirm controller model, software revision, network card and actual transport; read one point and compare with the device display. Do not scan unrelated networks or expose Modbus publicly.
2. Resolve addressing conventions (OpenLVI stores one-based PDU addresses internally). For Lämpöässä, confirm TCP vs RTU offsets and scaling before selecting the candidate. Use a smaller site-specific JSON map if unsupported optional points cause read failures.
3. Compare every entity with the local display across operating states. Check disconnected sensor codes, negative temperatures, transport failures, and firmware-specific statuses. Record anonymized evidence.
4. Test setup/unload/reload on Home Assistant. Verify polling with the existing controller and cloud interface.
5. For future writes, use explicit model/firmware-specific allowlists, opt-in, bounded values, readback and delayed readback to catch overwritten settings. Retain all native limits, DHW hygiene, frost and fault protection. Do not blindly retry an ambiguous write.

## Future control scope

- ÄssäControl: room target / bounded heating curve offset, tank optimization only after validated paired min/max limits. Do not flatten the curve to the +20 C point.
- Dimplex: validated parallel shift, heating/DHW targets or SG Ready as appropriate to classic NWPM software. Never force compressor relay. Existing upstream provides a separate control implementation; verify license and compatibility.
- Swegon: read mode and air quality first. Smart register 5001 mode 1/2 can disable RH/AQ and travelling functions; boost 3 requires boost duration 1502 first. Prefer a commissioned digital Away input with dry-contact relay or verified Smart Access control if needed. No stop, reset, commissioning, alarm-acknowledge or fan calibration writes.
- Volcano: use an existing HA climate entity when possible. A supervised automation may reduce garage setpoint by 2 C when the heat pump is idle and restore it during confirmed heating operation. Preserve a safe minimum temperature, flow-temperature guard, hysteresis, manual override and stale-data fallback. Do not infer compressor running from a power reading or force start.
- Shared price optimizer: work with HA entities, price validity and site limits, rate-limit changes and restore the operator baseline on invalid price or communication data. Compare comfort, starts, runtime and energy before/after. Do not call estimated COP a measured value.

No live controller has been contacted by this change. Do not promote to distribution until profile, transport, HA and physical acceptance tests pass.
