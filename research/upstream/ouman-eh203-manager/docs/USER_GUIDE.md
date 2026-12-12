# Ouman EH-203 Manager — user guide

[Suomeksi](KAYTTOOHJE.md) · [Project README](../README.md) · [Alpha testing](ALPHA_TESTING.md)

This guide describes beta 1 (0.1.0b1). Earlier alpha releases have earlier limitations. See Releases for published builds. Ouman EH-203 Manager is an independent desktop pre-release. It does not replace the controller, its alarms, or installation safety systems. Firmware 2.15 is the bench-tested baseline; connected-load functional acceptance and other firmware write behavior have not been established.

## 1. Installation and connection

Use the appropriate package from [Releases](https://github.com/ollavarma-create/ouman-eh203/releases) when available. Do not assume a CI artifact is a tested release.

- Linux x86-64: save the AppImage locally, make it executable (`chmod +x <filename>.AppImage`) and start it. If FUSE is unavailable, try `./<filename>.AppImage --appimage-extract-and-run` where supported. Serial access requires permission to the selected device; check `ls -l /dev/ttyUSB0` and your group membership. Use the distribution's appropriate serial-access group and sign out/in after membership changes; do not run the application as root.
- Windows x64: extract the entire portable ZIP to a writable local folder and run the executable inside. Do not run directly from the ZIP. Install the driver from the adapter manufacturer if needed; the application does not install drivers. In Device Manager, check Ports (COM & LPT) and the adapter's status. An unrecognized adapter is a driver/hardware issue until proven otherwise.
- Source installation: see the [README](../README.md).

Use a true USB–RS232 adapter and the controller's documented native RS-232 connection (4800 baud, 8N1, no flow control). Never connect a TTL-level adapter or GPIO directly. Do not guess terminal connections or modify energized wiring. See [hardware notes](HARDWARE.md) and the manufacturer's installation instructions.

## 2. First launch and operating modes

Choose Finnish (fi) or English (en). No connection is automatically opened on launch.

| Mode | Purpose |
| --- | --- |
| Serial port – Production controller | Default; supported firmware and mapped write policy |
| Serial port – Test controller | Isolated spare only, loads disconnected; experimental mapped writes |
| Default simulator | Built-in demonstration, monitoring only; no settings write target |
| Backup simulator | Load a matching modern-layout backup or scenario; changes affect only a local simulated controller |

For a first trial without hardware, choose Default simulator and Start monitoring. Check the Monitoring and Heating curves tabs, then Stop monitoring. The disabled settings/curve write actions in this mode are intentional.

For hardware, select the actual device (e.g. /dev/ttyUSB0 on Linux or COM3 on Windows; examples only), refresh the port list if needed, then Probe connection. Close other serial tools and applications first. A successful probe is not proof of full firmware compatibility.

## 3. Monitoring

Start monitoring to view available temperatures, calculated targets, status and heating curves. L1 and L2 refer to the controller's two heating circuits; DHW is domestic hot water. Not all installations use both circuits. A missing, stale or invalid sensor value is not a real measurement. The application is not a safety alarm system.

The Heating curves tab shows live curve data and available measured/target markers. Stop monitoring to release the serial port before using the configuration or curve editor. Settings operations open the port themselves; monitoring does not need to be running.

## 4. Backup and comparison

In Configuration, choose Take backup and select a new JSON file. The full capture reads all 256 IDs (0–255). On the observed 2.15/2.16 layout, 72 are accepted and 184 rejected; rejection of unused IDs is expected. The capture checks frames and integrity. An incomplete or invalid capture is not a verified backup.

Use Open backup to inspect the named settings and raw data. Compare with backup compares structurally verified captures even across firmware versions and serial numbers; unknown layouts are raw-only. Settings differences show mapped values; raw data differences can include clocks, live readings, identity and unknown data. Zero known-setting differences does not mean complete configuration equality. Print / export settings can be used to retain a human-readable record.

Keep a separate copy of the original JSON and record installation-specific wiring, modes, schedules and GSM/SMS settings manually. Do not factory-reset a working installation just to test restoration.

## 5. Settings editing

Stop monitoring, select the appropriate physical controller mode, and open Controller settings. The first read discovers 256 IDs; later reads reuse observed accepted IDs (72 on 2.15). Full discovery can be requested again. The supported modern editor exposes 69 non-curve fields; the remaining mapped curve fields have a dedicated editor. Matching fields in other layouts are experimental in test mode.

Use search and the pencil icon to edit a local draft. Review current and proposed values, LCD guidance and the validation message. Production mode checks known manual limits and mapped dependencies; test mode shows warnings and enforces encoding and structural constraints. A candidate is not proof of physical write acceptance.

Choose Preview and write to review all changes. Cancel is the safe default in routine confirmation. The program takes a safety capture, checks the target identity and original state, writes changed blocks, reads back and saves a local journal. Do not disconnect the cable or power during an operation.

## 6. Heating curves

Stop monitoring, select Serial port or a loaded Backup simulator, open Heating curves → Read and edit heating curves → Read heating curves.

Select Edit curve under L1 or L2. Change points by dragging them or entering whole-degree coordinates. Green is the original, orange the proposed curve. Accept draft does not write. Preview and write confirms the change; Discard draft cancels local edits.

The active curve type is detected automatically. Modern three- and five-point curves on 2.15 can be edited one circuit per transaction. Three-point X coordinates are fixed at −20/0/+20 °C; five-point interior X coordinates are editable. Production policy uses non-increasing supply temperatures in the 15–70 °C envelope; test mode allows 5–120 °C with warnings about rising segments. These are not installation safety limits. Change curve type on the LCD. The LCD's three-point shape correction may request changes even after successful serial readback. Check the LCD and curve mirrors.

## Writing and safety

| Operation | Pre-release policy |
| --- | --- |
| Production controller 2.15, mapped scalar or modern active curve | APPLY; check installation limits and operation |
| Test controller, matching scalar fields | Isolated target, loads disconnected; BENCH EXPERIMENTAL |
| Test controller, curves | BENCH on tested firmware, BENCH EXPERIMENTAL for unverified firmware/layout |
| Restore to 2.15 from modern 2.15/2.16 source in production mode | APPLY; isolate target and disconnect loads |
| Restore in test mode, matching modern layouts | BENCH; explicit firmware and device approval when required |

The normal confirmation path is a limited pre-release policy based on isolated bench write evidence, **not certification for use under load**. Check the actual installation and manufacturer limits, including floor-heating temperature limits and DHW scald prevention. For write experiments use an isolated spare; never bypass safety controls. If unsure, use read-only monitoring and the controller's own interface.

Firmware identification is separate from structural recognition and write policy. Untested versions display a warning. A matching individual block may expose provisional fields for isolated test-mode writes even if unrelated IDs are missing. Legacy curve candidates are provisional. Production writes remain restricted to supported firmware/layout. See [compatibility evidence](COMPATIBILITY.md).

## 7. Restoring settings

Use an isolated spare with loads disconnected. Prepare the sensor/installation configuration using the controller's own menus and manufacturer instructions. Open Configuration → Restore plan, select the source JSON, read the target's current settings and review the plan. A separate safety backup is saved. Accept device/firmware differences only after verifying the intended target.

Source and target must match the modern layout; full or observed-profile captures are accepted. Factory defaults are recommended for replacement controllers, not required. The actual target is read before planning. Production restore accepts 2.15/2.16 sources to 2.15; other modern targets require test mode and explicit experimental approval. The adaptive planner restores independently supported blocks and reports remaining differences. A partial result can mean 87/87 mapped settings match while measurement routing still requires manual review. Check LCD, wiring, sensors, circuit modes, schedules and GSM/SMS before commissioning. Never blindly replay unknown bytes or identity.

A successful readback verifies the observed state at that time, not persistence or physical operation. On an isolated spare, verify persistence with a controlled restart and fresh backup, then compare. Never interrupt an active write.

## 8. If an operation fails

- No port: verify the driver, device name, permissions and cable. Refresh the port list.
- Probe fails: check the manufacturer's wiring instructions, adapter and port availability; do not guess pins.
- Write/restore interrupted, unexpected readback or unchanged acknowledgement: do not automatically retry. Read current state again, inspect the LCD and journal, and use manual recovery if needed.
- If the installation behaves unexpectedly, prioritize its safe operation and qualified service. Do not rely on the PC application to keep it safe.
- Missing manual: open the gear/documentation settings, import a local PDF or download from the configured manufacturer URL. Page references may vary by edition. PDFs are not included.

The interface displays local safety capture/journal paths. Preserve evidence privately; backups can contain serial numbers, installation data and potentially GSM information. Report sanitized observations using the [alpha checklist](ALPHA_TESTING.md) or [compatibility template](https://github.com/ollavarma-create/ouman-eh203/issues/new?template=firmware-compatibility.md), including successful tests.

[README](../README.md) · [Hardware](HARDWARE.md) · [Adaptive restoration](ADAPTIVE_RESTORE.md)
