# Ouman EH-201/V: preliminary hardware support and next development phase

## Status (2026-12-10)

Preliminary read-only support, reported by the operator's physical bench test and local Codex development run. The implementation and raw evidence are not yet independently reviewed in this branch. The reported local implementation is on `feature/ouman-eh201v-native`, commit `f7f36ae`; publish and review it separately before claiming a downloadable release.

| Item | Reported evidence |
| --- | --- |
| Controller | EH-201/V, firmware 1.28, 15 October 2007 |
| Transport | Native RS232, 4800 baud, 8N1, no flow control; Waveshare WS-26630 FTDI adapter |
| Protocol | Read opcode 0x81; checksum: sum after start byte modulo 256 |
| Address survey | 256 IDs, 58 returned data, 198 rejected; 516 read requests |
| Measurements | Device identity, clock, temperatures, digital inputs, relays, reported valve position (30%); sensor fault marker 86 5A observed; ambiguous zeros treated as unavailable |
| Home Assistant | Core 2026.12.1 macOS test reportedly produced 17 entities; HAOS USB deployment not yet verified |
| Service Pro | Live values, chart, parameter browser, backup, serial diagnostics, health report reportedly tested |
| Tests | 89 OpenLVI + 43 Service Pro tests reportedly passed |
| Writes | Not hardware verified |

A responding ID is not equivalent to a decoded parameter. Do not extrapolate EH-201/V compatibility to EH-201/L, EH-202 or EH-203 without model-specific evidence.

## Service mode and factory-code documentation

The maintainer reports that 1324 is commonly used as a service code on Ouman controllers, including as a candidate for EH-201/V. Do not describe it as universal or independently verified for this firmware. Ouman's EH-201/V manual (p. 14) describes restricted service-mode access but does not print the actual code. The EH-800 manual (p. 43) explicitly documents 1324 as an initial **locking code**, not necessarily the same mechanism as the EH-201/V service code. Ouman's TR and EC-104 manuals explicitly document 1324 as a service code; community EH-203 reports also describe it. Access mechanisms and changed codes are model and installation specific.

Use service mode only on equipment you own or are authorized to service. Do not embed a default code into automatic login logic, bypass access controls, or publish installation-specific credentials. Document the menu path and access requirements separately from the serial protocol.

Sources:
* [EH-201/V manual, pp. 4, 14–16](https://ouman.fi/documentbank/EH-201V__manual__fi.pdf)
* [EH-800 manual, p. 43](https://ouman.fi/documentbank/EH-800__manual__en.pdf#page=43)
* [Ouman TR manual, p. 10](https://ouman.fi/wp-content/uploads/2019/07/Ouman-TR-ohjauskeskus-2.0e-k%C3%A4ytt%C3%B6ohje.pdf#page=10)
* [Ouman EC-104 manual, p. 17](https://ouman.fi/wp-content/uploads/2020/10/XM1488_Ouman-EC-104-2.1.1_PRINT.pdf#page=17)
* [EH-203 community field report](https://medium.com/@ville.alatalo/diy-omakotitalon-l%C3%A4mmityksen-mittaaminen-ja-visualisointi-cacfcd974a44)

## Codex follow-up: acceptance plan

1. Locate the existing local implementation and preserve its Git history. Check remote refs; publish the feature branch and open a PR. Integrate this documentation without overwriting local work. No force pushes.
2. On the authorized isolated EH-201/V bench controller, record current display values and snapshot ID 16, including checksum and complete payload. Ensure only one process owns the serial port.
3. Identify the DHW setpoint and PID field offsets by changing one setting at a time through the local display, reading before/after, comparing bytes, and restoring each baseline. Record byte order, signedness, scaling and allowed ranges. Separate the controller's reported valve position from measured physical movement.
4. Verify write framing from reputable sources and offline fixtures. Implement a bounded, explicitly enabled write path only for confirmed fields. Preserve all unrelated bytes, validate checksums, read back and restore the original value. Stop on mismatch, timeouts, unexpected changes or alarms. No arbitrary parameter writes, service-code automation or disabling safety protections.
5. The first serial write test must use a safe, small setpoint change on an isolated bench unit, with explicit operator authorization. Do not use 66 °C on an occupied DHW network; comply with applicable DHW temperature limits, anti-scald protection and commissioning requirements. No write tests on connected customer equipment without separate authorization and an approved test plan.
6. Decode sensor fault markers and alarm states using controlled sensor tests; retain unavailable semantics for ambiguous readings. Investigate alarm history without acknowledging or clearing alarms. Validate alarms and output-state mappings.
7. Test actual HAOS USB access, stable serial-device paths, restart/reconnect handling, entity availability and a sustained read-only run (target 24 h). Add reproducible tests and document failures.
8. Compare EH-201/L, EH-202 and EH-203 protocols offline first; create separate model profiles and mark them unverified until individually tested.
9. Update README, development index, changelog, parameter maps, support matrix and install instructions. Publish sanitized fixtures only; remove device serial numbers, site identifiers and credentials. Release packages only after acceptance checks.

Acceptance: verified field mapping with evidence, reversible bounded bench writes (if authorized), HAOS test results, regression results and honest model-specific support labels. Keep writes disabled by default.
