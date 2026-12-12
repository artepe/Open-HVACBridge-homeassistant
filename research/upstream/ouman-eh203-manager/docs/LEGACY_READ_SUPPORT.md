# Legacy EH-203 firmware (alpha)

Two complete acquisitions from the same firmware 1.43 controller had 65
accepted and 191 rejected IDs, with matching accepted-ID lengths.
Compared with the modern 2.15/2.16 layout, IDs 58 and 59 return two bytes
instead of four; IDs 60–66 are rejected. A field check of the controller's
LCD menus also confirmed that firmware 1.43 does not offer a five-point
heating curve.

## Compatibility policy

Firmware identification is separate from structural recognition and write policy. Versions other than the tested baseline 2.15 display a warning. Production writes require the supported firmware/layout; other versions may be investigated in isolated test mode. See [compatibility evidence](COMPATIBILITY.md).

- Every complete, structurally valid raw capture can be saved and inspected.
- Any version with the observed legacy structure exposes provisional settings
  from IDs 12, 13, 14, 16, 44 and 47. Check every value against the LCD.
- Any version with the modern structure exposes the existing mapped fields,
  with provisional interpretation outside the tested baseline.
- Unknown structures remain available for raw inspection and comparison.
  Mapped scalar candidates can also be shown provisionally when their
  individual block lengths match, irrespective of the rest of the layout.
- Candidate three-point curves: IDs 12 and 14, first three bytes, at outdoor
  temperatures -20, 0 and +20 °C. These are provisional until LCD comparison
  confirms the layout. Live monitoring falls back after a valid rejection
  of ID 65/66 on an identified EH-203, irrespective of firmware version.
- Firmware 1.46 is not yet physically captured; matching legacy or modern
  layouts are recognized without adding its version number.
- In desktop Test controller mode, the registry-driven scalar editor
  permits experiments with mapped non-curve fields in individually matching
  blocks. Full discovery, exact wire encoding, isolated-device approval,
  fresh backup, journal and readback remain required. Manual ranges and
  dependencies are advisory warnings; supply minimum cannot exceed maximum.
  Missing unrelated blocks do not prohibit a matching candidate. LCD and
  functional verification are still needed. Three-point curve coordinates
  can also be edited experimentally in test controller mode, using IDs 12/14
  when neither modern curve block is available.
- Restore and backup-based simulation still require the modern layout.
  Modern layouts retain their existing experimental write safeguards.
  No partial-layout write has yet been physically verified; a structural
  match does not establish field semantics or physical compatibility.
- Bad checksums, malformed responses, incomplete or modified captures remain
  rejected. A structurally verified capture is not a guarantee of
  restorability.

Regression tests synthesize the observed legacy structure from an existing
test fixture; no private field capture or device identity is published.
