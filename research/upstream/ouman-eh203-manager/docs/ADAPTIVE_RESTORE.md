# Adaptive restoration (alpha)

The initial implementation notes below describe the historical baseline. The
current desktop policy after PR #51 uses shared scalar planning and production
bounds, accepts full/observed modern captures and supports 2.15 target restores
from 2.15/2.16 sources with explicit approval. Other modern targets remain
experimental in isolated test mode. See [connection modes](CONNECTION_MODES.md)
and [compatibility evidence](COMPATIBILITY.md). Factory reset is recommended
for replacements but is not mandatory. The historical strict CLI is unchanged.

The desktop restore dialog uses the adaptive planner. The existing strict
CLI planner remains available for regression and research.

- Compare structurally validated full source and target captures. Both must
  match the modern ID/length layout. 2.15 remains the bench-tested write
  baseline; other versions require explicit experimental acknowledgement,
  even when the version numbers match. Different serial numbers require
  acknowledgement. The actual target identity is checked during the transaction.
- Plan independent blocks even if another block cannot be restored.
  For selected scalar blocks, retry **planning**, not transmission, with
  individual permitted fields. Unknown bytes are preserved. Coupled
  curves, schedules, relays, digital inputs and pressure limits are not
  arbitrarily split.
- Reuse the exact isolated pump transitions from bench_parameter, with
  their original dependencies. Preflight the entire required pump group;
  do not infer reverse transitions or R2 modes.
- Read back all 16 monitored blocks after every write. Accept only the
  existing recognized curve-mode/schedule behavior. For acknowledged,
  completely unchanged independent blocks 13/16/47, skip the block and
  replan only when the remaining payloads are already authorized. No
  automatic retry. Ambiguous communication or unexpected side effects
  interrupt the operation; inspect the journal and recapture.
- Compare the final observed known fields, schedules, digital assignments
  and measurement routing. Report remaining fields with available LCD
  paths/labels. Raw block differences and excluded IDs are disclosed.
  This is not a full configuration equality or commissioning certificate.
- The full safety capture, isolated BENCH confirmation, journaling and
  target revalidation remain mandatory in the GUI. No direct ID17 writes
  or production writes. Untested target firmware is experimental, not physically validated.

## Acceptance

Run the complete unit suite, including test_adaptive_restore and GUI
regressions. On the isolated 2.15 spare with all loads disconnected,
capture after factory reset, select the private 2.16 source and verify
the projected manual work. Restore, inspect every remaining setting
and the journal, compare the LCD and obtain a fresh full backup after
power-cycle. Complete installation-dependent wiring/measurement routing
manually as appropriate, then recapture and compare. Never publish
private captures. Individual GUI edit authorization is unchanged;
sharing the exact pump validator does not authorize arbitrary edits.


## Physical acceptance, 2026-11-30

Operator reports 192 tests passed and factory-reset isolated 2.15 spare
restored from private 2.16 source in eight planned write operations.
GUI reported 87/87 known settings matching and measurement routing
requiring manual review. Operator confirmed LCD settings after power cycle.

The two supplied full captures were independently checked for record
SHA-256, canonical read requests, response frame lengths, checksums,
ID echoes and payload correspondence. Each contains 72 accepted and
184 rejected IDs; accepted payload lengths match. After power cycle,
15 of 16 restore blocks match byte-for-byte; the only difference is
ID17 offset 11 (source 05, target 0C), consistent with the previously
documented measurement 6 routing. All 87 mapped fields match. Identity
and live/raw differences are not evidence of failed setting writes.
This is isolated 2.15 target acceptance of this configuration, not
general production write or all-firmware acceptance. Private captures
and journals remain local.

The offline GUI and installed backup CLI now compare structurally verified
captures across controller identities and versions, comparing shared mapped
raw field values rather than confidence metadata. The CLI --same-device
option and strict compare API preserve the prior bench evidence guard.
The new comparison regression tests are pending local execution.

## Physical acceptance, 2026-12-01 (PR #50–51)

The operator reported 279 and 284 passing automated tests respectively.
A physical 2.16 source was restored to a different isolated 2.15 controller.
PR #50 restored 79/87 mapped fields and changed the curve type to five points.
PR #51 restored the remaining eight mapped values in three verified writes,
IDs 12, 44 and 14, with Production controller selected, without resetting again.
The final report shows 87/87 mapped values matching, ID17 alone different in
the monitored configuration blocks, and status partial. Final-operation restart
persistence and connected-load operation remain unverified. No private captures
are included.
