# Thermia Mega S, tutkimus 6.12.2026

Julkisessa raportissa lähiverkon IP-osoitteet on korvattu dokumentointiosoitteilla ja MAC-osoitteen laiteosa on peitetty.

## Laitetiedot

Käyttäjän toimittamat tiedot: Thermia Mega S, HP-6213-114, 2020, 192.0.2.107, Modbus TCP -oletusportti 502 ja ID 1. Genesis 9.01 (005), alusta 9.00.020, ohjaus 9.01.001, GUI 9.01.002, IO-ohjelmisto 4.52 ja IO-laitteisto 54.

## Suoritetut verkkotestit

| Testi | Havainto |
|---|---|
| `ifconfig en0` | Aktiivinen, MacBook 192.0.2.119/24. Pumpun osoite on samassa aliverkossa. |
| `route -n get 192.0.2.107` | Istunto esti reitityssoketin avaamisen. Valittua reittiä ei vahvistettu. |
| `arp -n 192.0.2.107` | Aluksi välimuistimerkintä en0, 18:62:e4:xx:xx:xx (Nmapin OUI: Texas Instruments). Myöhemmin discover sai tuloksen no entry. Välimuistissa näkymisestä ei voi päätellä nykyistä yhteyttä. |
| Ping | Lähetys pysähtyi Operation not permitted -virheeseen. |
| Tailscale status | Sovellus löytyi. Tilakysely päättyi SIGABRT:iin (134 shellissä). Istunnossa näkyi useita utun-liitäntöjä. Tailscalen yhteyttä, aliverkkoreitin mainostusta ja valintaa ei voitu vahvistaa. |
| TCP 502 | nc ja Python: Errno 1 (Operation not permitted). Automaattinen lupakäytäntö esti myös korotetun yhteystestin. |
| Nmap 7.993 ja discover | 22, 23, 80, 443, 502, 1883, 4840, 8080, 8443, 8883. Nmap enintään 3 kyselyä sekunnissa ilman uudelleenyrityksiä. Jokainen kohdeportti sai paikallisen käyttöestovirheen. Avoimia tai suljettuja portteja ei vahvistettu. |
| HTTP/HTTPS HEAD / | curl exit 7 molemmilla porteilla. Otsakkeita tai käyttöliittymää ei saatu. |
| Modbus status, scan, discover | TCP-yhteys estyi ennen Modbus-pyyntöä. Nolla laitevastausta, nolla Modbus-poikkeuskoodia ja nolla mitattua arvoa. |
| JSON API | Istunto esti myös loopback-sidonnan. |

BMS:n käyttöönotto, TCP/IP-valinta ja portti on tarkistettava paikallisnäytöltä. Valmistajan dokumentoimat paikallisrajapinnat ovat Ethernetin Modbus TCP ja MBe-väylän Modbus RTU. Thermia Online on etäpalvelu. Tälle laitteelle ei vahvistettu HTTP API:a, MQTT-palvelua tai muuta paikallisrajapintaa. [Thermia Mega/Mega Eco v14, s. 4–6](https://www.thermia.fi/media/mgxiv3f0/modbus_mega_genesis_14_x029058en.pdf#page=4)

## Kartat ja versiot

- [CJNE pythermiagenesis](https://github.com/CJNE/pythermiagenesis) tarjoaa paikallisen Modbus-kirjaston. [CJNE thermiagenesis](https://github.com/CJNE/thermiagenesis) rakentaa sen päälle Home Assistant -integraation. Kumpikaan ei yksin vahvista Mega S:n Genesis 9.01 -yhteensopivuutta.
- [Basjesin lähdekokoelmassa](https://github.com/nielsbasjes/modbus-devices/tree/main/modbus-device-thermia-genesis/spec-official) on valmistajan karttoja v10, v12 ja v13. V10-tiedosto löytyi hakemistosta, mutta PDF:n sisältöä ei saatu avatuksi tässä istunnossa. [Yhdistelmäkartta](https://modbus.basjes.nl/devices/thermia/) kertoo versioiden välillä lisätyistä ja poistetuista kentistä. Virallista v9/9.01-karttaa ei löytynyt.
- [Mega v12](https://www.thermia.fi/media/70526/protocol_doc-00079973.pdf) ja [Mega/Mega Eco v14](https://www.thermia.fi/media/mgxiv3f0/modbus_mega_genesis_14_x029058en.pdf) käyttävät esimerkiksi samoja osoitteita FC4/5 kompressorinopeudelle, FC4/15–17 käyttöveden lämpötiloille, FC3/22–23 käyttöveden rajoille ja FC4/315 paisuntaventtiilille. Mega Eco v14 kuvaa lisäksi RSM-turvamoduulia. Vertailu ei takaa v9-tukea.
- PDU-osoite on nollapohjainen. Esimerkiksi FC04/5 vastaa viitettä 30006. FC01:n viitepohja on 1, FC02:n 10001, FC03:n 40001 ja FC04:n 30001. Bittivastaukset puretaan LSB ensin. Analoginen raakasana on 16-bittinen, ja dokumentoiduissa etumerkillisissä arvoissa käytetään kahden komplementtia. Arvo jaetaan skaalauskertoimella. Kaksisanaisten laskurien kokonaissana on MSB × 65536 + LSB.

## Mittausten saatavuus dokumentaation perusteella

| Tieto | Mega v14 -ehdokas tai rajoitus |
|---|---|
| Kompressori | FC02/199 ohjaussignaali, FC04/5 RPM, FC04/48–49 käyttötunnit, FC04/54 nopeusprosentti. Käynnistyslukua ja kompressorin erillistä sähkötehoa ei vahvistettu. |
| Kylmäaine | FC04/7 kuumakaasu, FC04/122–124 kyllästyslämpötilat (kupla/kaste), FC04/127–128 paineet bar(g), FC04/315 paisuntaventtiili. |
| Keruu ja lämmitys | FC04/10–13 keruu, järjestelmän meno ja ulkolämpö, FC04/27 paluu, FC04/18–26 tavoite ja lämmityskäyrä. FC04/39 ja /44 pumppunopeudet. |
| Käyttövesi | FC01/8 sallinta, FC04/15–17 lämpötilat, FC03/22–23 rajat, FC04/47 venttiilin asento, FC04/139 vaihdepyyntö. FC04/1 ensisijainen käynnissä oleva toiminto, FC04/2 käynnissä olevien toimintojen bitit ja FC04/62 jonon ensimmäinen prioriteetti. |
| Jakopiirit | Jakopiiri 1: FC04/40, /43 ja /147 mittaus, venttiili ja tavoite. Kartassa myös jakopiirien 2–5 vastaavia EM-pisteitä. |
| Lisälämmitys | FC02/206 ja /221 ulkoisen lisälämmön ohjaus ja aktiivisuus. Sisäisen vastuksen askel FC04/67 on ohjeessa rajattu Mega S-E:hen ja jätetty Mega S:n lukuprofiilista pois. |
| Energia | FC04/78–80 vaihekohtaiset mittaritehot. FC04/83 (LSB) ja /84 (MSB) sähköenergia, jaettuna kymmenellä. Edellyttää Current limiter -lisävarustetta. Pumpun lämpötuottoa, tuotetun lämmön laskuria ja COP:a ei vahvistettu. |
| Ohjelmistot | FC04/57–59 ohjelmistoversio ja FC04/311–313 ohjausversio. GUI- ja IO-versioille, tyyppitunnukselle ja koneprofiilille ei vahvistettu omia osoitteita. |
| Hälytykset ja estot | FC02/0–2 A/B/C, FC02/60 jakopiirin 1 poikkeama, FC02/36 jakopiirin 1 menoanturi, FC02/225 käynnistysvalmius ja FC04/60 rajoitusajastin sekunteina. Ajastin ei yksilöi kaikkia eston syitä. |
| Hälytyshistoria | Pumpun hälytyshistorian tai Koneen profiili -hälytyksen oman yksityiskohtaisen rekisterin osoitetta ei vahvistettu. |

A-hälytys selittää katkenneen käyttöveden, jos se on edelleen aktiivinen. Thermian Mega-ohje yhdistää koneen profiilin A-hälytyksen profiilin konfigurointiin ja jakopiirin C-hälytyksen menolämpötilapoikkeamaan. Pumpulta ei saatu nykyistä hälytystilaa. Yhtään rekisterikirjoitusta, hälytyskuittausta tai profiilimuutosta ei tehty. [Thermia Mega, käyttöönotto s. 43–45](https://www.thermia.fi/media/70522/thermia-mega-kayttoonotto.pdf#page=43)

## Toteutuksen verifiointi

Testasin simuloiduilla, osiin pilkotuilla vastauksilla FC01–04:n pyynnöt ja purun, negatiivisen signed 16-bit -lämpötilan, poikkeuksen 02 osoitetarkennuksen ja osittaisen tuloksen CSV-viennin. Tarkistin myös 100 pisteen osoitteiden yksikäsitteisyyden, monitorin kolme ryhmää, JSON-reitit testipalvelimella, MQTT Discovery -payloadit, Raksense-välidatan ja 12 pisteen OpenLVI-viennin. Käynnistin monitorin MacBookilla ja se näytti estyneen yhteyden sekä puuttuvat mittaukset oikein. MQTT-brokeria, Home Assistantia ja Raksense Gatewayta ei ajettu tässä istunnossa.

## USB-liitännän tarkistus

Laitteen USB-kaapelin kytkennän jälkeen tarkistin MacBookin USB-väylän komennolla `system_profiler SPUSBDataType -detailLevel mini` ja kahdesti `ioreg -p IOUSB`-komennolla. USB-puussa näkyivät vain Macin kaksi AppleT8103USBXHCI-ohjainta. `ioreg -r -c IOUSBHostDevice -l` ei listannut USB-laitetta. Thermialle tai USB–RS485-sovittimelle ei saatu USB-tunnisteita (VID/PID). `/dev/cu.*` ja `/dev/tty.*` sisälsivät Bluetooth- ja debug-portit. USB-sarjaporttia ei ilmestynyt. USB-tapahtumalokin lukuyritys päättyi virheeseen `Cannot run while sandboxed`.

Thermia määrittelee Mega 2020:n näytön alapuolella olevan USB-portin ohjelmistopäivityksille. Paikallinen Modbus TCP käyttää näytön RJ45-liitäntää. Modbus RTU käyttää BM-kortin MBe-liitäntää, johon Mac tarvitsee USB–RS485-sovittimen. [Thermia Mega 2020, s. 17](https://www.thermia.dk/media/70528/thermia-light_commercial_heat_pumps_2020-web.pdf#page=17) · [Thermian Modbus-ohje, s. 4](https://www.thermia.fi/media/mgxiv3f0/modbus_mega_genesis_14_x029058en.pdf#page=4)

## Käyttäjän myöhempi lukutesti

Käyttäjä vahvisti Modbus TCP -yhteyden normaalista Terminalista ja sai mittausarvoja Genesis 9.01 -laitteesta. Tämä ei ole sama kuin moduulin itsenäinen laitetesti. Virallista 9.01-karttaa ei ole vahvistettu. Yläanturin 200 °C ja käyntitilanteen paluun 0 °C käsitellään erillisinä gatewayn laatupoikkeamina; valmistajan virhekoodeiksi niitä ei ole vahvistettu. Negatiivinen keruulämpötila voi olla normaali. Historiallista käyttäjän otosta ei syötetä live-API:in tai MQTT:hen. Julkinen raportti ei sisällä kohteen todellisia verkkotunnisteita.
