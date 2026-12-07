# Thermia Genesis – read-only field diagnostics

Experimental service utility for Mega/Mega Eco, based on the manufacturer's public Genesis 14.00 register documentation. This is a supplementary tool, not an installed integration or validated diagnosis. No customer data is included.

## Sources
- Thermia AB, [Genesis 14.00 Modbus protocol](https://www.thermia.fi/media/mgxiv3f0/modbus_mega_genesis_14_x029058en.pdf), printed pp. 4–6 (connection/encoding), 8–17 (registers), 22–26 (heat pump), 32 (hot water).
- [Thermia document bank](https://www.thermia.fi/ota-yhteytta/dokumenttipankki/)
- [pythermiagenesis](https://github.com/CJNE/pythermiagenesis)
- [Modbus Schema Toolkit](https://modbus.basjes.nl/devices/thermia/)

## Run
Use Python 3, no dependencies. Set HOST to the actual authorized local heat pump address.

    HOST=192.0.2.10
    python3 tools/thermia_readonly.py "$HOST" > snapshot.csv
    python3 tools/thermia_readonly.py "$HOST" --group inverter --interval 5 | tee inverter.csv
    python3 tools/thermia_readonly.py "$HOST" --group hgw

The host above is a documentation-only address. Stop with Ctrl+C. Do not run competing pollers or expose Modbus to the internet. This script sends only FC01/02/03/04 requests, uses a single connection, waits between queries and stops on transport failure. A successful response is not proof of installed sensor, firmware compatibility or physical validity. Exception responses are logged separately rather than converted into zero readings. Verify actual control/display software versions and compare with local display. The tool has not been tested on hardware.

## Diagnostic notes
- FC02/75 is internal inverter communication alarm; FC02/23 is the inverter alarm, FC02/22 phase alarm. Correlate with FC04/319 (inverter temperature, scale 1) and FC04/5 (rpm). FC02/86 oil boost and FC02/246 compressor unable to increase speed help distinguish control behavior from a fault. A BMS Ethernet timeout is not the same as an internal inverter alarm.
- FC04/122–130 cover saturation temperatures, superheat, subcooling, gauge pressures and refrigerant line temperatures, scale 100. FC04/315 is expansion valve position, scale 100. For absolute pressure ratio add local atmospheric pressure to both gauge pressures. Do not diagnose charge from one sample.
- FC04/48–53 are three high-word-first unsigned hour counters. FC04/83–84 electricity counter uses low word first and scale 10, if metering accessory is present. Pump percentages are not measured flow; COP needs heat and electrical energy measurements.
- FC01/14 is hot-gas pump enable; FC02/213 is pump command, FC03/71–73 are temperature limits and FC04/152 describes end tank disconnect state. These cannot establish physical pipe installation. Do not activate an unconnected circuit.
- No documented access to full historical alarm log or arbitrary Danfoss service parameters was established. Record future alarm transitions locally. Do not introduce a second active master on internal RS485.
- For future integration: add per-firmware capability detection, raw and decoded values, quality flags, configurable slow polling, local event snapshots, and compare with independent power/flow measurements. Keep write functionality out of this tool.

No live customer IPs, logs, serial numbers, or credentials should be committed to this public repository.

## Flight Recorder and register inventory

Python 3.9 or later. Run the commands from the repository root. Store output in a private directory outside the clone.

```sh
HOST=192.0.2.10
thermia() { python3 tools/thermia_flight_recorder.py "$@"; }
thermia --help
thermia info "$HOST"
thermia scan "$HOST" --map-version 14 > /tmp/thermia-scan.json
thermia settings "$HOST" > /tmp/thermia-settings.json
thermia record "$HOST" --db /tmp/thermia.sqlite --reports /tmp/thermia-events
thermia export /tmp/thermia.sqlite --event 1 --format csv > /tmp/thermia-event.csv
thermia report /tmp/thermia.sqlite /tmp/thermia-report.html
python3 -m unittest discover -s tests -v
```

The `report` command accepts a PDF destination when the WeasyPrint executable is installed. `dashboard` creates the same offline HTML overview. `refrigerant --atmospheric-bar` accepts site atmospheric pressure for the pressure ratio. Add `--coolprop` with CoolProp installed to estimate cycle state coordinates and refrigerant COP. Check that the samples represent steady operation and that the sensors are present before using the results.

The address inventory in `tools/thermia_register_index.json` uses the address-list tables from Thermia's Genesis 14.00 and [17.1 manuals](https://www.geotherma.be/wp-content/uploads/2026/02/Modbus-protocol-for-Genesis-platform-17.1-MEGA.pdf). The lists contain 455 and 484 addresses respectively. The scan reads each listed address once with at least 200 ms between requests. The output preserves raw words. The separate named service profile decodes selected quantities. Accessory hints in the inventory are partial and must be corroborated against the installation. Keep one poller per device.

The recorder targets five seconds between starts of fast polling cycles under normal response times, reads one additional point per cycle, and backs off on transport failures. SQLite retains all samples. The event window selects available data within 30 minutes before and 15 minutes after the trigger. A report generated early during an incident can contain a partial window. Event charts use scaled axes labeled with the observed value range. Use separate database files for separate pumps.

## Field interpretation

- Compare FC02/75 against local controller and inverter logs, FC02/22, FC02/23, compressor RPM, and the timing of Ethernet failures. Ethernet loss can interrupt observation of controller alarms. The documents reviewed do not establish an Ethernet route to the drive's internal log. [Danfoss documents MCT 10 as Windows software](https://assets.danfoss.com/documents/271085/AQ283728700891en-000601.pdf). Verify the drive model and the approved physical service interface before connecting any service tool.
- For HGW, the enable command, pump control signal and end tank disconnect value describe controller state. Confirm actual hydraulic routing, the installed temperature sensor and assigned outputs with the model's system proposal and cabinet wiring diagram. The [Mega commissioning guide](https://www.thermia.fi/media/70522/thermia-mega-kayttoonotto.pdf) specifies shared I/O assignments for the sensor, pump and other functions. Estimate annual savings with measured recoverable heat, the displaced water heating COP and the added circulation energy. Savings in kWh electricity equal recovered heat in kWh divided by the displaced COP, minus added electricity. This requires representative hot-water consumption and simultaneous heating runtime.
- Meter readings require an installed and configured energy meter. Check meter placement and measure useful heat over the same interval for actual COP. Water heating operating hours indicate duration and do not determine litres delivered.

## Change log

- Added edition-specific raw address scans, paced sampling, a local SQLite event recorder, JSON/CSV export, snapshot comparison, HTML reports and optional PDF output.
- Added service calculations and simulated wire-level tests. Physical firmware compatibility remains unverified.

## Firmware maps and local monitor

The Mega inventory includes [Genesis 10](https://www.tcmadmin.thermia.se/docroot/dokumentbank/Modbus%20protocol%20for%20Genesis%20platform%2010.pdf) and [Genesis 12](https://www.thermia.fi/media/70526/protocol_doc-00079973.pdf) alongside the existing 14.00 and 17.1 maps. The scan defaults to firmware-map detection from FC04/57–58. An unrecognized edition stops automatic selection. The scan preserves register words even when an accessory or signed interpretation is uncertain.

```sh
thermia catalog 12 --search inverter
thermia scan "$HOST"
thermia settings "$HOST" --map-version auto > /tmp/thermia-settings.json
python3 tools/thermia_monitor.py /tmp/thermia.sqlite terminal
python3 tools/thermia_monitor.py /tmp/thermia.sqlite serve
python3 tools/thermia_monitor.py /tmp/thermia.sqlite mqtt --device lab > /tmp/thermia-mqtt.jsonl
```

The monitor reads the existing recorder database and binds the browser and JSON endpoint (`/api/latest`) to loopback. The MQTT command emits Home Assistant discovery and state records for a separate local publisher. Each line contains a topic, payload and retain flag. Configure publisher timeouts and availability for production. The monitor opens no Modbus socket.

Run a loopback-only simulator for development and alarm demonstrations. It uses
synthetic values, accepts read functions and rejects unsupported requests.

```sh
python3 tools/thermia_simulator.py --map-version 12 --inverter-alarm
thermia info 127.0.0.1 --port 15020
thermia alarms 127.0.0.1 --port 15020
```
