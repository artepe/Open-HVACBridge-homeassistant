# Heating curve editor

The Heating curves page retains live read-only visualization. All editing
takes place in the dedicated settings dialog. Stop monitoring first.
Select a production controller, isolated test controller or backup
simulator. Green shows the observed curve, orange the local draft.
Accepting a draft does not transmit anything.

## Active curve detection and editing

- ID65 (L1) / ID66 (L2), 31 bytes: mode 0 is five-point, mode 1
  is three-point. Five-point coordinates use Y offsets 1–5 and X
  offsets 6–8; endpoints are fixed at −20/+20 °C. In three-point
  mode the outdoor coordinates are fixed at −20/0/+20 °C and
  only Y offsets 1/3/5 are patched.
- If neither modern curve block is available in full discovery or its
  observed profile, IDs 12/14 first three bytes are provisional
  three-point candidates. This covers the observed 1.43 layout.
  A missing single modern block is not evidence of a legacy layout.
- Each circuit is edited independently. Modern writes predict the
  observed ID12/14 Y1/Y3/Y5 mirror; no separate mirror write is sent.
  A mismatched initial mirror blocks the modern write.
- No curve-type writes here. Change type on the LCD: mode is shared
  on the tested controller and switching modes can recalculate points.

## Write policy

Production firmware 2.15 uses the same envelope for both modern active
curve types (15–70 °C, non-increasing Y). The policy expansion does not
alter the transaction engine. Test mode permits active points within the existing editor
setting range 5–120 °C, integer degrees and increasing X. Rising
segments are warned about. No prior exact transition or one-coordinate
limit. Unknown firmware/layout requires BENCH EXPERIMENTAL confirmation;
test mode on 2.15 requires BENCH. A modeled modern three-point write
in the simulator is not physical validation.

The shared transaction engine takes a fresh safety backup, checks
identity/stale state, journals, checks readback and captures final state.
Only the active curve's known bytes are patched. An acknowledged but
unchanged write is reported as not applied; unexpected mirror changes,
including firmware recalculation of inactive points, stop without retry.
L1 and L2 three-point physical readback and LCD agreement were reported
on the isolated 2.15 controller. The operator also confirmed power-cycle
persistence. Connected-load functional acceptance remains unverified.
The manufacturer documents automatic shape correction in the three-point
LCD menu (manual pp. 4, 34); a serial readback may succeed even when the LCD
subsequently requests a correction. The Manager does not replicate this
unknown correction algorithm.

## Capture optimization

First read discovers 0–255. The next reads and safety/post-write captures
reuse the observed accepted IDs and lengths, as in the scalar editor.
Values are always fresh. A read failure invalidates the displayed snapshot
so the next read discovers again. Explicit backup and restore workflows
are unchanged.

## Physical acceptance

1. Run the full unit suite and Qt regressions.
2. On the isolated 2.15 controller, select three-point mode on the LCD.
   Read the settings, change one L1 point by a small amount, confirm
   and check LCD, readback and journal. Confirm L2 is unchanged.
3. Repeat L2, then check persistence after restart.
4. Repeat with five-point mode and compare the earlier behavior.
5. On isolated 1.43, compare the provisional points with the LCD before
   any write. Test a small change, verify readback, LCD and persistence.
6. Report rejected or unexpected outcomes without publishing private
   captures.

## Previous operator acceptance, 2026-11-30

Operator reported 209 tests passed and the physical five-point editor
working. Subsequent 211 and 214 passing tests and screenshots established
L1 and L2 GUI curve editing in the final PR #31 baseline. Curve-specific
post-restart persistence was not explicitly established.


## Operator evidence, 2026-12-01

PR #48: 272 automated tests passed. Firmware 2.15 L1 five-point center
22→23 °C (production selection) and L1 three-point center 26→27 °C
(test selection) were reported successful on the LCD. Both journals
recorded complete readback, ID65 offset 3 and the expected ID12 mirror
offset 1; other monitored setting blocks were unchanged. Inactive curve
coordinates were unchanged. The journals mark persistence unverified.
This evidence is not a claim of L2 testing or connected-load acceptance.
No private raw captures are included.


## PR #49 operator acceptance, 2026-12-01

274 automated tests passed. After simulating the required sensors and
running Starttitoiminta, L1 and L2 were active basic controllers.
Production selection: L1 points 36/28/21 → 37/29/22 °C and L2
38/29/22 → 37/30/21 °C; both LCD checks succeeded without correction
prompts. The supplied journals report complete immediate readback and
expected mirror changes. The operator separately confirmed persistence
after power interruption; the journals themselves do not establish it.
Earlier L2 examples (60/30/22 and 36/26/22) elicited LCD shape correction
requests. Do not equate protocol acceptance with LCD shape validation.
No private raw files are included.
