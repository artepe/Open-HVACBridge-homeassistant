# Ouman EH-203 Manager — v0.1.0b1

First beta candidate, following the three public alpha releases. The initial feature set is complete; development moves to issue-driven maintenance.

## Suomeksi

- Käytönvalvontaan lisätty T10 ja T11, T6:n reitityksen mukainen vapaa lämpötilamittaus sekä L2:n korjattu tavoitelämpötila.
- PR #55:n mittaukset testattu Fedora AppImagella ja EH-203 firmwarella 2.15, 3.12.2026. T6 näkyi joko L2-huonelämpötilana tai vapaana mittauksena, ei molemmissa. L2-tavoite vastasi LCD:tä. Normaalia sulkemista ei erikseen raportoitu.
- Riippumaton Windows-testi firmwarella 1.43 vahvisti täydellisen RS-232-varmuuskopioinnin COM4-portin kautta 30.11.2026. Tarkka sovellusversio ei ole tiedossa. Windowsin kirjoitus- ja palautustoimintoja tai tämän beta-paketin fyysistä laiteyhteyttä ei ole vielä varmennettu.
- Kirjoitus- ja palautuspolitiikka ennallaan. Tuotantokirjoitus rajattu tuettuun 2.15-rakenteeseen; muut firmwaret kokeellisia eristetyssä testilaitetilassa. Vanhan rakenteen palautusta ei tueta. Kuormitetun järjestelmän toiminnallista hyväksyntää ei ole tehty.
- Ei uusia ominaisuuksia suunnitteilla. Käyttökokemukset ja virheraportit GitHub Issuesiin.

## English

- Live monitoring adds T10/T11, route-aware free-temperature T6 and corrected L2 target.
- PR #55 readings physically tested on Fedora AppImage with EH-203 firmware 2.15 on 3 December 2026. T6 appeared exclusively as L2 room or free temperature; L2 target matched LCD. Normal shutdown was not separately reported.
- Independent Windows field test on firmware 1.43 confirmed complete RS-232 backup through COM4 on 30 November 2026. Exact application build unknown. Windows write/restore and beta-specific physical hardware acceptance remain unverified.
- Write and restore policy unchanged. Production writes remain limited to the supported 2.15 layout; other firmware is experimental on isolated test controllers. Legacy restore unsupported. Connected-load functional acceptance has not been demonstrated.
- No planned feature expansion. Feedback and compatibility reports welcome via GitHub Issues.

## Packaging / Paketointi

Linux x86-64 AppImage and Windows x64 portable ZIP are intended formats. Existing pins retained: pySerial 3.5, PySide6 6.10.3, Nuitka 4.4. Packages are unsigned. Final CI, SHA-256, package contents, smoke tests and third-party distribution obligations must be reviewed before publishing binaries. The binary license audit remains open; passing CI is not evidence of license compliance.

[Compatibility](COMPATIBILITY.md) · [Käyttöohje](KAYTTOOHJE.md) · [User guide](USER_GUIDE.md) · [License review](BINARY_LICENSE_AUDIT.md)
