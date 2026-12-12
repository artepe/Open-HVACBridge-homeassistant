# Desktop UI review — alpha 3

Source review following PR #52. This pass is presentation-only; no write,
restore, capture or firmware-policy logic is changed.

- Main window: separate mode/language and serial/action rows; always-visible
  text mode banner; test mode uses the existing theme-aware write accent.
  Icon-only port refresh/documentation buttons have localized accessible names.
- Monitoring: vertically scrollable dashboard; wrapping text and values;
  manual button names include the measurement.
- Scalar editor: larger row height for edit/info controls, complete field
  and LCD guidance in tooltips, bold mode notice, remove obsolete transition
  wording from the numeric edit prompt.
- Restore: parameter column stretches; other columns size to contents;
  complete names/menu paths and source/target paths in tooltips.
- Curves: mode notice and wrapped curve labels; light/dark palette-specific
  curve colors and matching legend. Existing line styles retained.

## Manual acceptance still required

Run the full regression suite, then inspect both Finnish and English on a
small screen (e.g. 1366×768), normal desktop and 125–150% scaling, with
light and dark OS themes. Check all tabs and settings/curve/restore
dialogs, long file paths, warnings, incident report, manual viewer and
keyboard focus. Scroll where needed. Verify no controls are clipped and
that warnings and disabled states are understandable. Report exact OS,
theme, logical screen size and scale for remaining issues. No physical
write is necessary for this review. A source review and offscreen tests
do not establish visual acceptance on a real Windows or Linux display.


## Shutdown regression

After 286 tests passed, the operator reported a native SIGSEGV on closing
the application on Fedora KDE/Wayland with Python 3.15.2 and PySide6/Shiboken
6.12. The stack was in QObject destruction during PySide's interpreter-exit
cleanup. The exact underlying defect is not yet isolated. The main entry
point now explicitly destroys the window tree and dispatches deferred
deletions before returning, while QApplication is alive. A subprocess
regression checks normal close, destruction and exit status; offscreen
tests cannot establish Wayland-specific acceptance. Repeat real startup/
close several times, including after opening dialogs, before release.


Operator follow-up, 2026-12-01: 287 tests passed in 32.563 seconds; the
original shutdown crash could no longer be reproduced on the Fedora
workstation. PR #53 was merged. This is local acceptance of the fix,
not exhaustive cross-platform display or shutdown acceptance.
