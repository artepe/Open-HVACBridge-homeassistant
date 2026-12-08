# Jäspi Tehowatti Dry Contact

**Open HVAC / OpenLVI Bridge — isolated module download**

Local ESPHome relay example for the traditional Tehowatti electric boiler's NO temperature-setback contact.

**Validation:** manufacturer-documented / hardware-unverified  
**Module:** jaspi-tehowatti-contact  
**Source commit:** 2c72df09bf7c4247a62ad28a4b1b11565da57394

## Install

Download this branch as a ZIP, extract it, and follow the module's
[full installation guide](https://github.com/artepe/Open-HVACBridge-homeassistant/blob/main/docs/JASPI_TEHOWATTI.md).
This is a source snapshot; do not install unrelated files or assume
that simulation testing proves physical device compatibility.

**Destination:** manual (ESPHome firmware on separate ESP32 and isolated NO relay)

## Safety

Only the existing temperature setback input; electrical wiring requires qualified verification. No internal registers or safety bypass.

Contribute in [main](https://github.com/artepe/Open-HVACBridge-homeassistant/tree/main), not in a
download branch. The download branches are regenerated from main.

Independent MIT-licensed community project, not manufacturer-endorsed.
