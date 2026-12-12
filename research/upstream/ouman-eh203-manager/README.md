# Ouman EH-203 Manager

**Independent, local-first desktop management for Ouman EH-203 heating controllers.**

[Suomeksi – käyttöohje](docs/KAYTTOOHJE.md) · [English user guide](docs/USER_GUIDE.md) · [Report an issue](https://github.com/ollavarma-create/ouman-eh203/issues)

The project aims to extend the useful life of existing heating controllers. It uses their native RS-232 interface rather than replacing the controller or requiring a cloud service.

## Status: desktop beta 0.1.0b1 — maintenance mode

The first public desktop alpha (v0.1.0a1) was published on 30 November 2026. **[Download the available releases](https://github.com/ollavarma-create/ouman-eh203/releases)**. Version 0.1.0a2 introduces structure-based protocol discovery and provisional legacy read support. Independent Windows field testing on firmware 1.43 on 30 November 2026 confirmed physical RS-232 backup acquisition (COM4, complete 0–255 scan); legacy LCD interpretation and Windows write/restore remain unverified. Linux x86-64 AppImage and Windows x64 portable packages are built and smoke-tested in CI. See [desktop packaging and testing](docs/PACKAGING.md) for the test scope, and [third-party license review](docs/BINARY_LICENSE_AUDIT.md) for remaining distribution-related review items.

Firmware **2.15** is the bench-tested write baseline. A factory-reset isolated 2.15 spare was restored from a 2.16 backup: all 87 mapped settings matched after a power cycle; one installation-dependent measurement-routing byte remained different. The operator reported 214 passing automated tests before packaging on 30 November 2026; later CI added packaging and TLS regressions. This is scoped evidence, not a guarantee of full recovery or safe operation under connected loads.

The features below describe **beta 1 (0.1.0b1)**. The initial feature set is complete; the project moves to issue-driven maintenance, with no planned feature expansion. Check Releases for published packages; CI candidates are not releases. See [release notes](docs/RELEASE_0.1.0b1.md) and [firmware compatibility and evidence](docs/COMPATIBILITY.md). The operator reported 287 passing tests on 1 December 2026 and 87/87 mapped settings matching after the staged 2.16→2.15 restore; measurement routing remained manual and final-operation persistence was not verified.

## What you can do (beta 1)

| Feature | Scope |
| --- | --- |
| Monitoring | Live measurements, heating curves and available decoded status; includes T10/T11, route-aware T6 and corrected L2 target; not a replacement for controller alarms or safety systems |
| Backup | Capture all 256 native IDs, validate frames and preserve raw responses |
| Offline inspection | Inspect verified raw data from any firmware; mapped settings and comparison based on recognized layouts |
| Settings editor | 69 mapped non-curve fields on supported 2.15; matching fields in isolated test mode; observed-ID rereads |
| Heating curves | View L1/L2; edit active modern three- and five-point curves numerically or graphically, one circuit per transaction |
| Adaptive restore | Preview and restore supported settings; report remaining discrepancies for manual action |
| Simulation | Built-in read-only demonstration and editable simulator based on a structurally compatible modern-layout backup |
| Documentation | Finnish/English interface, contextual manufacturer manual references, PDF import/download |

## Download and get started

Download the appropriate AppImage or portable ZIP from [Releases](https://github.com/ollavarma-create/ouman-eh203/releases) and check its SHA-256 against the matching published manifest. If downloading a CI artifact instead, extract the outer artifact ZIP first.

- **Linux x86-64:** make the extracted `.AppImage` executable (`chmod +x`) and run it.
- **Windows x64:** extract the portable ZIP into its own folder, then run `OumanEH203Manager.exe` from that folder. Keep the accompanying files together.

See the [packaging notes](docs/PACKAGING.md) for checksum verification and platform-specific details. No physical controller is required for the initial simulator test.

1. Try **Default simulator** → **Start monitoring** without connecting any hardware.
2. For a real controller, select **Serial port – Production controller** (startup default), connect a suitable true RS-232 adapter, select its port, and choose **Probe connection**.
3. Choose **Start monitoring** to inspect live data. Stop monitoring before opening settings tools.
4. Open **Configuration** → **Take backup** and save the complete JSON privately before considering any change.
5. Read the [user guide](docs/USER_GUIDE.md), especially the write restrictions and recovery section. Finnish instructions: [Käyttöohje](docs/KAYTTOOHJE.md).

The native protocol uses **4800 baud, 8N1**, no flow control. It is not Modbus RTU. A USB–TTL cable is not a suitable direct connection. See [hardware notes](docs/HARDWARE.md). Windows requires a functioning driver for the specific USB–RS232 adapter. Unsigned Windows builds may be blocked by Smart App Control or warned about by SmartScreen; see the [packaging notes](docs/PACKAGING.md#windows-security-and-adapters).

### Run from source

Python 3.11 or newer is required. In a clone of this repository, create and activate a virtual environment:

Linux:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[gui]'
ouman-eh203-gui
```

Windows PowerShell (Python launcher installed):

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[gui]"
.\.venv\Scripts\ouman-eh203-gui.exe
```

Developer tests: `python -m unittest discover -s tests -v`. The core CLI is available as `ouman-eh203 --help`.

## Important limitations and safety

- An intact backup and matching decoded values do not prove complete configuration recovery. Installation-dependent wiring, sensor discovery, GSM/SMS settings and unknown fields may need manual work. Never blindly replay raw data.
- Production controller mode permits mapped scalar and active modern curve editing on firmware 2.15. Isolated Test controller mode permits experimental edits of matching fields, including provisional legacy three-point coordinates. Matching layout is not proof of equivalent semantics.
- Modern restore supports 2.15 targets from 2.15/2.16 sources in production mode with explicit approval. Other modern target firmware requires isolated test mode; legacy restore is unsupported. Curve type is changed on the LCD for editing; the restore engine retains its verified 3→5 transition.


- Writing can affect heating, hot water, circulation and alarms. Check installation limits, the controller LCD and actual operation. Connected-load functional acceptance has not been demonstrated. Use an isolated spare for alpha write experiments.
- All changes use a preview, target checks, local safety capture, journal and readback. An unexpected or uncertain result stops the operation; no automatic retry or rollback is promised.

See the [current safety policy](docs/USER_GUIDE.md#writing-and-safety) before using any write function.

## Testing and feedback

Read [alpha test checklist](docs/ALPHA_TESTING.md) and [firmware compatibility](docs/COMPATIBILITY.md). Please [report successful as well as unsuccessful tests](https://github.com/ollavarma-create/ouman-eh203/issues/new?template=firmware-compatibility.md). Simulator-only, read-only hardware and isolated-controller reports are equally useful. Please report OS, application version, firmware (if applicable), adapter model/chipset, expected vs actual behavior and reproducible steps. Never publish raw backups, journals, serial numbers, service credentials or installation identifiers.

## Technical documentation

- [Protocol framing and research history](docs/PROTOCOL.md)
- [Parameter map](docs/PARAMETER_MAP.md)
- [Adaptive restore](docs/ADAPTIVE_RESTORE.md)
- [Expanded settings editor](docs/EXPANDED_EDITOR.md)
- [Curve editor](docs/CURVE_EDITOR.md)
- [Research status](docs/RESEARCH_STATUS.md) and [historical README](docs/RESEARCH_README_2026-11-27.md)
- [Capture inventory](research/CAPTURE_MANIFEST.md)

Some research documents describe earlier milestones rather than current UI behavior. The user guides describe the current beta policy.

## Privacy and license

No telemetry or mandatory cloud services. Backups and journals are local; treat them as sensitive. The application can retrieve a manufacturer manual at the user's request or import a local PDF. Manufacturer manuals are not bundled.

This is an independent reverse-engineering project, not affiliated with or endorsed by Ouman. It is not a certified service tool or a substitute for installation-specific safety procedures. [MIT license](LICENSE) for this project's own code. Binary packages also contain separately licensed third-party components; see [third-party notices](packaging/THIRD_PARTY.md).
