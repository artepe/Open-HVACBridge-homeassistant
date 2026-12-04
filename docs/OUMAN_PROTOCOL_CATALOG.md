# Ouman public interface catalog (2026-12-04)

Research snapshot, not a claim of hardware validation or complete firmware access. All new examples are read-only and use vendor-documented addresses. Existing production drivers are unchanged.

## Primary sources
- [Product downloads](https://ouman.fi/downloads/) and [manuals](https://ouman.fi/dokumentit/)
- [Public BA Tool template index](https://ouflextool.ouman.net/downloads/DeviceTemplates/Ouman/) — A203, C203, EC-104, EH-Controllers, H23, HYCO, Other, RU23 touch screen, S105, S203. Select the exact installed version; no latest-version assumptions.
- [Modbus guide YM0105](https://ouman.fi/wp-content/uploads/2025/09/YM0105_Modbus-guide_FIN.pdf) — pp. 4–10 wiring/network, 11–12 point descriptions, 13–14 schedules, 15 alarms, 19–21 examples, 22–27 I/O registers.
- [Legacy Ouflex manual](https://ouman.fi/documentbank/Ouflex__manual__fi.pdf) — pp. 5–9 networking, type information and local backup.
- [M-LINK product and gateway family](https://ouman.fi/tuotteet/internet-ja-verkkotuotteet/)
- [Ouflex AX](https://ouman.fi/tuote/ouflex-ax/), [M BA](https://ouman.fi/tuote/ouflex-m-ba/), [A203](https://ouman.fi/tuote/a203/)
- [MODBUS-100](https://ouman.fi/documentbank/MODBUS-100__manual__en.pdf), [MODBUS-200](https://ouman.fi/documentbank/MODBUS-200__manual__en.pdf), [MODBUS-600](https://ouman.fi/documentbank/MODBUS-600__manual__fi.pdf)
- [WL-Base product](https://kauppa.ouman.fi/tuote/wl-base-2-1-fin/), [WL-Base configuration guide](https://ouman.fi/wp-content/uploads/2018/08/YM0023C_WL-BASE_configuration_Wireless_2.4.7_ENG-2.pdf)
- [Ounet](https://www.oumangroup.com/en/products/software/ounet), [API service conditions](https://ouman.fi/wp-content/uploads/2024/02/Terms-and-conditions-for-Ounet-service-use-2024-02-23.pdf)
- [Official HA EH-800 integration](https://www.home-assistant.io/integrations/ouman_eh_800/)

## Device / access inventory

| Family | Documented or observed access | Integration action |
|---|---|---|
| A203/A203XL | Local web UI, Modbus TCP/RTU depending on version | Existing version-specific subset; acquire exact full map |
| C203, S203, H23 | RTU or M-LINK TCP gateway, SMS with supported modem | Existing version-specific subset; do not reuse across firmware |
| S105 | RTU / gateway | Obtain version-specific BA Tool map |
| EC-104, RU23, H21 | Device-specific docs / bus configuration | Match exact model and interface before importing |
| EH-800 | Local HTTP | Prefer official HA integration |
| EH-800B | USB serial (community implementation in repo) | Retain existing driver, no assumption of HTTP |
| EH-203 / EH-201 family | MODBUS-200 adapter | Use adapter manual and controller firmware-specific tables |
| EH-105 | MODBUS-100 adapter | Use its own map, not MODBUS-200 |
| EH-686 / EH-60 | MODBUS-600 adapter | Use its own map; verify supported controller/version |
| Ouflex legacy, A, A XL, AX, M, M BA, C | Application-dependent Modbus; physical transports differ | Export actual application point list |
| FLEX UI8, AO8, DO4-R, DO4-TRS | Modbus RTU | New read-only JSON examples, check type register 2206 |
| FLEX Combi 21/32, UI18 | Modbus RTU | Separate register maps required |
| WL-Base | Modbus RTU/TCP, device-generated CSV | Export the actual configured wireless points |
| M-LINK | Modbus RTU/TCP bridge, local web UI | Use actual gateway routing and slave address |
| MBUS-MODBUS, AX M-Bus master | Meter bus or Modbus gateway | Manufacturer/meter-specific mapping; do not assume energy-meter word order |
| Ounet | Licensed REST/JSON API | Obtain official API contract and authorized credentials; endpoints not inferred |
| Ouman Access | Vendor VPN service | Not an application protocol; use approved connectivity |
| HYCO, Other templates | Public directory exists | Inspect exact version before implementing; not yet supported |

## Legacy Ouflex networking
The manual p. 8 shows internal registers on TCP 502 and example gateway ports 503/504/505 for the I/O bus and two RTU buses. These are configurable, not universal constants. SNMP sends alarm activation, clearing and acknowledgement notifications to a configured receiver. FTP is explicitly read-only and intended for retrieving Modbus description files; neither complete filesystem access nor firmware export is established. Use authorized credentials, a dedicated local test network and ordinary file listing/download only. Local backup is available in System settings with the authorized service code (p. 9); a backup is not necessarily a portable project or flash image.

RPC is a candidate for later investigation using an authorized OuflexTool session; no wire format or command implementation is included. The proprietary display serial link likewise has no verified public pinout/protocol. Do not mix Ethernet and display RJ45 connectors. AX program transfer over Ethernet/USB-C is documented on the product page, not proof of arbitrary file access.

## Modbus conventions and operational constraints
Vendor point addresses are one-based; subtract one exactly once for zero-based PDU/library addressing. S16/U16 occupy one word; S32/U32 two, high word and high byte first on Ouman controllers. Scale by documented decimals. Use FC03 for holding and FC04 for input registers when the map specifies them. Manual override, acknowledgement, reset and fallback configuration registers are not general-purpose writable points. RTU has one master; do not attach a second master on a live segment. Typical default 9600 baud; exact settings and termination depend on device. Legacy adapter maps require independent address verification. Polling output modules may affect communication watchdog behavior; use isolated bench hardware before adding polls to a live installation.

## Schedule and alarm metadata
Guide pp. 13–14: one configured schedule has 362 holding words; first documented base 10000 (current state), 10001 (mode), 10002–10121 (30 weekly entries of four words: day mask, hour, minute, value). Day mask bits 0–6 correspond to Monday–Sunday. The exception block starts 10122; each entry packs year offset/month, day/hour, minute/type and state. The published special-day start/end in p. 14 is inconsistent with the stated 120-word block; do not generate special-day addresses until checked against an actual export. State values are application-specific, and schedules may reorder after edits. No write code included.

Guide p. 15: alarm U16 bit 0 active, bit 1 unacknowledged, bits 2–4 priority, bits 5–7 group field as printed. The stated group range extends beyond the three-bit field, so retain raw word and do not infer higher groups. Example raw 39 = active/unacknowledged/priority 1/group bits 1. Each alarm has a site-specific register; acknowledgement and SNMP transfer are separate operations requiring the actual map. No acknowledgements implemented.

## New examples
`examples/ouman_profiles/` contains four JSON files compatible with existing OpenLVI custom profile parser. Choose the exact module, transport and slave ID, paste the file into custom profile setup, confirm device type independently, and inspect live values on a bench. No writes enabled even for vendor R/W fields. Input units depend on configuration. Hardware and software version encoding should be verified before interpretation; raw type/versions retained. Reset and command registers intentionally excluded. The docs do not license copying vendor PDFs, template binaries or firmware into this repository; link to originals instead.

## Next implementation milestones
1. Obtain actual legacy Ouflex exported description via FTP or BA Tool; retain technical name, area, address, type, scale, unit and limits.
2. Build import adapters against real anonymized CSV/XML samples (do not assume schemas).
3. Expand exact firmware profiles using public PDFs/exports and bench fixtures; add alarm entities after site-specific map.
4. Implement an authorized SNMP receiver only after capturing real notification OIDs and semantics, then test deduplication.
5. Ounet API client only with vendor API contract and licensed access; never guess endpoints or bypass login.
6. Read-only data first, explicit verified per-point write allowlist and local safeguards later.
