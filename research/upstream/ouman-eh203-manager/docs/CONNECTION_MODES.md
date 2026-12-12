# Desktop connection modes (alpha 3)

Production controller is the default desktop connection mode. The test
controller selection is not persisted across application restarts.

- **Serial port – Production controller:** monitoring, backup and inspection
  are available. The same 69 mapped non-curve settings as in test mode
  are available on the supported modern layout and firmware 2.15. Both
  scalar editors use the same read-modify-write planner and transaction
  engine, with an initial full discovery capture and subsequent observed-ID captures. Known manual ranges, known
  enum choices, and numeric mapped mode dependencies are checked for
  changed fields. The existing 50–65 °C domestic hot water setpoint
  envelope is retained. Where manual limits are unknown, the user must
  check the LCD and installation requirements; technical encoding limits
  are not manufacturer limits. Production approval is APPLY, not BENCH.
  This is not a claim that every mapped setting or installation has been
  functionally tested. The active curve editor uses the same production
  envelope for modern three- and five-point curves; legacy curve writes
  remain isolated test-controller operations.
  Production restore uses the shared mapped scalar policy on modern target
  firmware 2.15, with a modern 2.15 or 2.16 source. A different controller
  or firmware requires explicit approval; other targets remain preview-only.
  Disconnect loads and verify commissioning conditions before restoration.
- **Serial port – Test controller:** the registry-driven experimental scalar editor exposes
  the 69 mapped non-curve fields whose individual ID and payload length
  match. It accepts representable values at the mapped resolution; known
  manual ranges and dependencies are shown as warnings. Supply minimum
  must not exceed maximum. It uses initial full discovery and requires
  BENCH EXPERIMENTAL for all such scalar writes. Unknown field semantics
  still require LCD comparison. Desktop restore shares scalar planning;
  curve, schedule and digital-input handling retain their specialized paths.
  The user must verify isolation and disconnected loads and explicitly
  confirm each physical write. Routine bench writes require BENCH instead
  of APPLY; unverified firmware drafts require BENCH EXPERIMENTAL.
- **Default simulator / Backup simulator:** no physical controller writes.

The mode is passed from the desktop to each physical write dialog and
checked before serial write execution. Identity is checked again by the
transaction engine. The mode cannot establish whether a controller is
actually isolated. Existing read-modify-write, safety backup, validation,
journal and readback controls remain in effect.

## Evidence-based expansion

Firmware characteristics (e.g. 1.43 has no five-point curve), observed
block layout, write policy and physical validation evidence are separate.
Reports should identify the tested firmware, operation, field and
observed outcomes (ACK, readback, LCD, restart and functional verification).
A successful isolated experiment is evidence for review, not automatic
production approval. Future production profiles should encode the
approved capabilities and relevant restrictions per firmware/layout.

The scalar editor is shared across both physical modes. Modern three-point
production support uses the same transaction engine. Isolated L1/L2 LCD
and restart acceptance was reported for firmware 2.15. Legacy restore
remains a follow-up.

## Observed read profile

The physical scalar editor discovers IDs 0–255 on its first read in each
dialog. Subsequent reads, pre-write safety captures and post-write captures
reuse the observed accepted IDs and lengths, checking identity first.
All values are read fresh. A modern controller typically needs 72 requests
per capture and a 1.43 controller 65. Rejected/unqueried IDs are never
fabricated in a new capture. The JSON profile `eh203-observed-v1` records
the expected lengths and identity; the original discovery remains on disk.

If an expected response is missing, rejected, malformed or changes length,
or identity changes, the operation stops and the next editor read performs
full discovery. The Full discovery checkbox also forces a new sweep.
Previously rejected IDs becoming available are detectable only by a new
full sweep. The cache is scoped to the open settings dialog, not shared
across ports or application restarts. The explicit backup workflow retains its previous behavior. The restore dialog also
reuses the observed target layout for subsequent target reads. The existing
modern restore engine accepts full or observed captures and restores active
three-point coordinates when source and target use the same mode. Inactive
coordinate differences remain visible in the report. The previously tested
3→5 mode transition remains unchanged; 5→3 requires LCD selection. Production restore is now enabled for the above source/target pair;
physical 2.16→2.15 staged restore acceptance (87/87 mapped fields) was reported after PR #51; ID17 remained manual and final-operation persistence was not verified. See [compatibility evidence](COMPATIBILITY.md).
Factory defaults are recommended for replacement controllers, not required.
The CLI retains its earlier conservative restore policy. Invalid scalar
blocks are left for manual review; the other blocks can be restored.
Readback proves setting equality, not functional commissioning or persistence.
