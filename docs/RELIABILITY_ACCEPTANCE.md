# Reliability hardening — acceptance checklist

This change is experimental until regression and physical acceptance are complete.

- Group contiguous documented registers only, preserving the existing one-based profile convention. No gaps, maximum 32 words, no cross-function requests. Illegal address/value block exceptions fall back to individual reads for that session; timeout/busy errors do not.
- Serialize Modbus read/write/close operations per driver. Reconnect a disconnected client on the next poll. No automatic replay of failed writes is added. Only active-profile points may be written. Existing write permission and readback checks remain.
- Publish per-point quality, last attempt and last successful read time for Modbus sensors. A missing current value is unavailable; last-success timestamp is not a cached value. No universal stale-time threshold is introduced yet. A fully failed coordinator update remains unavailable through Home Assistant. Quality tracking is not yet unified across USB, HTTP, BACnet, M-Bus or Mango.
- The grouping limit is conservative, not a manufacturer-certified limit. Commission with original single-read results and display values.

## Release gate (not yet passed)

1. Run all existing and new offline tests and build all module ZIPs.
2. Run an actual Home Assistant lifecycle test: setup, refresh, option reload, unload, duplicate endpoints, connection loss/reconnect and invalid samples. Check missing points and derived metrics.
3. On an authorized isolated device, compare grouped vs single-read output, request count, total cycle duration and controller load. Test an unsupported block and link interruption; confirm no retry storm.
4. Verify read/write serialization, readback mismatch, timeout after write, lost acknowledgement, and concurrent external writer behavior with a simulator. Do not approve live writes until actual firmware and site limits are verified.
5. For a monitoring pilot, document availability, restart recovery, alarm delivery and site-specific thresholds. Keep native controls independent; no automatic AI writes.
6. Only publish a stable release after the relevant hardware acceptance evidence has been recorded. Update the compatibility matrix per model and firmware.

Known remaining work: explicit per-device freshness deadlines and whole-cycle request budget; per-point raw data/source/quality schema for other transports; integration-level and hardware tests; independent security review. This is not a production readiness claim.
