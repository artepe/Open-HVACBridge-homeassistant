# Ouman EH-203 Manager — v0.1.0a3

Third public alpha candidate. Independent, local-first desktop management
for Ouman EH-203 heating controllers.

## What's new

- Separate Production controller and isolated Test controller connection modes.
- Dynamic discovery of accepted IDs and faster subsequent reads (typically
  72 IDs instead of 256 on modern firmware).
- Shared planning for 69 mapped non-curve settings and adaptive restoration,
  preserving unmapped bytes; preview, safety capture, journal and readback.
- Numerical and graphical editing of active modern three- and five-point
  heating curves; experimental legacy three-point support in test mode.
- Modern production restore to firmware 2.15 from 2.15 or 2.16 sources,
  including replacement controllers with explicit approval.
- Local, editable compatibility incident reports and bilingual GitHub
  test-report template for successful and unsuccessful tests.
- Improved bilingual layouts, monitoring scroll area, theme-aware curve
  colors, tooltips and explicit window destruction on shutdown.

## Evidence and limits

The operator reported 287 passing automated tests on 1 December 2026.
An isolated 2.15 target restored from a different 2.16 controller reached
87/87 mapped settings matching after staged restoration; measurement
routing remained manual and persistence of the final operation was not
verified. L1/L2 three-point edits on 2.15 were checked against LCD and
after restart. This is not a complete installation recovery or
connected-load safety certification.

Production writes remain limited to the supported 2.15 layout/policy.
Other firmware is experimental in isolated test mode; legacy restoration
is unsupported. Check installation-specific settings, wiring, sensors
and actual operation before commissioning. No automatic telemetry or
upload of reports. Current Windows physical write/restore acceptance
remains unverified.

Build pins: pySerial 3.5, PySide6 6.10.3, Nuitka 4.4. PySide6 6.12.0
(PR #37) is deferred. Linux x86-64 AppImage and Windows x64 portable ZIP
are intended release formats; verify the final successful build and
SHA-256 manifests before distributing. Packages are unsigned.

[User guide](USER_GUIDE.md) · [Firmware evidence](COMPATIBILITY.md) ·
[Report a test](https://github.com/ollavarma-create/ouman-eh203/issues/new?template=firmware-compatibility.md)

## Suomeksi

Kolmas julkinen alfaehdokas. Riippumaton, paikallisesti toimiva
Ouman EH-203 -lämmönsäätimen hallintasovellus.

- Erilliset tuotanto- ja eristetyn testilaitteen yhteystilat.
- Dynaaminen ID-kartoitus ja nopeammat uudelleenluvut (modernissa
  rakenteessa yleensä 72 ID:tä 256:n sijaan).
- Yhteinen 69 muun kuin käyräparametrin muokkaus- ja palautussuunnittelu;
  tuntemattomat tavut säilytetään, esikatselu, turvavarmuuskopio,
  journalointi ja takaisinluku.
- Modernien kolmi- ja viisipistekäyrien numeerinen ja graafinen muokkaus;
  vanhan rakenteen kolmipistekäyrä kokeellisesti testilaitetilassa.
- Tuotantotilan palautus modernista 2.15/2.16-varmuuskopiosta
  2.15-kohteeseen, myös korvaavaan säätimeen käyttäjän hyväksynnällä.
- Paikalliset muokattavat ongelmaraportit ja kaksikielinen GitHubin
  yhteensopivuusraporttipohja myös onnistuneille testeille.
- Selkeämpi käyttöliittymä, vieritettävä valvonta, teeman mukaiset
  käyrävärit, työkaluvihjeet ja hallittu sulkeminen.

Kehittäjän paikallisessa testauksessa 1.12.2026 läpäistiin 287 testiä.
Eristettyyn 2.15-säätimeen palautettiin eri 2.16-säätimen varmuuskopio:
vaiheittaisen palautuksen jälkeen 87/87 tunnistettua asetusta vastasi
lähdettä takaisinluvussa. Mittausreititys jäi käsin tarkistettavaksi,
eikä viimeisen palautusvaiheen pysyvyyttä sähkökatkon jälkeen varmennettu.
L1/L2:n kolmipistekäyrien muutokset 2.15:llä varmennettiin LCD:ltä ja
uudelleenkäynnistyksen jälkeen.

Tuotantokirjoitus on rajattu 2.15:n tuettuun rakenteeseen. Muut
firmwaret ovat kokeellisia eristetyssä testilaitetilassa. Vanhan
lohkorakenteen palautusta ei tueta. Tarkista kytkennät, anturit,
asennuskohtaiset asetukset ja toiminta ennen käyttöönottoa.
Kuormitetun järjestelmän toiminnallista hyväksyntää tai Windowsin
nykyversion fyysisiä kirjoitus- ja palautustoimintoja ei ole varmennettu.

Paketointiin käytetään PySerial 3.5:tä, PySide6 6.10.3:a ja Nuitka 4.4:ää.
PySide6 6.12.0 -päivitys jätetään myöhemmäksi. Tavoitteena Linux x86-64
AppImage ja Windows x64 portable ZIP. Tarkista lopullisten pakettien
onnistunut koonti ja SHA-256-tarkistussummat ennen jakelua. Paketointi on
allekirjoittamaton. Ei telemetriaa eikä automaattista raporttien lähetystä.

[Käyttöohje](KAYTTOOHJE.md) · [Firmwareyhteensopivuus](COMPATIBILITY.md) ·
[Raportoi testitulos](https://github.com/ollavarma-create/ouman-eh203/issues/new?template=firmware-compatibility.md)
