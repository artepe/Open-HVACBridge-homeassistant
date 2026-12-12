# Controller settings editor — historical alpha 2 implementation

These notes describe the earlier 34-candidate editor. For the current alpha 3
shared 69-field editor and production/test policies, see [connection modes](CONNECTION_MODES.md)
and [user guide](USER_GUIDE.md).

The Controller settings dialog now presents the 87 mapped fields, grouped
by circuit/function, with a search and an optional software-editable filter.
Named enum values and available LCD paths/manual pages are shown.
Unmapped write transitions remain manual-only. Curves are displayed for
inspection; dedicated curve editing is a separate milestone.

The previous 13 draft candidates are retained. The expanded planner adds
15 scalar candidates with documented display-unit limits and existing
restore-validator rules, plus six exact experimental transitions. These
are candidates, not 34 universally writable or physically verified fields.
Exact pump and alarm transitions use the existing probe dependency
validator, with the original direction and bounds. Unsupported reverse
transitions, coupled relay changes and unknown routing are not inferred.

The expanded editor uses the existing draft transaction path: stale
snapshot checks, independent safety backup, risk-specific confirmation, journaling,
complete monitored-block readback and fresh observed capture. A single
acknowledged but unchanged write is reported as not applied and is not
retried. An unexpected or uncertain outcome interrupts the operation;
read the actual state before any new edit. The GUI indicates manual
changes and LCD guidance. Multi-step writes still stop on unexpected
readback; no automatic continuation or rollback is claimed.

Firmware 2.15 remains the existing bench-tested profile. Other firmware
versions may be assessed with a complete 256-ID capture, matching model,
accepted IDs and exact payload lengths. Matching structure is not proof
of field semantics or write behavior. The GUI explicitly warns and requires
BENCH EXPERIMENTAL for each single-parameter trial. Full safety and
post-write captures are required for these trials. A differing layout
blocks writes. Experimental firmware and non-routine edits require isolated loads.
Legacy single-probe and strict draft APIs retain their original scope.
The restore dialog's target firmware policy is unchanged in this PR.

## Acceptance

- Run the full unittest suite and GUI regressions.
- With all loads disconnected on the isolated 2.15 controller, read
  settings, change one benign mapped value (e.g. L1 outdoor delay),
  preview, confirm BENCH, inspect journal and compare the LCD.
- Try a documented exact alarm transition only if its actual initial
  state and all dependencies match. A blocked transition must not send
  a write. No automatic retry.
- Verify grouping, search, manual-only guidance and enum presentation.
- After power cycle capture again and compare. Do not publish private
  captures. Physical acceptance of newly exposed scalar candidates
  remains pending; non-2.15 write behavior is not established. Synthetic
firmware-number changes in simulator tests are not physical evidence.

## Risk-based confirmation

The expanded 2.15 draft path permits button confirmation for L1 room
setpoint, DHW setpoint and L1/L2 parallel shift only, based on recorded
isolated physical write/readback evidence. All other scalar edits (including
PID, alarms, relays and pump settings), mixed drafts containing them, and
legacy probe APIs retain BENCH isolation confirmation. Unverified firmware
retains BENCH EXPERIMENTAL. A normal confirmation explicitly asks the
operator to check site limits and operation; connected-load functional
acceptance has not been demonstrated. This is a limited alpha authorization
policy, not safety certification. All technical checks are unchanged.
