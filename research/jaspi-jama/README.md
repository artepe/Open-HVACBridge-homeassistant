# Jäspi / Jämä heat pump research

Status: research only. No new Home Assistant model is enabled, no device access or hardware testing was performed for this branch. Existing Jäspi Tehowatti Air generic MODBUS 40 setup remains unchanged.

## Evidence

- Jämä Star Inverter 28/43 installer manual 431774, printed p.46 explicitly names F1355-43. The 28 kW correspondence to F1355-28 remains a candidate, not an observed identity. Printed p.12 identifies AA4-XF3 and AA4-XF4 as USB and service connections, both described as having no function. AA101-X10 is a communications/PWM/power terminal; this does not establish a safe pinout or an EMMY protocol.
- The Star Inverter 6/12/16 manual 331373 p.9 instead names AA4-XJ3 and AA4-XJ4, the latter with no function. P.56 describes USB memory logging and settings functions. USB memory export and serial service console are distinct.
- ESPHome NibeGW upstream README reports Jämä Star RST 6 working with the F1245 profile. This is third-party evidence, not OpenHVAC hardware validation. Source blob 8923000f5e70e823d987090b51a45885dbe43db3.
- TW AIR installer guide D104224.14 pp.57,69 documents optional MODBUS 40 RTU and menu 5.3.11. Default address 1; version 10 onward supports addresses 1–247; word swap is configurable. Verify the actual accessory revision and settings.
- MCU 40 installer guide D102989.5 p.55 documents optional MODBUS 40 RTU (067 144); p.6 identifies the display ports including XJ4 as nonfunctional. The Basic Split product page links the MCU 40 guide. Other outdoor units and configurations need their own documentation.

## References

[Star 28/43 installer manual](https://jaspi.fi/wp-content/uploads/2017/02/Jama-Star-28-43-Inverter-Asentajankasikirja-FI-431774-1.pdf) · [Star 6/12/16 installer manual](https://jaspi.fi/wp-content/uploads/2018/03/JAMA_STAR-Inverter_Asentajankasikirja_FI_331373-5.pdf) · [TW AIR installer manual](https://jaspi.fi/wp-content/uploads/2026/01/D104224-JASPI_Tehowatti-AIR-asentajan-kasikirja_v14.pdf) · [MCU 40 installer manual](https://jaspi.fi/wp-content/uploads/2017/01/D102989_5-MCU40_ASENTAJANOHJE.pdf) · [ESPHome NibeGW upstream](https://github.com/elupus/esphome-nibe/blob/master/README.md)

## Implementation direction

Reuse reviewed NIBE transport and register decoding only after identifying each actual controller, firmware, bus and register semantics. Keep brand/model separate from protocol family. Accessory bus NibeGW is not the external MODBUS 40 RTU interface. Never assume a NIBE model match establishes write safety. For the air-to-water systems use controller-specific measurement mapping, including defrost, outdoor unit status and backup heat; do not assume ground-source measurements apply.

See [candidate matrix](models.json) and [field test plan](FIELD_TEST_PLAN.md). No vendor source files or register databases redistributed; upstream projects are references, not bundled code.
