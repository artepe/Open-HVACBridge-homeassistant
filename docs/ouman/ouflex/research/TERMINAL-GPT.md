# Ouflex Terminalista ja ohje GPT:lle

Nämä komennot lukevat Ouflexin pistekuvauksen ja mittaukset.
Aja ne tämän GitHub-haaran repon juuresta Python 3.10:llä tai uudemmalla.
Laitteen sovelluslogiikan muokkaus kuuluu valmistajan Ouflex Tooliin.
Tämän laiteversion sovellusprojektin vientiä tai siirtoa Terminalista
ei ole vahvistettu. [Ethernet-tutkimus](ETHERNET-2026-12-11.md)

## Aja Terminalissa

Tarkista, että reitti säätimelle kulkee `en6`:n kautta ja liitännän
osoite on `192.168.77.20/24`. Jos reitti puuttuu, korjaa ensin
MacBookin yhteys ennen laitekomentoja.

```sh
ifconfig en6
route -n get 192.168.77.10
```

Hae sovelluskohtainen pistekartta anonyymilla FTP:llä. Komento
käyttää OpenHVACin olemassa olevaa Ounet-tuojaa.

```sh
umask 077
mkdir -p ouflex-results
python3 -m tools.ouflex_tool --host 192.168.77.10 fetch-map \
  --out ouflex-results/map.json
python3 -m tools.ouflex_tool --map ouflex-results/map.json list
```

Lue ulkolämpötilapiste TCP-portista 502, Unit ID 1. Avain kuuluu
tutkitun EK1-sovellusversion 1.1.2 karttaan. Tarkista avain
`list`-tulosteesta, jos laitteessa on eri kartta. Jos FC03 aikakatkaisee,
taltioi virhe ja tarkista suora reitti sekä laitteen Modbus-asetukset
näytöltä. Tee yksi rajattu uusinta.

```sh
python3 -m tools.ouflex_tool --host 192.168.77.10 --port 502 --unit 1 \
  --map ouflex-results/map.json --audit ouflex-results/read.jsonl \
  read p_6aeba48232bca0dc97b4
```

## Kopioi GPT:lle

> Kehitä Ouflexille Python-pohjainen OpenHVAC-lukija Terminalissa.
> Käytä tämän haaran `custom_components/ouman_ouflex/`-integraatiota
> sekä `tools/ouflex_tool`-komentoja `fetch-map`, `list` ja `read`.
> Käytä ohjelmassa olemassa olevaa Modbus-asiakasta ja Ounet-tuojaa.
> Hae pisteet XML-kartasta. Tutkitun Ouflexin laiteversio on 2.3.3
> ja EK1-sovelluksen versio 1.1.2. FTP-polun kirjainkoko on
> `/files/ounetDescrFile_fi-FI.xml`. Modbus TCP käyttää porttia 502.
> Aiempi toimiva laiteajo käytti Unit ID:tä 1 ja FC03:a.
> XML:n osoite on yksipohjainen. Vähennä siitä yksi PDU-osoitteeksi.
> Ulkolämpötila on XML-osoite 201, PDU 200, kaksi sanaa, S32,
> eniten merkitsevä sana ensin ja skaala 0,1 °C. Testaa dekoodaus ja
> aikakatkaisu simulaattorilla ennen fyysistä yhteyttä. Käytä laitteella
> vain rajattuja lukupyyntöjä. Säilytä kartta ja audit-loki paikallisesti.
> Pidä sovelluslogiikan ohjelmointi valmistajan työkalun työnkulkuna.

Paikalliset testit voi ajaa ilman yhteyttä säätimeen.

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -p 'test_ouflex_tool.py' -v
```
