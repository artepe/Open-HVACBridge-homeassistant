# Open HVAC Thermia Genesis Diagnostics

Paikallinen, vain lukeva Thermia Mega S -ajuri. Kohdelaitteen tiedot ovat raportissa. Dokumentoidut signaalit tulevat Mega/Mega Eco v14 -kartasta. Genesis 9.01 käyttää erillistä ehdokasprofiilia, jonka firmware-yhteensopivuus täytyy mitata. Kartan jokaisella rivillä on lähdesivu.

## Terminal

Julkisen version esimerkkiosoite 192.0.2.107 on dokumentointiosoite. Anna pumpun oikea osoite valitsimella `--host`.

Python 3.9 tai uudempi. Diagnostiikka ja paikallinen JSON API käyttävät Pythonin vakiokirjastoa.

```bash
python3 thermia_diagnostics.py discover
python3 thermia_diagnostics.py scan > thermia-scan.json
python3 thermia_diagnostics.py status
python3 thermia_diagnostics.py temperatures
python3 thermia_diagnostics.py compressor
python3 thermia_diagnostics.py alarms
python3 thermia_diagnostics.py registers
python3 thermia_diagnostics.py --log thermia.log monitor --history history.jsonl
python3 thermia_diagnostics.py export-json snapshot.json
python3 thermia_diagnostics.py export-csv snapshot.csv
```

BMS-valikosta tarkistetaan, että käytössä on TCP/IP ja portti 502 tai näytöllä määritetty portti. Valitsimet `--host`, `--port`, `--unit`, `--site`, `--device` ja `--profile` tulevat ennen komentoa. Tailscalessa käytetään pumpun IP-osoitetta hyväksytyn aliverkkoreitin kautta. Discover tutkii vain määritettyä kohdetta, TCP-portit sarjassa, sekä tarkistaa reitin, ARP:n ja paikallisen Tailscale-työkalun tilan. Se etsii ohjausohjelmistoversiota Modbusista. Mallin ja tyyppikoodin tunnistaminen vaatii laitetiedon näytöltä tai tyyppikilvestä.

Monitori aloittaa normaalisti uuden kierroksen 15 sekunnin välein ja lukee valitut dokumentoidut rekisteriryhmät. Hidas kierros voi siirtää seuraavaa. Uusi kierros avaa uuden TCP-yhteyden. Scan kokoaa vain dokumentoidut peräkkäiset osoitteet ja tarkentaa poikkeuksen 02 saaneen ryhmän yksittäisiin osoitteisiin. Modbus-pyyntöjen väli on vähintään 350 ms ja laitekiire keskeyttää kierroksen. Vienti säilyttää poikkeuskoodit. Historia on ajurin keräämää mittaus- ja virhehistoriaa. JSONL-tiedosto kasvaa, kunnes keruu lopetetaan.

## JSON API ja useat laitteet

`python3 thermia_diagnostics.py serve --history history.jsonl` avaa paikalliset GET-reitit `http://127.0.0.1:8766/status` ja `/history`. Ensimmäinen palauttaa kunkin laitteen uusimman otoksen (yli 45 sekuntia vanha otos merkitään vanhentuneeksi eikä sen arvoja näytetä live-arvoina), jälkimmäinen enintään 720 otosta nykyisestä ajosta. JSONL säilyy ajokertojen yli. Useita laitteita varten anna `serve --devices laitteet.json`, jossa on taulukko, esimerkiksi:

```json
[
  {"host":"192.0.2.107","port":502,"unit":1,"site":"kiinteisto-a","device":"mega-s"}
]
```

## OpenLVI ja Home Assistant

Moduuli näkyy Open HVACin moduuliluettelossa. OpenLVI:n natiiviin Modbus TCP -profiiliin voi viedä numeerisen FC03/04-osajoukon komennolla `python3 thermia_diagnostics.py registers --openlvi`. Se muuntaa osoitteet OpenLVI:n odottamaan yksipohjaiseen muotoon ja määrittää pisteet lukutilaan. FC01/02 ja yhteysvalvonta ovat käytettävissä tämän moduulin omassa ajurissa.

```bash
python3 -m pip install -r requirements.txt
python3 thermia_mqtt.py --broker BROKER --site kiinteisto-a --device mega-s
```

MQTT Discovery luo mittaus- ja hälytysanturit. Kelvottomat tai epäilyttävät arvot ovat null, ja sensorien saatavuus sekä expire_after estävät vanhan datan näyttämisen live-arvona. Raakasana ja alkuperäinen tulkinta säilyvät diagnostiikassa. Käyttöveden 200 °C ja käyvän pumpun lämmin menovesi yhdistettynä 0 °C:n paluuseen käsitellään gatewayn laatupoikkeamina, ei valmistajan vahvistamina virhekoodeina. Anna tarvittaessa brokerin käyttäjätunnus ja salasana ympäristömuuttujissa `THERMIA_MQTT_USERNAME` ja `THERMIA_MQTT_PASSWORD`. Valitsin `--tls` käyttää brokerin TLS-yhteyttä. MQTT-näkymä päivittää oletuksena keskeiset signaalit 15 sekunnissa. `--full` lukee koko ehdokaskartan vähintään 30 sekunnin välein. Jokaisella kiinteistön ja laitteen tunnisteella on oma aihepolku. Home Assistantin [MQTT-integraatio](https://www.home-assistant.io/integrations/mqtt/) käsittelee automaattisen käyttöönoton. `homeassistant.yaml` on esimerkki manuaalisesta anturista. Käytä yhdelle pumpulle yhtä jatkuvaa kerääjää.

## Raksense Gateway

`raksense_adapter.py` tuottaa versionoidun Open HVAC -telemetriaobjektin. Paikallisessa projektissa ja julkisessa haussa ei löytynyt Gatewayn API-sopimusta, tietomallia tai autentikointiohjetta. Gateway-liitäntä vaatii nämä tiedot ennen kuin payload, reitit ja valtuutus voidaan toteuttaa tai testata. Nykyinen moduuli sisältää ainoastaan lukuoperaatioita. Mahdollinen tuleva kirjoitusrajapinta edellyttää erikseen toteutettua käyttöoikeusmallia.

## Raspberry Pi / Linux

Use Raspberry Pi OS Lite, Ethernet and a Python virtual environment. Run only one collector for the same heat pump. Replace the documentation IP below with the authorized pump address locally; never commit site-specific IPs or credentials.

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
python3 thermia_diagnostics.py --host 192.0.2.107 scan
python3 thermia_mqtt.py --host 192.0.2.107 --broker BROKER --tls
```

For remote access use an authorized VPN or private MQTT broker with TLS and per-site credentials. Do not expose port 502 publicly. Configure service supervision on the Pi and monitor disk usage for JSONL history. Native HA configuration flow and the production Raksense API are not included in this standalone module.
