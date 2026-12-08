# NIBE EMMY COM USB v2.0

Tutkimuskohde on NIBE F1355-28, firmware 9445. Tämä hakemisto sisältää simuloidun lukupolun ja erillisen macOS-identiteettikokeen. Katso [tutkimus ja koekriteerit](NIBE_USB_V2_REPORT.md).

## Simulaattori

Python 3.9 tai uudempi. Mittausarvot ovat synteettisiä. Aiemman tutkimuksen rekisterikartta antaa niille nimet ja skaalauksen.

```sh
python3 nibe_usb_driver.py
python3 -m unittest -v test_nibe_usb
python3 nibe_usb_live.py --map /path/to/NIBE_REGISTER_MAP.csv --csv simulated.csv
```

Avaa selaimessa `http://127.0.0.1:8765/`. JSON on osoitteessa `/api/v1/snapshot`. `--once` tulostaa yhden JSON-näytteen ja kirjoittaa CSV:n. CSV-polun on oltava uusi. HTTP-palvelu kuuntelee vain loopbackissa. JSON:n `source` on aina `simulator`, ja laskematta jätetyt arvot ovat `null`.

## Rajattu fyysinen koe

macOS-tilassa tarvitaan pyserial 3.5. Vain erikseen hyväksytyllä kytkennällä käytetään `python3 nibe_usb_driver.py --hardware-identity`. Komento löytää portin valmistaja- ja tuotetunnisteen perusteella. Se pyytää tuotteen ja firmwareversion kerran komennolla `b`, minkä jälkeen se päättää istunnon RTS alas + tyhjä CRLF -järjestyksessä. Fyysinen tila ei tarjoa mittauskyselyitä, yleistä komentoliitäntää tai palvelinta.

## Lähdekoodi ja lisenssi

Protokollakuvaus ja sulkemisjärjestys perustuvat Mikael Tuomisalon nibe-service-usb-tutkimukseen. Tätä ajuria ja sen synteettistä konsolia varten tehtiin erillinen toteutus. Lähderepositoriot ovat MIT-lisensoituja. Säilytä lähderepositorioiden tekijänoikeus- ja lisenssitekstit, jos niiden koodia jaetaan. [Pump interface](https://github.com/tumik/nibe-service-usb/blob/a765946e674d2de81912886e28041ab9ef203855/docs/pump-interface.md)
