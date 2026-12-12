# Ouman EH-203 Manager — käyttöohje

[English](USER_GUIDE.md) · [Projektin README](../README.md) · [Alpha-testaus](ALPHA_TESTING.md)

Tämä ohje kuvaa beta 1 -versiota (0.1.0b1). Aiemmissa alfaversioissa on aiemmat rajoitukset. Julkaistut paketit löytyvät Releases-sivulta. Ouman EH-203 Manager on riippumaton lämmönsäätimen hallintasovellus. Se ei korvaa säädintä, sen hälytyksiä eikä asennuksen turvajärjestelmiä. Kirjoitusmenetelmien testattu lähtökohta on firmware 2.15 eristetyllä säätimellä. Kuormitetun järjestelmän toiminnallista hyväksyntätestausta tai muiden firmwareversioiden kirjoituskäyttäytymistä ei ole varmennettu.

## 1. Asennus ja liittäminen

Julkaistut paketit löytyvät [Releases-sivulta](https://github.com/ollavarma-create/ouman-eh203/releases), kun ne ovat saatavilla. Työnkulun testiartefakti ei vielä ole hyväksytty julkaisu.

- **Linux x86-64:** tallenna AppImage paikalliselle levylle, anna suoritusoikeus (`chmod +x <tiedosto>.AppImage`) ja käynnistä. Jos FUSE puuttuu, kokeile tarvittaessa `./<tiedosto>.AppImage --appimage-extract-and-run`, mikäli paketti tukee sitä. Sarjaportin käyttö vaatii oikeudet laitetiedostoon. Tarkista esimerkiksi `ls -l /dev/ttyUSB0` ja ryhmäjäsenyytesi; käytä jakelun mukaista sarjaporttiryhmää ja kirjaudu uudelleen sisään ryhmämuutoksen jälkeen. Älä käynnistä sovellusta root-käyttäjänä.
- **Windows x64:** pura koko portable ZIP paikalliseen kirjoituskelpoiseen kansioon ja käynnistä sen EXE. Älä käynnistä suoraan ZIP-tiedostosta. Asenna tarvittaessa sovittimen valmistajan ajuri. Tarkista Laitehallinnasta Portit (COM ja LPT) ja laitteen tila. Sovellus ei asenna ajureita.
- **Lähdekoodista:** katso [README](../README.md).

Käytä oikeita RS-232-jännitetasoja tukevaa USB–RS232-sovitinta ja säätimen dokumentoitua natiivia RS-232-liitäntää. Asetukset ovat 4800 baud, 8N1, ei vuonohjausta. Kyseessä ei ole Modbus RTU. Älä liitä TTL-sovitinta tai GPIO:ta suoraan äläkä arvaa liitinnastoja. Älä muuta jännitteisiä kytkentöjä. Noudata valmistajan asennusohjetta ja katso [laitteistomuistiinpanot](HARDWARE.md).

## 2. Ensimmäinen käynnistys ja toimintatilat

Valitse kieleksi fi tai en. Sovellus ei avaa yhteyttä automaattisesti käynnistyessään.

| Toimintatila | Käyttötarkoitus |
| --- | --- |
| Sarjaportti – Tuotantolaite | Oletus; tuettu firmware ja tunnistetut kirjoitustoiminnot |
| Sarjaportti – Testilaite | Eristetty säädin, kuormat irrotettu; kokeelliset kirjoitukset |
| Oletussimulaattori | Esittely ja käytönvalvonta ilman laitetta; ei kirjoituskohde |
| Simulaattori varmuuskopiosta | Tuetun modernin lohkorakenteen varmuuskopion tai simulaation paikallinen muokkaaminen |

Ensimmäiseksi voit valita Oletussimulaattorin, painaa Käynnistä valvonta ja tarkastella Käytönvalvonta- ja Lämmityskäyrät-välilehtiä. Pysäytä lopuksi valvonta. Asetusten ja käyrien kirjoituspainikkeet ovat tässä tilassa tarkoituksellisesti poissa käytöstä.

Fyysistä laitetta käytettäessä valitse todellinen sarjaportti, esimerkiksi /dev/ttyUSB0 tai COM3 (vain esimerkkejä). Päivitä porttilista tarvittaessa ja paina Testaa yhteys. Sulje muut porttia käyttävät ohjelmat. Onnistunut yhteystesti ei vielä osoita täyttä firmwareyhteensopivuutta.

## 3. Käytönvalvonta

Käynnistä valvonta näyttää saatavilla olevia lämpötiloja, laskennallisia tavoitearvoja, tilatietoja ja säätökäyriä. L1 ja L2 ovat lämmityspiirejä, LV käyttövesi. Kaikki asennukset eivät käytä molempia lämmityspiirejä. Puuttuva, vanhentunut tai virheellinen mittaus ei ole todellinen lämpötila. Sovellus ei korvaa säätimen hälytyksiä.

Lämmityskäyrät-välilehti näyttää valvonnan aikana käyrät ja saatavilla olevat mitatun menoveden ja tavoitteen merkinnät. Pysäytä valvonta ennen asetusten muokkaamista. Asetustoiminnot avaavat sarjaportin itse.

## 4. Varmuuskopiointi ja vertailu

Avaa Asetusten hallinta → Ota varmuuskopio ja valitse uusi JSON-tiedosto. Täysi kaappaus lukee 256 ID:tä (0–255). Tunnetussa 2.15/2.16-rakenteessa 72 hyväksytään ja 184 hylätään; käyttämättömien ID:iden hylkäys on normaalia. Kehykset ja tiedoston eheys tarkistetaan. Keskeneräinen tai virheellinen kaappaus ei ole varmennettu varmuuskopio.

Avaa varmuuskopio näyttää nimetyt asetukset ja raakadatan. Vertaa varmuuskopioon vertailee varmennettuja kaappauksia myös eri firmwareversioiden ja sarjanumeroiden välillä; tuntemattomat rakenteet vain raakadatasisältönä. Asetuserot näyttää tunnettujen parametrien muutokset. Raakadataeroissa voi olla mittauksia, kellotietoja, laiteidentiteettiä ja tuntemattomia tietoja. Nolla tunnettua asetuseroa ei takaa koko konfiguraation yhtäläisyyttä. Tulosta / Vie asetukset -toiminnolla voi säilyttää ihmisen luettavan asetustiedon.

Säilytä alkuperäinen JSON erikseen ja dokumentoi asennuskohtaiset kytkennät, toimintatilat, aikaohjelmat sekä GSM/SMS-asetukset myös käsin. Älä palauta käytössä olevaa säädintä tehdasasetuksiin vain testataksesi varmuuskopion palautusta.

## 5. Laitteen asetusten muokkaaminen

Pysäytä valvonta ja valitse sopiva sarjaportin käyttötila → Asetusten hallinta → Laitteen asetukset → Lue laitteen asetukset. Ensimmäinen luku kartoittaa kaikki 256 ID:tä; seuraavat lukukerrat käyttävät havaittuja ID:itä (2.15:llä 72). Täysi kartoitus voidaan uusia. Tuetussa modernissa rakenteessa on 69 muokattavaa muuta kuin käyräparametria; käyräarvot muokataan omassa editorissa. Muissa rakenteissa vastaavat kentät ovat kokeellisia testilaitetilassa.

Hae parametria ja muokkaa paikallista luonnosta kynäpainikkeella. Tarkista nykyinen ja ehdotettu arvo, LCD-ohje ja validointitulos. Tuotantotila tarkistaa tunnetut ohjekirjan rajat ja tunnistetut riippuvuudet; testitila varoittaa niistä ja tarkistaa esitysmuodon sekä rakenteelliset ehdot. Muokkausmahdollisuus ei todista fyysistä toimivuutta.

Valitse Esikatsele ja kirjoita. Tavallisen vahvistusdialogin oletus on Peruuta. Sovellus ottaa turvakaappauksen, tarkistaa laiteidentiteetin ja lähtötilan, kirjoittaa muuttuvat lohkot ja varmentaa takaisinluvun. Journalointi tallennetaan paikallisesti. Älä irrota kaapelia tai katkaise virtaa toiminnon aikana.

## 6. Lämmityskäyrien muokkaaminen

Pysäytä valvonta, valitse Sarjaportti tai ladattu varmuuskopiosimulaattori ja avaa Lämmityskäyrät → Lue ja muokkaa lämmityskäyriä → Lue lämmityskäyrät.

Valitse L1:n tai L2:n alta Muokkaa käyrää. Siirrä pisteitä hiirellä tai syötä kokonaisasteet numeerisesti. Vihreä on alkuperäinen käyrä, oranssi luonnos. Hyväksy luonnos ei vielä kirjoita mitään. Esikatsele ja kirjoita vahvistaa muutoksen; Hylkää luonnos peruuttaa paikalliset muutokset.

Käyrätyyppi tunnistetaan automaattisesti. Firmware 2.15:n modernia kolmi- ja viisipistekäyrää voi muokata yksi piiri kerrallaan. Kolmipistekäyrän X-koordinaatit ovat −20/0/+20 °C, viisipistekäyrän kolme välipistettä ovat siirrettävissä. Tuotantotilassa käyrä on laskeva tai vaakasuora ja menoveden pisteet 15–70 °C; testitilassa 5–120 °C ja nousevasta osuudesta varoitetaan. Nämä eivät ole asennuksen turvallisuusrajoja. Vaihda käyrätyyppi LCD-valikosta. Kolmipistekäyrän automaattinen muototarkistus voi pyytää korjausta onnistuneen sarjaportin takaisinluvun jälkeenkin. Tarkista LCD ja käyrän peiliarvot.

## Kirjoittaminen ja turvallisuus

| Toimenpide | Esijulkaisun menettely |
| --- | --- |
| Tuotantolaite 2.15, tunnistetut asetukset ja modernit käyrät | APPLY; tarkista asennusrajat ja toiminta |
| Testilaite, vastaavat asetuslohkojen kentät | Eristetty säädin, kuormat irrotettu; BENCH EXPERIMENTAL |
| Testilaite, käyrät | BENCH testatulla firmwarella, BENCH EXPERIMENTAL varmentamattomalla firmwarella/rakenteella |
| Tuotantopalautus 2.15:een modernista 2.15/2.16-varmuuskopiosta | APPLY; eristä kohdelaite ja irrota kuormat |
| Testilaitteen palautus, vastaava moderni rakenne | BENCH; tarvittaessa erillinen firmware- ja laitehyväksyntä |

Tavallinen vahvistus on rajattu esijulkaisun käyttöpolitiikka, joka perustuu eristetyllä laitteella tehtyihin kirjoituskokeisiin. Se **ei ole hyväksyntä kuormitetun järjestelmän turvallisuudelle**. Huomioi asennuksen ja valmistajan rajat, esimerkiksi lattialämmityksen lämpötilarajat ja käyttöveden palovammariski. Tee kirjoituskokeet eristetyllä varalaitteella, älä ohita turvatoimintoja. Epävarmassa tilanteessa käytä vain lukutoimintoja ja säätimen omaa käyttöliittymää.

Firmwaretunniste, lohkorakenteen tunnistus ja kirjoituspolitiikka ovat eri asioita. Testaamattomasta versiosta varoitetaan. Vastaavan yksittäisen lohkon kentät voivat olla muokattavissa kokeellisesti testilaitetilassa, vaikka muita lohkoja puuttuu. Vanhan rakenteen käyrät ovat alustavia. Tuotantokirjoitus on rajattu tuettuun firmwareen ja rakenteeseen. Katso [firmwareyhteensopivuus](COMPATIBILITY.md).

## 7. Asetusten palauttaminen

Käytä eristettyä varalaitetta, jonka kuormat on irrotettu. Valmistele anturi- ja asennuskohtainen konfiguraatio säätimen omista valikoista valmistajan ohjeiden mukaisesti. Avaa Asetusten hallinta → Palautussuunnitelma. Valitse lähde-JSON, lue kohdelaitteen nykyiset asetukset ja tarkista suunnitelma. Erillinen turvavarmuuskopio tallennetaan. Vahvista laite- ja firmware-erot vain, jos kohde on varmasti oikea.

Lähteen ja kohteen on vastattava modernia lohkorakennetta; täysi tai dynaamisen lukuprofiilin varmuuskopio kelpaa. Tehdasasetuksia suositellaan korvaavalle säätimelle, mutta ne eivät ole edellytys. Kohteen todellinen tila luetaan aina. Tuotantotilassa 2.15/2.16-varmuuskopion voi palauttaa 2.15-kohteeseen; muut modernit kohteet vaativat testilaitetilan ja kokeellisen hyväksynnän. Palautetaan riippumattomat tuetut lohkot ja raportoidaan jäljelle jäävät erot. Osittain onnistunut voi tarkoittaa 87/87 tunnistetun asetuksen vastaavuutta, kun mittausreititys jää käsin tarkistettavaksi. Tarkista LCD, anturit, kytkennät, piirien toimintatilat, aikaohjelmat ja GSM/SMS ennen käyttöönottoa. Tuntemattomia tavuja tai identiteettiä ei kopioida sokkona.

Takaisinluku kertoo havaitun tilan, ei muutoksen pysyvyyttä eikä fyysisen järjestelmän toimivuutta. Tarkista pysyvyys eristetyllä laitteella hallitun uudelleenkäynnistyksen jälkeen ottamalla uusi varmuuskopio ja vertaamalla sitä lähteeseen. Älä keskeytä kirjoitusta.

## 8. Ongelmatilanteet ja käsikirja

- Porttia ei löydy: tarkista sovitin, ajuri, käyttöoikeudet ja porttilista.
- Yhteystesti epäonnistuu: tarkista kaapeli ja liitäntä valmistajan ohjeesta sekä ettei toinen ohjelma varaa porttia.
- Kirjoitus keskeytyy tai arvo ei muutu: älä toista kirjoitusta automaattisesti. Lue todellinen tila uudelleen, tarkista LCD ja journalointi sekä käytä tarvittaessa käsin tehtävää palautusta.
- Lämmitysjärjestelmän toiminta poikkeaa odotetusta: varmista turvallinen toiminta ja tarvittaessa huollon apu. Älä luota PC-sovellukseen turvajärjestelmänä.
- Käsikirja puuttuu: avaa hammasratas eli dokumentaatioasetukset, tuo oma PDF tai lataa määritellystä valmistajan osoitteesta. Sivunumerot voivat vaihdella painoksen mukaan. Valmistajan PDF:iä ei jaella sovelluksen mukana.

Sovellus näyttää turvakaappausten ja journalien paikalliset polut. Säilytä ne yksityisinä, koska niissä voi olla sarjanumeroita, asennustietoja ja mahdollisesti GSM-tietoja. Raportoi myös onnistuneet testit [yhteensopivuusraporttipohjalla](https://github.com/ollavarma-create/ouman-eh203/issues/new?template=firmware-compatibility.md). Katso [alpha-testauksen ohje](ALPHA_TESTING.md).

[README](../README.md) · [Laitteisto](HARDWARE.md) · [Adaptiivinen palautus](ADAPTIVE_RESTORE.md)
