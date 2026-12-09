# OpenHVAC native heat pump alpha candidate

Development only; no release or hardware acceptance of this implementation.
The existing openlvi domain remains the primary Home Assistant integration.
Do not install this branch on a production controller.

| Device | Transport | Profile |
|---|---|---|
| NIBE F1355-28 | EMMY COM USB | 9445R7, RV 9445,43,38 |
| Thermia Genesis Mega | Modbus TCP | Software 12.1.10, control 12.1.5 |

The Genesis 9.01 field session remains research, not a supported profile.
Thermia mappings are a conservative subset of the Genesis 12 document
indexed in PR #39. Verify exact model and all entity semantics on the panel.

## HA setup on an authorized test system

Back up HA. Use the existing manual OpenLVI Bridge installation (including
its Ouman dependency). Restart HA, add OpenLVI Bridge, choose manufacturer
and listed model. NIBE requires an explicit experimental USB acknowledgement
and the host TTY path (prefer a verified /dev/serial/by-id path). Thermia
requires the local hostname/IP, port and Modbus unit ID. Setup checks
identity and reads only. Both drivers reject writes even if legacy options
enable them. HA OS USB permissions and host reboot behavior are untested.

NIBE USB has a known risk of becoming unresponsive on reset while armed.
Never disconnect/reset the host during a session; a failed session is latched
for the process lifetime. Disable the entry after a failure and arrange
safe operator recovery; do not restart repeatedly to clear the latch.
TTY exclusivity is not proof no external process already owns the device.
Use a dedicated test device, not a production pump. On abnormal host shutdown
the cleanup cannot be guaranteed.

## HA features

- Native config entries, coordinator, device registry and read-only sensors.
- Thermia A/B/C alarms and binary alarm state; NIBE raw alarm/status code
  (not every nonzero code is an active fault).
- Brine and condenser delta-T when both source readings are available.
- HA recorder and native dashboard example:
  examples/lovelace-openlvi-heatpump.yaml.
- Example measured COP and seasonal performance templates:
  examples/openlvi-heatpump-efficiency.yaml. No inferred COP from RPM.
- Build via the existing core module packager. A single-domain HACS candidate
  is staged by tools/stage_hacs_candidate.py and CI; no HACS publication yet.

## Remaining release gates

1. Confirm real HA config entry setup/reload/unload/restart and port access.
2. Mock serial and Modbus exchanges, test cancellation and cleanup, then
   run a controlled hardware endurance test. Existing fixture tests are
   not end-to-end hardware or HA tests.
3. Validate fault indications, sensor quality, firmware and all values.
4. Validate the single-domain staging artifact and USB fallback in Home Assistant.
   HACS requires a single integration per distribution repository; the main
   development repository still has multiple domains. Review the separate
   distribution repository, HACS validation and Home Assistant Brands before
   public release. See https://hacs.dev/docs/publish/integration/.
5. Review the NIBE bounded S1 setting separately before offering any HA
   write control. Thermia writes have no verified physical acceptance.
6. Build independent alpha ZIPs only from reviewed allowlisted files;
   validate release-tag workflow before publication.
