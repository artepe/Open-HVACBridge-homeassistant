# F1355-28 EMMY COM: first USB setting-write field report

Date: 2026-12-08. Model: NIBE F1355-28, display firmware 9445R7.

## Evidence and scope

- The captured identity and eight-register read are archived in [the original trace](EMMY_IDENTITY_20261208_153601_885403.jsonl).
- The panel-driven 6 → 7 → 6 trial established that RI register 47007 is the S1 heating curve, direct integer scale, for those values. See [the confirmed panel trial](EMMY_CURVE_CONFIRMED_20261208.md).
- Following a manual Terminal test of the restricted WI write procedure, the field operator reported that USB writing works. This is **operator-reported success**, not yet a trace-verified write test. The actual command, acknowledgement, before/after values, display confirmation and restoration have not been independently inspected in this update.
- The intended test was restricted to register 47007 and values 6 and 7. Do not infer support for any other register, firmware, model, or RAM write from this report.
- Upstream protocol reference: [nibe-service-usb](https://github.com/tumik/nibe-service-usb/blob/a765946e674d2de81912886e28041ab9ef203855/docs/pump-interface.md). Its original hardware validation is on a different model.

## Evidence needed to close the write trial

Archive the original local WRITE_*.log files after redaction, with firmware identity, initial readback, actual transmitted bytes, exact reply, subsequent readback, operator panel observation, restored value and shutdown outcome. Preserve unexpected replies and errors; do not reconstruct missing traffic. A timeout does not establish that a write failed; verify at the panel and do not retry automatically.

## Engineering review and release gates

The committed emmy_read.py is a research-only reader with exclusive port handling, identity check, bounded reply parsing, nine-register batches, timestamped ASCII/HEX logs, and explicit RTS-low/CRLF shutdown. It remains read-only. The checked-in reader does not yet expose the local --curve-systems option mentioned in field notes.

Before production release:
- Pin compatibility to the tested model and firmware; check firmware before any write.
- Separate a single-operator, explicitly authorized write tool from the read-only polling service. No generic remote register write API, raw memory writes, or automatic retries. Keep writes disabled by default.
- Verify old value and allowed target immediately before an operation; treat a lost or malformed reply as an uncertain outcome. Verify readback and physical panel; confirm original value restored.
- Handle SIGINT/SIGTERM/SIGHUP, bounded output drain, serial disconnects and cleanup errors explicitly. A USB reset while armed can leave the console unresponsive. A clean host close does not independently prove device disarming.
- Add fake-serial tests for incorrect model/firmware, timeout, malformed reply, partial write, disarm failure, concurrent port access, readback mismatch and no-retry behavior. Add repeated hardware reads and controlled power-loss/reconnect tests on a non-production unit.
- Add typed register metadata, scaling, sentinel handling, stale-data flags and alarm interpretation; unknown zero is not proof of support.
- Measure EEPROM effects before considering repeated setting changes. No periodic setting writes.
- Complete Home Assistant integration, cross-platform transport and long-duration reliability tests.

No production write implementation is enabled by this documentation change. Do not merge an unrestricted laboratory branch wholesale into the production integration.
