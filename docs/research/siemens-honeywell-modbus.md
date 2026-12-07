# Siemens and Honeywell — Modbus and BACnet research

This is a research inventory, not a released Home Assistant integration. It complements the existing OpenLVI driver and source catalog without changing production code. The companion [JSON register catalog](siemens_honeywell_registers.json) contains 61 selected points in four profiles. No hardware verification has been performed. All proposed access is read-only, even for registers marked R/W by the manufacturer.

## Siemens

| Equipment | Interface / scope | Source and implementation status |
|---|---|---|
| Climatix POL638 / POL687 and related AHU controllers | Application-specific Modbus server, RTU or appropriate communication interface | [CB1Y3961en, AHU V3.3x](https://covent.no/wp-content/uploads/2021/05/climatix_ahu_modbus_reference-addresses_y3961en.pdf); selected FC04 points in JSON. Confirm installed AHU application/mapping file; not a universal POL map. |
| Climatix ECO POL224 | OEM application map | [A6V12031524_enUS_b, Lennox application guide, appendix A](https://www.lennox.com/dA/ba47f623b2/508274-01.pdf#page=47); FC03/04/16 documented for this application. Reference only until data formats are verified. |
| Desigo PXC4/PXC5/PXC7 | BACnet/IP or configured BACnet network; Modbus integration of downstream devices | [A6V11623436](https://sid.siemens.com/r/A6V11623436/22030334219__V6.3_en-US_21505520395); use approved BACnet object list, not assumed Modbus server addresses. |
| RDF302, RDF302.B, RDF302/VB | Modbus RTU room controller | [A6V10350339 communication objects](https://sid.siemens.com/r/A6V10350339/83f1ef79adfa53cd8703a4a587eb2d712ed3f74e9acaec874c79234c97413a99-description-of-communication-objects); [RTU configuration](https://sid.siemens.com/r/A6V10350339/83f1ef79adfa53cd8703a4a587eb2d712ed3f74e9acaec874c79234c97413a99-modbus-rtu-mode); source index only, exact map still to be verified. |
| SAS/SAX/SAT/SAY/SAV /MO actuators | Modbus RTU | [A6V101037195](https://sid.siemens.com/r/A6V11165272/16318499339___en-US_16318069771); documented reference/address pairs 3/2 (position feedback, raw /100 percent), 262/261 (runtime seconds), 769/768 (status). Verify read FC and exact suffix. |
| GEB/GIB /MO dampers | Modbus RTU | [A6V11164622](https://sid.siemens.com/r/A6V11164622/26898275467___en-US_26898090507); separate damper map, do not assume interchangeability with valve actuators. |
| GMA161.1E/MO dampers | Modbus RTU | [GMA Modbus register documentation](https://sid.siemens.com/r/22969/b1d424a61f4f295275cd9bf09f01d8901e26bfbc12bcb3cbcdc576d5e91f18af-modbus-registers); reference only. |
| Intelligent Valve EVG/EVF/EXG/EXF supported variants | Modbus, control-mode-specific measurements | [A6V12547886](https://sid.siemens.com/r/A6V12547886/19639831819___en-US_19639967883); selected operation addresses in JSON. Read function is deliberately null pending verification; do not generate polling requests for this profile yet. |

### Climatix AHU mapping notes
CB1Y3961en section 3.1 uses one-based reference addresses. For example, 3x0072 maps to FC04 wire address 71. Temperature is signed and divided by ten. Airflow is L/s, not m³/h; air-quality point is ppm but the actual sensor type must be confirmed. Never query beyond reference 1000 for this application. Configured but absent points may not represent physical measurements. Do not automatically activate overrides or acknowledge alarms.

### Intelligent Valve
The operation table gives flow at zero-based address 6 (raw × 0.01 m³/h), thermal power at 8 (raw × 0.1 kW), and primary temperatures at 11/12 (raw × 0.01 − 10 °C). Check active control mode and sensor validity. These can support a heat-metering/COP feasibility study, but meter accuracy and placement still matter.

## Honeywell

| Equipment | Interface / scope | Source and implementation status |
|---|---|---|
| R7428C6646 | Two Modbus RTU interfaces, general HVAC controller | [Manufacturer product page](https://buildings.honeywell.com/gb/en/products/by-category/control-panels/building-controls/zone-and-unitary-controllers/modbus-communication-general-purpose-digital-controller); no verified full register map yet. |
| TF428WNM/U | Modbus RTU fan-coil thermostat | [Manufacturer-authored installation document, pp. 7–8](https://markus.ro/new/wp-content/uploads/2020/03/Resideo-Honeywell-Home-TF428WNM-Orchid-1-Modbus-fisa-tehnicainstructiuni-en.pdf); reference numbers 04 setpoint, 05 fan selection, 06 mode, 07/08 valves, 09 error, 10 fan feedback. Verify wire address base and read function before profile activation. |
| Optimizer Advanced | Native BACnet controller, RS485 integration including RTU | [Honeywell product page](https://buildings.honeywell.com/us/en/products-backup/by-category/building-management/controllers/plant-and-integration-controllers/honeywell-optimizer-advanced-controller); use exported project point lists and authorized BACnet objects. No universal register map assumed. |
| C7355A1050 | Modbus RTU IAQ monitor | [31-00437-01, pp. 2–5](https://hbtmkto.honeywell.com/rs/127-UCB-316/images/31-00437_A_C7355A%20Quick%20Start%20Guide.pdf); selected FC04 float and integer alternatives included in JSON. |
| E-Mon Class 5000 | RS485 RTU and Ethernet; confirm installed protocol option | [62-0399-03, section 12](https://prod-edam.honeywell.com/content/dam/honeywell-edam/hbt/en-us/documents/manuals-and-guides/installation-guides/hbt-bms-E-Mon-Class-5000-Meter-Installation-Instructions-62-0399.pdf#page=49); meter point map, including reference 41053/55/57 phase currents and 41059/61/63 phase-to-neutral voltage, two words per float. Do not enable until word order, addressing and protocol variant confirmed. |

### IAQ mapping notes
Default serial format 9600 8N1; confirm actual slave ID and settings. The float profile uses two big-endian words; the integer profile uses one word and individual scaling. For example FC04 address 16 or 1004 is a float temperature; 58 or 1152 is signed integer temperature divided by 100. Do not multiply float values by the displayed decimal count. TVOC range/unit notation differs across the manufacturer's tables; float TVOC engineering unit is intentionally unset. The manual calls for more than 48 hours powered operation after initial use or long storage before stable readings.

## Integration backlog and test gate

1. Confirm model, application revision, interface role, installed sensors, address base and exact read functions. Never assume a programmable controller exports a standard map.
2. Adapt only verified points to the existing OpenLVI schema. The research JSON is intentionally standalone and must not be loaded as a production driver without conversion and review.
3. Build fixtures for negative temperatures, unsigned words, float word/byte ordering, malformed replies, unavailable sensors and optional points. Compare with physical HMI readings before promoting a profile.
4. Use one authorized paced collector; never introduce a second active master on an existing RTU bus. Read only on isolated/approved interfaces. Do not expose Modbus to public networks.
5. For Desigo and Optimizer, use approved BACnet object enumeration and exported project maps. Avoid write-property, overrides and controller discovery outside the authorized scope.
6. For Raksense, preserve unit, timestamp, raw value, source document and quality; use measured airflow for ventilation diagnostics and actual heat/electricity metering for COP.

No writes, firmware changes, hardware tests, automatic discovery or production changes were performed for this research update. Manufacturer documents remain linked, not redistributed.
