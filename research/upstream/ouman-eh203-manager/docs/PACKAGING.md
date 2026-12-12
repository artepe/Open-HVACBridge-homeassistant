# Building and testing desktop packages

The **Desktop packages** workflow builds candidate packages on Ubuntu 22.04 x86-64
and Windows Server 2022 x64 using Python 3.11 and pinned Python build dependencies
in `requirements-build.txt`. It runs the full unit suite, a source smoke test,
Nuitka standalone compilation with the PySide6 plugin, and a smoke test from the
actual final package. Linux additionally exercises the source and standalone
application with X11/XCB under Xvfb before creating the AppImage. Qt plugin
loader logs and shared-library resolution are retained as build diagnostics.
No controller is used by these automated tests. Beta 1 retains the existing pins: pySerial 3.5,
PySide6 6.10.3 and Nuitka 4.4. The PySide6 6.12.0 update (PR #37) is deferred
because its earlier Linux GUI tests and Windows package smoke test failed.
The workflow runs on qualifying pull requests or manual dispatch, not every
push to main.

## Obtain candidate packages

Open the [Actions page](https://github.com/ollavarma-create/ouman-eh203/actions),
select Desktop packages, and open the successful run for the commit being tested.
Download the relevant artifact (GitHub may require login):

- `eh203-0.1.0b1-linux-x86_64`: Linux AppImage, SHA256SUMS.txt, smoke result and AppImage tool hashes.
- `eh203-0.1.0b1-windows-x64`: Windows portable ZIP, SHA256SUMS.txt and smoke result.

GitHub wraps artifacts in ZIP files; extract that outer ZIP first. The Windows
artifact contains a second, actual portable ZIP. Extract that entire ZIP before
starting OumanEH203Manager.exe. Do not copy just the executable.

On Linux, in the extracted artifact directory:

```sh
sha256sum -c SHA256SUMS.txt
chmod +x Ouman-EH203-Manager-0.1.0b1-linux-x86_64.AppImage
./Ouman-EH203-Manager-0.1.0b1-linux-x86_64.AppImage
```

On Windows PowerShell, in the extracted artifact directory:

```powershell
Get-FileHash -Algorithm SHA256 .\Ouman-EH203-Manager-0.1.0b1-windows-x64.zip
Expand-Archive .\Ouman-EH203-Manager-0.1.0b1-windows-x64.zip -DestinationPath .\EH203
.\EH203\OumanEH203Manager.exe
```

Compare the hash against SHA256SUMS.txt from the intended CI run. A matching
hash is an integrity check, not a publisher signature. Candidate packages are
unsigned. Do not bypass OS warnings indiscriminately; verify provenance.
AppImage uses bundled Qt and the host's Linux ABI and graphics stack; not all
Linux distributions or older systems have been tested.

## Windows security and adapters

The Windows candidate is unsigned. Manual testing on Windows 11 on 30 November
2026 observed Smart App Control blocking the executable, followed by a
SmartScreen unrecognized-app warning. These messages did not identify a specific
malware detection. Startup and default simulator monitoring subsequently worked.
Verify the package's provenance and SHA-256; do not disable antivirus, driver
signature enforcement or managed security policies to use the application.
If local policy blocks the package, report it as blocked or use a separate test
environment. The application does not require administrator privileges for normal use.

The available Prolific PL2303HXA USB–RS232 adapter was identified in Device
Manager as phased out since 2012. The same adapter works on Linux, but the
Windows driver did not expose a usable serial connection. An independent Windows tester subsequently completed physical RS-232 backup acquisition on firmware 1.43 (COM4, 2026-11-30). Windows hardware writes, restore, manual HTTPS downloads and beta-specific physical acceptance remain unverified. Use a true RS-232 adapter with a supported driver; never use an
untrusted legacy driver package. The original adapter issue is recorded as driver-blocked, not an application serial test failure.

## What the tests establish

The smoke test checks startup with serial mode selected but no connection,
demo mode guards, simulated protocol and curve decoding, translation, atomic
local JSON replacement, PDF generation/import, editor constructors and a verified
HTTPS context with a non-empty CA trust store. This is an offline check; it does
not contact the manufacturer's server or verify its current certificate chain.
Linux manual downloads use the host CA bundle (including Fedora's system trust
store); explicit SSL_CERT_FILE/SSL_CERT_DIR overrides are respected. Windows
uses Python's default certificate discovery. Certificate and hostname checks
remain mandatory.
It does not establish physical serial communication, connected-load operation,
Wayland compatibility, every GUI interaction, or persistence after physical
power loss. Linux packaged smoke runs under Xvfb with xcb, using extract-and-run
rather than testing a real FUSE mount. Windows packaging and tests do not install
or validate USB–RS232 drivers.

Windows initially leaves the serial port empty unless a prior selection was
saved. Select the actual COM port from the list. pySerial retains its existing
exclusive-access option. File data are flushed before a same-directory
replacement on both platforms; Windows skips the POSIX directory descriptor
flush. Crash/power-loss durability depends on the platform and filesystem.
No claim of equivalent directory metadata durability is made.

Use [alpha checklist](ALPHA_TESTING.md) to record manual Fedora and Windows
testing. Test default simulator before connecting hardware. If a Windows driver
is missing, mark hardware tests blocked and continue hardware-free testing.
No private captures should be included with distributed candidates.

## Third-party source and runtime notes

See [SOURCE_AND_RUNTIME.md](SOURCE_AND_RUNTIME.md) for versioned upstream source
locations and Windows runtime provenance. Both Linux and Windows remain intended
release platforms. No separate commercial Visual Studio purchase is planned.

## Release gate

- Both intended CI package jobs pass on the selected commit.
- Verify artifact SHA-256, package identity and intended contents.
- Manually test Fedora AppImage and Windows portable package; report untested or
  driver-blocked functionality explicitly.
- Review the [binary license audit](BINARY_LICENSE_AUDIT.md), bundled license texts, Qt/PDFium and other third-party notices and
  corresponding source/relinking obligations against the exact built packages
  (see `packaging/THIRD_PARTY.md`). Check the build tool hashes and dependency
  inventory. This workflow is not a reproducible-build or license audit.
- Review release notes and known limitations; publish the selected artifacts
  as a pre-release `v0.1.0b1` with a SHA-256 manifest and corresponding source.
  No automatic release or tag is created by the workflow.

For subsequent builds, use the same validated package versions or review the
Dependabot PRs and retest. Never automatically merge dependency changes.
