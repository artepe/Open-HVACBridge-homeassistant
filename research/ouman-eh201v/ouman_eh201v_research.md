# Ouman EH-201/V:n natiivi RS232

Tutkimus 10.12.2026. Sarjaliikenne vahvisti mallikoodin `201V`, version
`1.28` ja ohjelmiston päiväyksen 15.10.2007. Säädin antoi datapaketin
**58 ID:lle** ja hylkäysvastauksen **198 ID:lle** osoitealueella 0–255.
Datapaketti osoittaa lukureitin. Sen kenttien merkitys vaatii oman näytön.

## Laitteisto ja yhteyden muodostus

- MacBook Air M1 ja Waveshare WS-26630 RS232-tilassa. Päätevastus NC.
  Oumanin A/TX → RX_B, B/GND → GND, C/RX → TX_A, D → B.
  [Waveshare](https://www.waveshare.com/wiki/USB_TO_RS232/485)
- `ls /dev/cu.*` ja `ls /dev/tty.*` näyttivät saman FTDI:n callout- ja
  tty-portit. Ajuri käyttää macOS:n `/dev/cu.usbserial-…`-porttia.
  `ioreg -p IOUSB -l` ja pySerial tunnistivat FT232R USB UARTin
  tunnuksella `0403:6001`. `system_profiler SPUSBDataType` palautti
  tyhjän USB-listan. Porttiparia tarkistettiin `lsof`:lla.
- Natiivi suora yhteys käyttää 4800 baud, 8 databittiä, ei pariteettia,
  1 stop-bittiä ja ei vuonohjausta. EH201V:n sisältävä taloLogger 1.8d
  määrittää nämä. Trendin `OMSER.INI` tukee 4800 baud ja 1,5 s:n
  vastausodotusta. UARTin avaus ja lyhyt tasaantumisaika riittivät.
  [taloLogger](https://olammi.iki.fi/sw/taloLogger/download.php)
  [Ouman Trend](https://ouman.fi/ouman-sovellukset/)
- Ensimmäinen passiivinen kuuntelu päättyi pySerialin macOS-lukuvirheeseen.
  Uusinta ei-estoisella lukemisella vastaanotti 10 sekunnissa nolla tavua.
  Aktiiviset lukupyynnöt tuottivat vastauksen tyypillisesti noin 35–60 ms:ssa,
  pitkät lohkot hitaammin. Ajuri jättää avauksen jälkeen 0,5 s
  ja lukuviestien väliin vähintään 0,18 s.

## Kehykset ja virhevastaukset

| Tapahtuma | Kehys ennen tarkistussumman tulkintaa |
|---|---|
| Lue ID | `02 81 02 00 ID SUM` |
| Positiivinen lukuvastaus | `02 06 LEN 00 ID DATA… SUM` |
| Havaittu vaihtoehtoinen lukuvastaus | `02 02 LEN 00 ID DATA… SUM` |
| Fyysiset hylkäykset | `02 05 02 00 FF 06`, `02 01 02 00 FF 02` |
| Kirjoitus lähteissä | Sama kehysrakenne, operaatiokoodi `82` ja pituus 2 + datan pituus |

`LEN` laskee osoitteen kaksi tavua ja datan. Kehyksen kokonaispituus on
`LEN + 4`. `SUM` laskee yhteen status- tai operaatiotavun, pituuden,
osoitteen ja datan modulo 256. Aloitustavu `02` jää summan ulkopuolelle.
Esimerkiksi ID 24:n pyyntö on `02 81 02 00 18 9B` ja tavallinen
vastaus oli `02 06 04 00 18 86 5A 02`.

ID 1 palauttaa laitteen tiedot. Datan tavut 0–3 ovat sarjanumero
little-endian-järjestyksessä, 4–7 ASCII-mallikoodi, 8 version sadasosat ja
9–17 päiväysteksti. ID 2 palautti etenevän paikalliskellon muodossa
vuosi (u16 big-endian), kuukausi, päivä, tunti, minuutti ja sekunti.
Kello näytti tutkimuksen aikana 15.11.2023, joten sitä ei käytetä näytteiden
aikaleimana. ID 3 antoi saman kellon muodon. [atoid/ouman](https://github.com/atoid/ouman)

Koe keskeytettiin, kun ID 46/47:n kohdalla vastauksissa näkyi poikkeava
statustavu ja vertailuluku poikkesi normaalista. Mallitunniste ja
tunnettujen pisteiden datat täsmäsivät myöhemmässä vertailussa statuksilla
`06` ja `02`, ja vastausten tarkistussummat olivat oikeat. Asiakas
laskee `02`-vastaukset erikseen ja tarkistaa pituuden, osoitekaikun ja
summan. Yksittäisissä avauksissa nähtiin myös `2E`, jonka asiakas raportoi
protokollavirheenä. Pidemmän tauon jälkeen tavallinen `06` palautui.
Tarkka syy ja ID 46/47:n vaikutus vastaustavuun jäivät avoimiksi.

Myöhemmän otoksen hylkäysstatus `01` tunnistettiin datattomasta
`00 FF` -osoitteesta ja oikeasta summasta. Kartoitusta jatkettiin
osissa vähintään 0,5 s:n lähetysvälillä ja ID 24:n vertailuluvulla
16 osoitteen välein. Ehdottomat keskeytysehdot olivat epäonnistunut
vertailuluku, I/O-virhe tai kolme peräkkäistä poikkeavaa vastausta.
Tulos kattaa tunnetun `00 ID` -muodon. Tuntemattomien kahden tavun
osoiteavaruuksien merkitys jäi avoimeksi.

Lähdekoodien kirjoituspolku on `82` ja osakenttien tapauksessa
lue–muokkaa–kirjoita. EH201V:n kirjoituskuittaukset ja takaisinluvun
käytös ovat tutkimatta. Tutkimuksen TX-lokin operaatiokoodi on aina
`81`. [taloLogger](https://olammi.iki.fi/sw/taloLogger/download.php)
[EH-203 Manager](https://github.com/ollavarma-create/ouman-eh203)

## Tunnistetut pisteet ja jatkotutkimus

| ID | Merkitys | Aineisto ja havainto |
|---:|---|---|
| 1 | Laite, versio, päiväys ja sarjanumero | Fyysinen vastaus ja EH-200-lähdekoodin kenttäjako. |
| 2, 3 | Paikalliskellon formaatti | Fyysiset lukuvastaukset ja EH-200-lähdekoodin kenttäjako. |
| 24 | LV-menolämpötila | EH-201/V-profiili, i16 BE / 100 °C. Fyysinen `86 5A` vastaa EH-203:ssa anturin irrotuksessa havaittua vikamerkkiä. Tarkka anturivian syy on avoin. |
| 25 | LV-kiertolämpötila | EH-201/V-profiili, i16 BE / 100 °C. Fyysinen `00 00`. Käytettävissä oleva anturi jäi varmistamatta. |
| 33, 34, 41 | Mittaus 9, 10 ja 11 | EH-201/V-profiili, i16 BE / 100 °C. Fyysiset `00 00`-arvot käsitellään tulkinnanvaraisina. |
| 45 | Tilasana | Fyysinen u16 BE `FE 03`. Trendin EH-201/V-maskit ovat Dig1 `0x01`, Dig2 `0x02`, rele 1 `0x08`, rele 2 `0x10`. Otoksessa molemmat tulot 1 ja molemmat releet 0. |
| 51 | LV-venttiilin ilmoittama asento | EH-201/V-profiili ja fyysinen u8 `1E`, eli 30 %. |
| 16 | Todennäköinen LV-asetuslohko | Fyysisesti luettu 31 tavua. Osakenttien nimet, rajat ja skaalaukset ovat vielä vertailutulkintoja. |

Trend 2.10:n asennuspaketti purettiin ajamatta Windows-asenninta.
Mallikohtainen tiedosto on `app/xml/EH-201V.xml`. Sen SHA-256 on
`0e32fc96c4f4b2341f11128dd01092fa59722de1db1ee7f3ed2a39ced97e90e9`.
Tiedoston juurielementin laitemerkintä on EH-203. Tiedoston nimi,
EH201V:n taloLogger-profiili ja fyysiset vastauspituudet tukevat taulukon
mittausreittejä. [Ouman Trend](https://ouman.fi/ouman-sovellukset/)
[taloLogger EH201V](https://olammi.iki.fi/sw/taloLogger/oumanSerial.php)
[EH-203:n anturivikakoe](https://github.com/ollavarma-create/ouman-eh203/blob/main/docs/HARDWARE.md)

ID 16:n datan offset 1 antaa arvon 500. EH-203:n vertailuskaala 0,1
antaisi 50,0 °C. Samalla kenttäjaolla offsetit 6, 9, 11, 13 ja 19
antaisivat ylärajan 65 °C, P-alueen 70 °C, I-ajan 18 s, D-ajan 0 s
ja pika-ajon 5 %. Useita arvoja esiintyy myös EH-201/V:n ohjekirjan
esimerkeissä. Tarkista kytketyn yksilön LCD-arvot, ennen kuin näitä
käytetään asetuksina tai analyysin lähtötietoina. Hypoteesit on kirjattu
JSON-karttaan ja lohkon HEX varmuuskopioon. [EH-201/V-ohje, s. 4, 15–16 ja 22](https://ouman.fi/documentbank/EH-201V__manual__en.pdf)
[EH-203:n vertailukartta](https://github.com/ollavarma-create/ouman-eh203/blob/main/src/ouman_eh203/registry.py)

ID 42 on mahdollinen käyttötapaan liittyvä kaksitavuinen tila. ID 46:n
lohkossa on kellon muotoa vastaava jakso, jonka tarkoitus jäi avoimeksi.
ID:t 100 ja 101 antoivat nollalohkot. Täydellinen hälytyslista ja
-historia, venttiilin toimintatila, fyysisen venttiilin palautetieto,
valinnaisen mittauksen 4 ja ennakointianturin natiiviosoitteet sekä
huoltotietueiden kentät odottavat varmennusta. Myös ID 25:n
00 00:n merkityksen erottelu vaatii vertailun toimivaan anturiin.

## Diagnostiikan käyttökelpoisuus

| Analyysi | Tarvittava ja käytettävissä oleva näyttö |
|---|---|
| Lämpötilan vakaus | Minimi, maksimi, keskiarvo ja hajonta vähintään kolmesta kelvollisesta näytteestä. Tutkittu yksilö antoi vikamerkin. |
| Venttiilin sahaaminen ja liikkeet | Ilmoitetun asennon muutokset ja suunnanvaihdot näkyvät näytepareista. Mittausväli ja ilmoitetun asennon luonne rajaavat havainnon. |
| Säätöpoikkeama ja ylilämpö | Tarvitaan kelvollinen menolämpö sekä varmennettu aktiivinen asetusarvo tai hälytysraja. |
| Anturiviat | Vikamerkki näkyy ongelmaentiteettinä. Valinnaisten anturien nolla-arvot näkyvät puuttuvina. |
| Kiertolämpötilan poikkeama | Tarvitaan kytketyn anturin kelvollinen näytesarja ja vertailuarvo. |
| PID-optimointi | Tarvitaan varmennetut asetuskentät ja mittausjakso kuormituksen muuttuessa. |
| Tiedonsiirtovirheet | Aikakatkaisut, hylkäykset, epäkelvot kehykset, poikkeavat statukset ja I/O-virheet ovat erillisiä laskureita. |

## Työkalut

Tutkimushaara on `feature/ouman-eh201v-native`. Yhteinen natiiviajuri on
OpenLVI:n `ouman_native`-paketissa. Service Pro ja CLI käyttävät samaa
pakettia. Ajuri todentaa säädinmallin lukupaketista. Malliprofiili voidaan
laajentaa EH201L-, EH202- ja EH203-laitteisiin omien mittausten jälkeen.

```sh
source ~/.venvs/ouman-eh201v/bin/activate
python ouman201.py detect
python ouman201.py info
python ouman201.py read
python ouman201.py read 16 24 45 51
python ouman201.py live
python ouman201.py alarms
python ouman201.py backup
python ouman201.py diagnostics
python ouman201.py --log /tmp/ouman-rs232.log diagnostics --passive 10
python ouman201.py --output /tmp/ouman-scan.json scan --start 0 --end 255
```

`--port auto` valitsee ainoan FT232R:n. Useamman adapterin tapauksessa
valitse portti `--port`:lla. Linux-kohteessa vakaa
`/dev/serial/by-id/…`-polku on käyttökelpoinen. Käytä sarjaporttia
yhdestä sovelluksesta kerrallaan. `backup` tallentaa tunnetun
asetuslohkon HEX-otoksen. Tallenteen kattavuus on ID 16, joten
palautus- tai täydellistä laitekuvaa tarvittaessa tarvitaan lisätutkimus.

Service Prossa valitse **Ouman EH-201/V · RS232**, jätä portti tyhjäksi
automaattiselle valinnalle ja yhdistä. Parameter Engineeringissä on oma
EH-201/V-profiili ja paikallinen asetuslohkon tallennus. Hälytys-, protokolla-
ja raporttinäkymissä näkyvät anturihavainnot, sarjaistunnon HEX ja terveystulos.

Home Assistantissa asenna OpenLVI Bridge ja valitse **Ouman → EH-201/V**.
Anna `auto` tai laitteen järjestelmäpolku. USB-adapterin tulee näkyä
HA-prosessille. HA Core 2026.12.1:n erillisessä macOS-koeajossa
määritysvirta, 17 entiteettiä, diagnostiikka ja poistaminen käytöstä
toimivat fyysisellä laitteella. HAOS:n USB-läpivienti ja käyttöliittymä
ovat erillisiä asennusympäristöjä. MQTT:tä ei tarvita suorayhteyteen.

## Lähteet ja lisenssit

- [taloLoggerin EH201V-kuvaus](https://olammi.iki.fi/sw/taloLogger/oumanSerial.php) ja
  [1.8d-jakelu](https://olammi.iki.fi/sw/taloLogger/download.php).
  Ei-kaupallinen freeware/donationware. Protokollahavainnot ja
  pisteiden numeeriset tunnukset tarkistettiin. Jakelukoodia ei kopioitu.
- [aalien/ouman](https://github.com/aalien/ouman), commit `50e6e72`, MIT.
  Kehys ja ACK EH-203:lle.
- [atoid/ouman](https://github.com/atoid/ouman), `b4ddc0d`, MIT.
  EH-200:n ID 1:n tunnistetiedot ja kellon formaatti.
- [ollavarma-create/ouman-eh203](https://github.com/ollavarma-create/ouman-eh203),
  `6e98af6`, MIT. Lukukartoituksen ja anturivian vertailuhavainnot.
- [Muljunen/ouman-to-ha](https://github.com/Muljunen/ouman-to-ha),
  `f266ba2`. Tarkistetussa puussa ei ollut lisenssitiedostoa. Projekti
  paketoi taloLogger-lukijan MQTT-julkaisijaan. Sen koodia ei kopioitu.
- [Oumanin lataukset](https://ouman.fi/downloads/),
  [Trend 2.10](https://ouman.fi/ouman-sovellukset/) ja
  [EH-201/V-ohjekirja](https://ouman.fi/documentbank/EH-201V__manual__en.pdf).
  Valmistajan pakettia tai profiilitiedostoa ei jaeta tässä repossa.
  Uusi ajuri perustuu lähteistä ja laitteelta varmennettuihin protokollatietoihin.

## Varmennus

Service Pron macOS-paketin sisältämä palvelu testattiin selaimessa
fyysisellä Oumanilla. USB-tunnistus, live-mittaukset, venttiiliasennon
kuvaaja, parametriselain, HEX-liikenne, anturihavainnot, lohkon
varmuuskopiointi ja terveysraportin JSON-vienti toimivat. App-paketin
paikallinen allekirjoitus tarkistettiin.

OpenLVI:n 89 testiä ja Service Pron 43 testiä läpäisivät. Uusi
regressioaineisto kattaa pilkotun vastaanoton, kaiun, tarkistussumman,
väärän osoitekaikun, molemmat hylkäyskehykset, vaihtoehtoiset
statukset, aikakatkaisun ja seuraavalla avauksella palautuvan yhteyden.

## Aineisto

- [Parametrikartta JSON](ouman_eh201v_parameter_map.json) ja
  [CSV](ouman_eh201v_parameter_map.csv) sisältävät kaikki 256 osoitetta.
- [Regressiokehykset](../../tests/fixtures/ouman_eh201v/frames.json)
  ovat fyysisestä lukulokista. ID 1:n sarjanumero on nollattu ja
  tarkistussumma laskettu uudelleen.
- [Julkinen sarjaloki](ouman_eh201v_raw_serial.log) säilyttää TX-paketit
  ja RX-lukujen aikaleimat. ID 1:n sarjanumero on nollattu ja
  tarkistussumma päivitetty. `XX` merkitsee tuntemattomien lohkojen
  peitettyä dataa tai kehystämättömiä tavuja. Alkuperäinen tallenne
  on tutkimus-Macilla.
- [Asetuslohkon ID 16 otos](ouman_eh201v_device_backup.json),
  [CLI-diagnostiikka](ouman_eh201v_diagnostics.json) ja
  [Service Pron terveysraportti](service-pro-physical-report.json)
  ovat fyysisen laitteen lukutuloksia.


## Kirjoitustutkimus: offline-esikatselu

`feature/ouman-eh201v-write-research` lisää erillisen, sarjaporttia
käyttämättömän vertailutyökalun. ID 16:n 31 tavun lohkon offset 1
(u16 BE / 10) on **ehdokas**, ei varmennettu kirjoituskenttä. Operaatiokoodi
0x82 ja kehysrakenne perustuvat yllä dokumentoituihin vertailulähteisiin;
EH-201/V:n fyysinen kirjoituskuittaus on edelleen tuntematon.

Seuraava koe tehdään vain eristetyllä, luvallisella penkkisäätimellä, jonka
toimilaitteet eivät ohjaa todellista käyttövesiverkostoa. Älä tee koetta
asiakaskohteessa. Tarkista toimivat anturit, normaali käyttötila, laitteen
identiteetti ja näytöltä alkuperäinen asetus. Älä muuta PID:tä, hälytysrajoja,
suojauksia tai käsiajoa. Varmista, että vain yksi prosessi käyttää porttia.

1. Lue alkuperäinen lohko komennolla
   `python ouman201.py --output before.json backup`.
2. Jos paikallisnäyttö vahvistaa alkuperäisen 50 °C:n arvon ja
   eristetyn koejärjestelyn turvallisuuden, muuta vain kyseistä asetusta
   näytöltä 51 °C:een, lue `changed.json` samalla komennolla.
3. Palauta paikallisnäytöltä 50 °C ja lue `restored.json`.
4. Vertaile tiedostoja offline:

       python tools/eh201v_write_preview.py before.json changed.json restored.json --original-tenths 500 --target-tenths 510

Työkalu hyväksyy vain täsmälleen firmware 1.28 / Oct 15 07 -tunnisteen,
virheettömät 31 tavun lohkot, 50/51 °C:n ehdokaskentän muutoksen ja
koko alkuperäisen lohkon palautumisen. Varmista itse, että kaikki kolme
tallennetta ovat samalta fyysiseltä laitteelta; julkinen identiteetti ei
sisällä sarjanumeroa. Testit käyttävät fyysisesti luettua alkuperäislohkoa
ja simuloituja muutoslohkoja. Ne eivät todista kentän merkitystä.

Tulos näyttää alkuperäisen ja ehdotetun lohkon, muuttuneet tavut,
ehdokaskirjoituskehyksen ja palautuskehyksen tarkistussummineen.
`transmit_allowed` ja `hardware_write_verified` ovat aina false.
Työkalu ei lähetä mitään laitteelle. Älä lähetä muodostettuja kehyksiä
käsin. Ennen live-kirjoitusta tarvitaan katselmoitu kenttä- ja
kuittausnäyttö, rajattu penkkitesti, pysyvä muutosloki, tuore
ennakkoluku ja koko lohkon takaisinluku. Epävarmaa kirjoitusta ei
saa yrittää automaattisesti uudelleen. Service Pron ja HA:n
kirjoitusoikeudet pysyvät estettyinä tässä haarassa.
