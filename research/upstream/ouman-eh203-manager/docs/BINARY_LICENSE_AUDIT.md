# Binary license review — 0.1.0a1

Status: **open; public binary release not yet approved**. This is a technical
inventory and review, not a legal opinion.

## Reviewed candidate

CI run [46403671713](https://github.com/ollavarma-create/ouman-eh203/actions/runs/46403671713),
commit `25de4fd925568508229ecf91a26e464ffa58e5ae`.
Both actual packages were downloaded, checksums independently verified and
contents inspected on 2026-11-30.

| Package | SHA-256 |
| --- | --- |
| Linux AppImage | `ace5d1721422bd916f691e922ade3bce20676cfc9e1530abeafdf461ab569894` |
| Windows portable ZIP | `597d97f3d2fec5afec325c75811b64f67021c51ab73871a0f64826a4f8fa03d6` |

This candidate is superseded by subsequent packaging/license changes. Do not
reuse these hashes for later candidates.

## Follow-up candidate — 3488103

Both jobs passed in [46409245254](https://github.com/ollavarma-create/ouman-eh203/actions/runs/46409245254).
The actual inner archives were inspected and their SHA-256 values matched the manifests:

- Linux: `8b8ee2bf66fcd682985d279e396421b2f9daa11d92f1f1b60cdf0c5aa7057752`
- Windows: `e8afe99d017d63324cb212c91555771a4ed8b61cf97a356779a92df1ba8f9aee`

Both include the new notices and binary inventory. The Windows compilation
report establishes the origin of all nine app-local Microsoft runtime files.
GitHub's hosted-runner license clarification and Microsoft's REDIST documentation
provide a basis for retaining them. The Python Windows binary license explicitly
addresses onward distribution of Microsoft Distributable Code. See
[SOURCE_AND_RUNTIME.md](SOURCE_AND_RUNTIME.md). There is no identified reason
to abandon the Windows platform or remove the DLLs merely because of their
presence. This does not constitute a legal certification.

## Observations

| Component | Evidence and outstanding review |
| --- | --- |
| Application | MIT license present; source and build workflow public |
| Qt 6.10.3 / PySide6 / Shiboken | Separate Qt libraries, bindings and plugins; Windows wheel license folders only contained commercial-license text, Linux lacked LGPL/GPL texts. Add upstream texts; verify every module/plugin's applicable license and exact corresponding source. |
| Qt PDF / image plugins | QtPdf and QtPdfWidgets present on both systems; Qt's PDFium and embedded third-party code and notices require review against exact wheel builds. See [Qt third-party index](https://doc.qt.io/qt-6.10/licenses-used-in-qt.html). |
| Python | Python 3.11 runtime present; Windows candidate contained Python license, Linux candidate did not. Stage matching upstream text if absent. |
| pySerial 3.5 | Metadata said BSD but no standalone license text was found. Add exact upstream license. |
| Nuitka 2.8.10 | Compiler license and available notices present; determine which runtime/inline components are incorporated, not merely installed. |
| Linux shared libraries | OpenSSL 3, ICU 73.2, bzip2, liblzma, libuuid present; identify exact builds, copyright texts and source obligations. |
| Windows shared libraries | OpenSSL 3, libffi and Microsoft C++ runtime DLLs present. Confirm exact provenance and redistribution terms, including Visual Studio license/REDIST eligibility. |
| AppImage runtime | Pinned runtime 20251108, hash `2fca8b443c92510f1483a883f60061ad09b46b978b2631c807cd873a47ec260d`. Statically linked dependencies include libfuse. Review upstream recipe and required source, notices and relinking materials independently of the payload. |

The initial remediation adds LGPL v3, GPL v3, pySerial, ICU, AppImage runtime
and libfuse license texts from tagged upstream files, stages the CPython
license if missing, and records standalone inventory and selected Linux
build-host copyright files. This is not a complete attribution collection.

## Release gate

- [x] Rebuild and inspect both candidates after initial notice changes (3488103).
- [ ] Verify Qt/PySide/Shiboken exact corresponding source (including patches,
  build configuration and embedded third parties), and arrange source access
  meeting the applicable license terms at the binary distribution location.
- [ ] Review complete Qt/PDFium and plugin attribution texts and include the
  required notices, not only a URL list.
- [ ] Verify exact native-library provenance, notices, and any source delivery obligations.
- [ ] Confirm the final Windows runtime files remain within the documented
  redistribution terms, including the conditions accompanying the Python and
  Shiboken distributions. Retain the runtime unless a specific issue is found.
- [ ] Verify complete AppImage runtime notices and corresponding source/relinking
  materials for its statically linked LGPL components.
- [ ] Verify extracted-package library replacement and record build instructions.
- [ ] Record final artifact hashes and approved distribution contents.

Reference: [Qt LGPL guidance](https://www.qt.io/development/open-source-lgpl-obligations),
[LGPL v3 / GPL v3 texts](https://www.gnu.org/licenses/lgpl+gpl-3.0-standalone.html),
[Microsoft redistribution guidance](https://learn.microsoft.com/cpp/windows/redistributing-visual-cpp-files).

Do not treat passing CI, this checklist, or the upstream license texts alone
as proof of compliance. Do not publish binary candidates until these items
are resolved. Source distribution of the project's own MIT code is separate.

## Alpha 3 candidate follow-up

The new build pin is Nuitka 4.4; PySide6 remains 6.10.3 and pySerial 3.5.
The observations, runtime provenance and hashes above are historical, not
verification of alpha 3 binaries. Review actual candidate inventories,
notices, compilation reports and source/relinking obligations against the
final artifacts. The existing distribution checklist remains open; a green
build is not a license audit.
