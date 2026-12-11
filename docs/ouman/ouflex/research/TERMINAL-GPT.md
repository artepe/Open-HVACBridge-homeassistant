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


## ONC RPC: manuaalinen yhteystesti ilman Modbusia

Laiteajossa 11.12.2026 portmapper (111/TCP) ilmoitti ohjelmat
0x20000004 (versio 1, TCP 783) ja 0x2000000B (versio 1, TCP 855).
Molemmat vastasivat standardiin procedure 0 -nollakutsuun.
Nollakutsu ei ole Toolin varsinainen yhteystarkistus, parametriluku,
kirjoitus eikä sovelluksen siirto.

Tarkista ensin `ifconfig en6` ja `route -n get 192.168.77.10`.
MacBookin IPv4-osoite voi vaihtua automaattisesti. Tarvittaessa palauta
erillisen testiverkon väliaikainen osoite komennolla
`sudo ifconfig en6 inet 192.168.77.20 netmask 255.255.255.0 up`.
Älä muuta käytössä olevan kiinteistön asetuksia.

Seuraava Python 3 -esimerkki käyttää vain vakiokirjastoa. Se tekee yhden
standardin nollakutsun kumpaankin aiemmin havaittuun RPC-palveluun.
Uusi esimerkkikoodi ei ole vielä tämän laiteajon aikana testattu.

```sh
python3 - <<'PY'
import socket
import struct

HOST = "192.168.77.10"

def exact(sock, n):
    data = bytearray()
    while len(data) < n:
        chunk = sock.recv(n - len(data))
        if not chunk:
            raise EOFError("RPC connection closed")
        data.extend(chunk)
    return bytes(data)

for port, program in [(783, 0x20000004), (855, 0x2000000B)]:
    xid = port
    # XID, CALL, RPC v2, program, version, procedure 0,
    # AUTH_NULL credential and verifier.
    call = struct.pack("!10I", xid, 0, 2, program, 1, 0, 0, 0, 0, 0)
    try:
        with socket.create_connection((HOST, port), timeout=3) as sock:
            sock.sendall(struct.pack("!I", 0x80000000 | len(call)) + call)
            reply = bytearray()
            for _ in range(16):
                marker, = struct.unpack("!I", exact(sock, 4))
                size = marker & 0x7fffffff
                if size > 65536 - len(reply):
                    raise ValueError("RPC reply too large")
                reply.extend(exact(sock, size))
                if marker & 0x80000000:
                    break
            else:
                raise ValueError("Too many RPC fragments")
        rxid, kind, status = struct.unpack_from("!3I", reply)
        if (rxid, kind, status) != (xid, 1, 0):
            raise ValueError("Not a matching accepted RPC reply")
        _, length = struct.unpack_from("!2I", reply, 12)
        offset = 20 + ((length + 3) & ~3)
        accept, = struct.unpack_from("!I", reply, offset)
        print(port, hex(program), "NULL OK" if accept == 0 else
              f"accept_stat={accept}", reply.hex())
    except (OSError, EOFError, ValueError, struct.error) as exc:
        print(port, hex(program), "FAILED:", exc)
PY
```

Jatkotutkimuksessa paikanna vanhan Toolin DLL:stä yhteystarkistusten
todelliset procedure-numerot, XDR-parametrit, vastausrakenteet ja
autentikointi. Vertaa niitä luvalliseen Toolin liikennekaappaukseen.
Älä arvaa procedure-numeroita tai lähetä tiedostonsiirto-/kirjoituskutsuja.
Sovelluslogiikan oma kääntäjä tai siirtotyökalu ei ole vielä toteutettu.

