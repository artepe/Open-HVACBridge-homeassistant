# NIBE EMMY COM · USB-huoltoportin tutkimus v2.0

Tutkimuskohde NIBE F1355-28, firmware 9445. Aiempi passiivinen macOS-tallenne varmisti tunnuksen 03EB:6119, CDC ACM -kuljetuksen ja USB-isäntäpinon diagnostiikkatekstin. Uusi lähde osoittaa samalla USB-tunnisteella toimivan komentokonsolin F1226-6 R -mallissa. Yhteinen tunniste antaa perusteen rajatulle vertailukokeelle. [Open HVAC PR #43](https://github.com/artepe/Open-HVACBridge-homeassistant/pull/43)

## Lähdekoodin tutkimus

| Projekti | Tarkistettu revisio | Tehtävä |
| --- | --- | --- |
| [nibe-service-usb](https://github.com/tumik/nibe-service-usb/tree/a765946e674d2de81912886e28041ab9ef203855) | a765946e674d2de81912886e28041ab9ef203855 | Sarjakuljetus, konsolikomento, dekoodaus, simulaattori ja erillinen TCP-gateway |
| [ha-nibe-service-usb](https://github.com/tumik/ha-nibe-service-usb/tree/718982c1a7eb259a3082356c11d031b01de0c27e) | 718982c1a7eb259a3082356c11d031b01de0c27e | Gatewayn sovellusprotokollan asiakas, autentikointi, anturit ja ohjaustoiminnot |
| [nibe-internal-bus](https://github.com/tumik/nibe-internal-bus/tree/1e431dc4810d6a850100112d075f910f9b0b5f27) | 1e431dc4810d6a850100112d075f910f9b0b5f27 | F1226:n sisäisen RS485-väylän passiivinen tulkinta, eri rajapinta |

Kaikissa kolmessa on MIT-lisenssi ja Mikael Tuomisalon tekijänoikeusmerkintä vuodelta 2026. Julkaisulupa kattaa kopioinnin ja muokkauksen sillä ehdolla, että lisenssi- ja tekijänoikeusilmoitus säilyvät kopioissa tai olennaisissa osissa. Alkuperäistä gatewayta tai sen probetilaa ei käynnistetty. Gatewayn sarjakerros sisältää WI- ja WM-kirjoitukset, ja sovelluskerroksessa on ajastettuja ohjaimia. Uuteen koodiin ei kopioitu näitä toteutuksia tai F1226:n RAM-osoitteita. [MIT-lisenssi](https://github.com/tumik/nibe-service-usb/blob/a765946e674d2de81912886e28041ab9ef203855/LICENSE)

## Dokumentoitu protokolla ja siirrettävyys

F1226-6 R / 7994R7 käyttää CDC ACM:ää. Upstream avaa portin oletuksena 115200 baudilla, asettaa DTR:n ja RTS:n ja odottaa RTS:n nousun jälkeen 0,2 s. 115200 on virtuaalisen portin asetus F1226:lla. Komento päättyy CRLF:ään, vastaus on CRLF-päätteinen ja ilman kaikua. Yksi pyyntö kerrallaan. F1226:ssa 61 merkkiä on mitattu enimmäispituus ja RI-batchin enimmäiskoko on kymmenen tunnusta. Yhdeksän viisinumeroista tunnusta mahtuu 56 merkkiin. Liian pitkä pyyntö voi siirtää edellisen vastauksen seuraavaan kyselyyn. Tässä toteutuksessa virhe lopettaa istunnon, ja vastausmuoto ja kenttien lukumäärä tarkistetaan. [Pump interface](https://github.com/tumik/nibe-service-usb/blob/a765946e674d2de81912886e28041ab9ef203855/docs/pump-interface.md)

| Komento | F1226:lla dokumentoitu | F1355-arvio |
| --- | --- | --- |
| b | Tuote ja firmware merkkijonona | Ensimmäinen identiteettikoe. Odotetaan tuotetta F1355-28 ja versiota 9445, mahdollinen poikkeava kirjoitusasu tarkistetaan käsin. |
| RV | Kolme kokonaislukua, mukana ohjelmistotunnus ja PCA Base -versio | Mahdollinen erillinen jatkokoe. Samannimisten firmwarekenttien vastaavuus pitää tarkistaa. |
| RT 1 | Puolipistein eroteltu 28 lämpötilan lista, 0,1 °C | Kenttien määrä, BT-järjestys ja sentinelit vaativat F1355-varmennuksen. |
| RI | Luetellut rekisterit desimaalilukuina pyydetyssä järjestyksessä | Ensimmäiseksi ehdokkaaksi sopii RS485:llä havaittu 40004. Tuntematon osoite voi vastata nollalla, joten vastausmuoto yksin ei todenna karttaa. |

Upstream dokumentoi F1226:ssa USB-resetin aiheuttavan kuuron konsolin, jos RTS on aiemmin virittänyt sen. Toimiva sulku on RTS alas, tyhjä CRLF, lähetyksen loppuun odottaminen ja sulku. Pelkkä close ei upstreamin kokeessa riittänyt. Virityksen aikana ei pidä irrottaa kaapelia, käyttää USB-resettiä, sammuttaa isäntää tai sallia sen nukahtaa. Laite voi yhä enumeroitua jumitilassa. F1355:lle ei ole näyttöä samasta tilakoneesta tai disarmin onnistumisesta. macOS:n TTY-ajuri voi vaihtaa ohjauslinjoja heti avattaessa. TIOCMGET tarkistaa hostin RTS-tilan, ja tyhjän rivin lähetyksen onnistuminen kertoo hostin havainnon. F1355:n vastaanotto ei kuittaa disarmia. Pumppua ei käynnistetä uudelleen tutkimusta varten. [USB bus reset hang and disarming](https://github.com/tumik/nibe-service-usb/blob/a765946e674d2de81912886e28041ab9ef203855/docs/pump-interface.md#usb-bus-reset-hang-and-disarming)

## Toteutus ja vertailu

Fyysinen macOS-tila sallii suoraan kuljetuksessa ainoastaan yhden identiteettirivin ja dokumentoidun tyhjän sulkurivin. Simulaattorissa testattiin myös RV-, RT- ja RI-formaatit, määrärajat, virheellisen vastauksen jälkeinen pysäytys ja sulkuvirheen raportointi. Simulaattori ei käytä USB:tä. Sen CSV, JSON ja SCADA käyttävät samaa F1355-rekisterikartan skaalausta. R43005 on kartassa R/W ja sitä käsitellään vain lukukenttänä. R44453 jätettiin pois demoarvoista, koska sen aiempaa nollaa ei varmennettu todelliseksi käyttöveden mittaukseksi.

Ensimmäinen mittausvertailu edellyttää erikseen varmennettua USB-lukua. RS485-aineistossa R40004 oli 3,0–3,4 °C, R40071 32,2–40,9 °C ja R40152 26,7–30,3 °C. USB- ja RS485-arvot on mielekästä verrata samalta hetkeltä näytön arvoon, koska lämpötilat ja käyttötila voivat muuttua. Aiemmat vaihteluvälit ovat vertailun konteksti. [Open HVAC PR #42](https://github.com/artepe/Open-HVACBridge-homeassistant/pull/42)

## Raspberry Pi ja Home Assistant

Raspberry Pi OS:n cdc_acm ja pyserial tarjoavat saman TTY-perustan, mutta tämä laitetila rajattiin macOS:ään. Pi-versio tarvitsee USB-tunnistuksen pysyvän /dev/serial/by-id-polun kautta, käyttöoikeudet ja kontrollilinjojen sekä sulun erillisen testauksen. Rinnakkainen sarjaporttiohjelma ja USB:n virranhallinnan resetit on huomioitava. Fyysisen yhteensopivuuden jälkeen Home Assistant voi kuluttaa tunnuksittain nimetyn, mallin ja lähteen sisältävän mittaus-JSON:n sensorikoordinaattorilla tai vain lukevalla MQTT-sillalla. Nykyinen HTTP-palvelu on paikallinen simulaattori. Upstreamin HA-komponentti odottaa omaa autentikoitua TCP-gatewayta ja sisältää ohjausentiteettejä. [HA-integraatio](https://github.com/tumik/ha-nibe-service-usb)

Firmwarepaketin staattisen analyysin ehto on osoitettu USB-protokollan yhteensopimattomuus. Yhteensopivuutta ei tässä vaiheessa ole osoitettu eikä suljettu pois.
