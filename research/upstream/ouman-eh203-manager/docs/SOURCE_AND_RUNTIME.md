# Source and runtime notes — 0.1.0a1

The application code is MIT. Its bundled components have their own licenses.
These notes supplement THIRD_PARTY.md and the license files, not replace them.

## Qt for Python 6.10.3

Versioned source locations for the observed Qt modules:

- [Qt 6.10.3 module archives](https://download.qt.io/official_releases/qt/6.10/6.10.3/submodules/):
  qtbase (Core, Gui, Widgets, Network, PrintSupport, DBus, OpenGL and platform
  plugins), qtsvg, qtimageformats, qtwebengine (Qt PDF/PDFium),
  qtwayland (Linux).
- [PySide6/Shiboken 6.10.3 source archives](https://download.qt.io/official_releases/QtForPython/pyside6/PySide6-6.10.3-src/)
- [Qt 6.10 third-party component notices](https://doc.qt.io/qt-6.10/licenses-used-in-qt.html)
- [Qt LGPL obligations](https://www.qt.io/development/open-source-lgpl-obligations)

Qt libraries remain separate. Extract the entire Windows ZIP and replace
compatible shared libraries in the extracted directory; on Linux use
`--appimage-extract` and run `squashfs-root/AppRun` after replacement.
The project does not restrict modification or reverse engineering of the
LGPL-covered libraries for debugging such changes. Its source and Nuitka
build recipe are in the repository. No commercial Qt license is claimed.

The distributor must maintain equivalent access to the actual corresponding
source and the required notices. The versioned upstream archives above are
the starting point, not verified evidence that every wheel patch and build
input or embedded PDFium notice has been covered. See the binary audit.
If available, installed wheel SPDX/SBOM files are included by stage_docs.py.

## Microsoft runtime — Windows only

The Windows candidate at 3488103 contains these files, as recorded by
Nuitka's compilation-report.xml in CI run 46409245254:

| Origin | Destination files |
| --- | --- |
| Visual Studio 2022 Enterprise, VC/Redist/MSVC/14.44.35112/x64/microsoft.vc143.crt | msvcp140.dll, msvcp140_1.dll, msvcp140_2.dll |
| Installed CPython | vcruntime140.dll, vcruntime140_1.dll |
| Shiboken6 6.10.3 wheel | shiboken6/msvcp140.dll, shiboken6/msvcp140_1.dll, shiboken6/msvcp140_2.dll, shiboken6/msvcp140_codecvt_ids.dll |

The duplicate basenames have different hashes; do not assume interchangeability
or delete them merely to reduce size.

- [GitHub hosted-runner licensing clarification, 29 September 2025](https://github.com/actions/runner-images/issues/12945):
  the hosted Visual Studio Enterprise installation is licensed for public and
  private runner use; a separate personal license is not required.
- [Visual Studio 2022 REDIST list](https://learn.microsoft.com/en-us/visualstudio/releases/2022/redistribution):
  eligible release redistributables may accompany applications subject to
  the software license terms; debug_nonredist content is excluded.
- [Microsoft redistribution guidance](https://learn.microsoft.com/cpp/windows/redistributing-visual-cpp-files).
- See the section "Additional Conditions for this Windows binary build"
  in the included Python-LICENSE.txt. It explicitly covers redistribution of
  Microsoft Distributable Code and its downstream conditions.

Microsoft Distributable Code remains Microsoft's copyrighted software and
is not relicensed under this project's MIT license. Its separate conditions
apply to that code only, including preservation of notices, no misleading
endorsement, use on supported Microsoft platforms, no unlawful or malicious
distribution, and the applicable downstream protection requirements.
The MIT license remains applicable to our own source. The presence of the
REDIST files does not by itself establish every downstream condition; review
the applicable terms when redistributing the binary.

## Other bundled components

Use binary-inventory.tsv and the installed dependency and copyright notices
to identify the actual release files. The AppImage runtime, native libraries,
and embedded third-party code have separate obligations. See
[BINARY_LICENSE_AUDIT.md](BINARY_LICENSE_AUDIT.md) for remaining items.
