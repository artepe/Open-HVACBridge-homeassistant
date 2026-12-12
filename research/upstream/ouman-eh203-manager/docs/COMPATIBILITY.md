# Firmware compatibility / Firmwareyhteensopivuus

[English user guide](USER_GUIDE.md) · [Käyttöohje](KAYTTOOHJE.md) · [Report a compatibility result / Raportoi testitulos](https://github.com/ollavarma-create/ouman-eh203/issues/new?template=firmware-compatibility.md)

Status: 2026-12-03, beta 1 (0.1.0b1), evidence through PR #55.
Alpha 2 (0.1.0a2) has earlier limitations. This is an evidence register, not a firmware
allowlist, certification or promise of complete recovery.

## Observed firmware and current desktop policy

| Firmware | Physical observations | Scalar/curve editing in production mode | Restore |
| --- | --- | --- | --- |
| 1.43 | Two complete reads from one controller; 65 accepted IDs; LCD confirms no five-point option | Read only; isolated test mode exposes matching scalar fields and provisional three-point coordinates | Legacy restore unsupported |
| 1.46 | No verified capture in this register | Read only; matching fields are experimental in test mode | Matching modern layout only in test mode |
| 2.14 | No verified capture in this register | Read only; matching fields are experimental in test mode | Matching modern layout only in test mode |
| 2.15 | Modern 72-ID layout; isolated scalar writes and L1/L2 three-/five-point editor tests; three-point LCD and restart checks | 69 mapped non-curve fields and modern active curves, subject to current policy | Approved modern target for 2.15/2.16 sources; isolated 2.16→2.15 physical evidence |
| 2.16 | Modern 72-ID layout; physical production backup used successfully as restore source | Read only in production mode; target writes experimental | Verified source for 2.15; target restore experimental in test mode |
| Other | Discover actual layout | Read only in production mode; matching mapped fields experimental in test mode | Matching modern layout only in test mode |

"Read only" above refers to production writes, not a promise that all
monitoring fields will decode. Firmware version, observed layout, field
semantics and approved operations are separate. A matching length is not
proof that a field means the same thing. Test controller mode requires
an isolated spare with loads disconnected. Do not test on a running installation.

## Physical evidence, not simulator evidence

- 2026-11-30: isolated 2.15 target, 2.16 source; factory-reset recovery
  produced 87/87 mapped fields matching after restart. ID17 measurement
  routing remained different. See [adaptive restore](ADAPTIVE_RESTORE.md).
- PR #48: 272 tests reported passing; L1 five-point and three-point
  writes on 2.15 matched LCD/readback.
- PR #49: 274 tests reported passing; active L1 and L2 three-point curves
  written on isolated 2.15 with Production controller selected, LCD
  agreement and operator-confirmed restart persistence. The LCD can
  request shape correction even after successful protocol readback.
- PR #50: 279 tests reported passing; physical 2.16→2.15 adaptive restore,
  including 3→5 mode transition; 79/87 matched at that stage.
- PR #51: 284 tests reported passing; three additional verified writes
  (IDs 12, 44, 14) restored the eight remaining mapped fields on the
  same isolated target without resetting again. All 87 mapped fields
  matched on readback. ID17 alone remained different within the 16
  monitored blocks; journal status partial, persistence for this
  final operation not yet verified.

- PR #55, 2026-12-03: Fedora AppImage with firmware 2.15 showed T10 10.3 °C, T11 25.1–25.2 °C, T6 routed exclusively to L2 room or free temperature (30.5 °C), and L2 corrected target matching LCD. Normal shutdown was not separately reported. No new write authorization.

These are scoped tests on isolated hardware. They do not prove every
field, arbitrary input, connected-load function or every firmware.
Independent Windows testing on 2026-11-30 confirmed physical RS-232 backup acquisition on firmware 1.43 (COM4, complete 0–255 scan, 31.6 s). The private capture was reviewed; exact application build was not established. Windows physical write/restore and beta-specific hardware acceptance remain unverified.
No private captures or controller identities are published here.

## Reporting / Raportointi

Successful results are as useful as failures. Use the issue template
linked above; report version, layout if known, OS, adapter, operation,
mode and observed result. Distinguish acknowledgement, readback, LCD,
restart persistence and functional verification. Mark untested items
explicitly. A successful report is evidence for review, not automatic
production approval. Maintainers can reproduce results, update the
registry and add regression tests before changing policy.

Myös onnistuneista testeistä kannattaa ilmoittaa. Kerro sovelluksen
versio, säätimen firmware, käyttöjärjestelmä, sovitin, testattu toiminto,
käyttötila ja tulos. Erottele sarjaportin kuittaus, takaisinluku,
LCD-varmennus, pysyvyys uudelleenkäynnistyksen jälkeen sekä mahdollinen
toiminnallinen varmennus. Merkitse testaamattomat kohdat erikseen.
Kokeellinen onnistuminen ei automaattisesti hyväksy firmwarea tuotantokäyttöön.

GitHub issues are public. Review and sanitize your report; never publish
raw backups, journals, serial numbers, credentials or installation identifiers.
Nothing is automatically uploaded by Manager. / GitHub-ilmoitukset ovat
julkisia. Älä julkaise raakoja varmuuskopioita, journaleja, sarjanumeroita,
tunnuksia tai asennuksen yksilöintitietoja. Manager ei lähetä tietoja automaattisesti.
