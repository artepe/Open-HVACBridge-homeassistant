# Third-party software notice

Ouman EH-203 Manager's own source is MIT licensed. Binary candidates contain
separately licensed third-party components. Qt and PySide6/Shiboken are used
under their applicable open-source license terms (LGPL v3 where available);
the project's MIT license does not replace those terms. No commercial Qt
license is claimed.

The `licenses` directory includes upstream license texts, installed
distribution metadata and available license files. `binary-inventory.tsv`
records the pre-documentation standalone files and SHA-256 hashes.
`build-dependencies.txt` records the installed Python distributions; the
Linux system package notice inventory, when present, records build-host
package versions and copyright files, not proof of exact binary provenance.

## Source and notices

The [version-specific source and runtime notes](docs/SOURCE_AND_RUNTIME.md)
identify the relevant upstream Qt source archives, Microsoft runtime origins
and applicable distribution conditions. They apply to both platform candidates.

- Application: https://github.com/ollavarma-create/ouman-eh203
- Qt 6.10.3: https://download.qt.io/official_releases/qt/6.10/6.10.3/
- Qt third-party notices: https://doc.qt.io/qt-6.10/licenses-used-in-qt.html
- Qt for Python 6.10.3: https://download.qt.io/official_releases/QtForPython/pyside6/
  and https://code.qt.io/cgit/pyside/pyside-setup.git/
- PySide/Shiboken third-party notices: https://doc.qt.io/qtforpython-6.10/licenses.html
- Python: https://www.python.org/downloads/source/
- pySerial 3.5: https://github.com/pyserial/pyserial/tree/v3.5
- Nuitka 4.4 (alpha 3 build pin): https://github.com/Nuitka/Nuitka/tree/4.4
- ICU 73.2 (observed in the Linux candidate):
  https://github.com/unicode-org/icu/tree/release-73-2
- OpenSSL: https://www.openssl.org/source/
- AppImage runtime 20251108: https://github.com/AppImage/type2-runtime/tree/20251108
- AppImage runtime includes statically linked third-party components:
  review the exact upstream build recipe, licenses and corresponding source,
  including libfuse: https://github.com/libfuse/libfuse
- Windows Microsoft C++ runtime DLLs: Microsoft Distributable Code, not MIT.
  See the applicable conditions and provenance in the source and runtime notes.
  https://learn.microsoft.com/en-us/visualstudio/releases/2022/redistribution

The source locations are starting points for identifying corresponding source;
they are not a claim that exact wheel build inputs or source delivery have
already been established. See the [binary license audit](docs/BINARY_LICENSE_AUDIT.md).

## Library replacement

The Qt shared libraries and Python bindings are separate files. Windows users
can extract the entire ZIP into a private directory. Linux users can extract
the AppImage with `--appimage-extract` and run `squashfs-root/AppRun`.
A compatible rebuilt library can be substituted in the extracted copy, subject
to the library's ABI requirements. This project imposes no prohibition on
modification, reverse engineering for debugging such changes, or relinking
as permitted by applicable licenses. The replacement procedure and the exact
corresponding-source delivery mechanism must still be verified before release.

Manufacturer manuals and private controller captures are not distributed.
These notices and the automated package smoke test are not a completed license audit.
