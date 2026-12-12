# Alpha testing / Alpha-testaus

The purpose of the public alpha releases is to collect evidence on different computers,
operating systems, adapters and EH-203 firmware versions. A simulator-only report is
valuable; physical writes are not required. The controller's own controls and safety
systems remain authoritative. Do not test experimental writes on a running heating installation.

Ensimmäisen alphan tarkoitus on kerätä kokemuksia erilaisista tietokoneista,
käyttöjärjestelmistä, sovittimista ja firmwareversioista. Myös pelkkä simulaattoritesti
on arvokas. Älä tee kokeellisia kirjoituksia käytössä olevaan lämmitysjärjestelmään.

## Test levels

| Level | Equipment | What to test |
| --- | --- | --- |
| A — Package | None | Extract/start, close, restart, language, layout, PDF viewer |
| B — Demo | None | Default simulator, start/stop monitoring, graphs, disabled write actions |
| C — Offline | Private supported 2.15 backup | Inspection, comparison, scenario edits/save/reopen, curve editor |
| D — Hardware read only | EH-203 and working RS-232 adapter | Probe, monitoring, full backup, offline comparison |
| E — Isolated write | Spare controller with loads disconnected | Guarded edit, readback, LCD verification, persistence, scoped restoration |

Never reset or disconnect a running installation for the purposes of an alpha test.
Do not attempt level E until read-only tests pass and a separate manual recovery plan exists.

## Package smoke test (Linux / Windows)

- [ ] Download the intended artifact; verify its published SHA-256 if provided.
- [ ] Linux: execute the AppImage as your normal user. Windows: extract the entire ZIP locally and start the executable.
- [ ] Application starts without installing Python or Qt separately.
- [ ] Serial port is the startup default; no port is automatically opened.
- [ ] Both languages work, including dialogs.
- [ ] Default simulator shows data during monitoring and stops cleanly.
- [ ] Write actions are disabled in the default simulator; backup simulator requires a supported backup.
- [ ] Import a non-sensitive local manual PDF and open it; optionally test the configured manufacturer URL.
- [ ] Close and restart; check retained language and other settings.
- [ ] Record any crash or error, including how the package was launched.

Windows adapter not recognized? Check Device Manager for the exact adapter and COM port.
Use the adapter manufacturer's matching driver. Do not install untrusted driver packages.
Continue levels A and B even when no adapter is available. Record the physical connection as
**blocked by driver/hardware**, not passed or failed by the application.

## Recorded acceptance observations — 2026-11-30

Candidate commit `25de4fd925568508229ecf91a26e464ffa58e5ae`,
Desktop packages run 46403671713:

| Environment | Observed | Remaining limits |
| --- | --- | --- |
| Fedora KDE, x86-64 | AppImage starts; manual PDF import and HTTPS download work after the CA-store fix | Not every interaction or physical operation was repeated with this exact binary |
| Windows 11, x64 | Portable executable starts; default simulator monitoring and dark UI work | Unsigned executable initially blocked/warned; PL2303HXA driver unsupported; physical serial and manual HTTPS not verified |

Suomessa tehdyn Windows-testin sarjaliikenne jäi estyneeksi vanhan PL2303HXA-
sovittimen ajurituen vuoksi. Käynnistys ja oletussimulaattori toimivat.
Smart App Control ja SmartScreen reagoivat allekirjoittamattomaan pakettiin.
Fedora AppImage ja ohjeiden HTTPS-lataus toimivat. Tämä ei ole kaikkien
toimintojen hyväksyntätesti eikä näyttö Windowsin laiteyhteensopivuudesta.

Independent Windows field test, 2026-11-30: firmware 1.43, COM4, complete backup scan. Physical read/backup passed on the tester's setup; the earlier PL2303HXA driver blocker applies only to the original adapter. Exact application build and Windows write/restore acceptance remain unverified.

## Offline and read-only hardware

- [ ] With an existing private 2.15 backup, load the backup simulator and test scenario changes. Do not share the backup.
- [ ] Check that simulator changes do not affect a real serial port.
- [ ] Connect only via the documented native RS-232 interface; verify adapter, serial port and connection.
- [ ] Monitor available measurements and compare them with the controller LCD.
- [ ] Stop monitoring before settings operations; verify serial-port ownership guards.
- [ ] Save a new complete backup to a private folder; open it and inspect 87 mapped fields.
- [ ] Compare two compatible captures and distinguish actual setting changes from raw data differences.
- [ ] Record firmware and adapter model/chipset; do not include device serial number.

## Isolated-controller write tests (optional)

Only for experienced testers, on an isolated spare with loads disconnected. Read the
[English guide](USER_GUIDE.md#writing-and-safety) or [Finnish guide](KAYTTOOHJE.md#kirjoittaminen-ja-turvallisuus) first.

- [ ] Save a complete backup and record installation-specific settings independently.
- [ ] Preview a small permitted 2.15 setting change; cancel once and verify no write occurred.
- [ ] Confirm an allowed change, check actual readback and LCD, then check persistence after controlled restart.
- [ ] On alpha 3 and later builds, test the active modern three- or five-point curve; verify the other circuit is unchanged and compare LCD.
- [ ] Try an invalid draft without sending a write; verify it is blocked.
- [ ] Restore only on an isolated 2.15 target with a documented recovery plan; inspect remaining manual items.
- [ ] On failure or an uncertain result, stop and inspect actual state. Do not retry automatically.

Unverified firmware experiments in alpha 3 and later require initial discovery, matching individual field structure, isolation and explicit confirmation (BENCH EXPERIMENTAL for scalar writes). Restore still requires the modern layout. They are not required for a useful alpha report.

## Report template / Testiraportti

Successful reports are welcome too. Use the [firmware compatibility issue template](https://github.com/ollavarma-create/ouman-eh203/issues/new?template=firmware-compatibility.md) or copy the following to a GitHub issue. Myös onnistuneet testit ovat arvokkaita. See [recorded compatibility evidence](COMPATIBILITY.md).

```text
App version / build:
Package filename and SHA-256 (if known):
Operating system / version / architecture:
Test level(s) A–E:
Adapter model/chipset and driver status (if applicable):
Controller firmware (if applicable; no serial number):
Steps to reproduce:
Expected result:
Actual result:
Passed:
Failed:
Not tested / blocked:
Sanitized error message or screenshot:
```

**Privacy:** raw captures, journals and screenshots may expose controller identities,
installation details, local usernames, credentials or GSM settings. Do not upload
unredacted files. Do not publish manufacturer PDFs. Report only relevant sanitized information.

For a suspected safety issue, discontinue writes and restore safe operation using the
controller and qualified service as necessary. Report the reproducible software behavior
without disclosing private installation data.

[README](../README.md) · [Käyttöohje](KAYTTOOHJE.md) · [User guide](USER_GUIDE.md)
