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
