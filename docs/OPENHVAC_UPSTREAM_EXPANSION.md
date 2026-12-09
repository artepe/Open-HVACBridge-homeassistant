# OpenHVAC upstream expansion — experimental

Home Assistant-first integration. The OpenLVI domain aggregates measurements from independently installed HA integrations or gateways without connecting to their hardware a second time. This is not a native driver for every brand, automatic installation, or evidence of hardware compatibility. No controller writes are exposed by these new routes.

## Compatibility catalogue

| Manufacturer | Model | Route | Upstream | Root license |
|---|---|---|---|---|
| LG | Therma V | external ha | [lg-heatpump/lg_heatpump](https://github.com/lg-heatpump/lg_heatpump) | Apache-2.0 |
| Samsung | EHS MIM-B19N | external ha | [andyharding1983/ha-samsung-ehs](https://github.com/andyharding1983/ha-samsung-ehs) | MIT |
| Stiebel Eltron | ISG | external ha | [pail23/stiebel_eltron_isg_component](https://github.com/pail23/stiebel_eltron_isg_component) | MIT |
| Tecalor | ISG | external ha | [pail23/stiebel_eltron_isg_component](https://github.com/pail23/stiebel_eltron_isg_component) | MIT |
| IDM | Navigator | external ha | [Xerolux/idm-heatpump-hass](https://github.com/Xerolux/idm-heatpump-hass) | MIT |
| Panasonic | Aquarea | external gateway | [heishamon/HeishaMon](https://github.com/heishamon/HeishaMon) | MPL-2.0 |
| Mitsubishi | Ecodan / Zubadan | external gateway | [gekkekoe/esphome-ecodan-hp](https://github.com/gekkekoe/esphome-ecodan-hp) | GPL-3.0 |
| Daikin | Altherma | external gateway | [Arnold-n/P1P2MQTT](https://github.com/Arnold-n/P1P2MQTT) | CC-BY-NC-ND-4.0 (software; see project terms) |
| Bosch | EMS-compatible equipment | external gateway | [emsesp/EMS-ESP32](https://github.com/emsesp/EMS-ESP32) | GPL-3.0 |
| Buderus | EMS-compatible equipment | external gateway | [emsesp/EMS-ESP32](https://github.com/emsesp/EMS-ESP32) | GPL-3.0 |
| Alpha Innotec | Luxtronik | external ha | [BenPru/luxtronik](https://github.com/BenPru/luxtronik) | MIT |
| Novelan | Luxtronik | external ha | [BenPru/luxtronik](https://github.com/BenPru/luxtronik) | MIT |
| Midea | Compatible Heatman profile | external ha | [NetoSimoes/ha-heatman](https://github.com/NetoSimoes/ha-heatman) | MIT |
| Swegon | CASA | external ha | [majorfrog/swegon_modbus](https://github.com/majorfrog/swegon_modbus) | MIT |
| Vallox | MyVallox | external ha | [home-assistant/core](https://github.com/home-assistant/core) | Apache-2.0 (core; verify dependencies) |
| Systemair | SAVE | external ha | [Howard0000/home-assistant-systemair-modbus](https://github.com/Howard0000/home-assistant-systemair-modbus) | MIT |
| Komfovent | C5 | external ha | [siku2/hass-komfovent-c5](https://github.com/siku2/hass-komfovent-c5) | MIT |
| Komfovent | C6 | external ha | [mostaszewski/hass-pykomfovent](https://github.com/mostaszewski/hass-pykomfovent) | MIT |
| Zehnder | ComfoAir | external ha | [home-assistant/core](https://github.com/home-assistant/core) | Apache-2.0 (core; verify dependencies) |
| Helios | Legacy RS485 | external ha | [Tom-Bom-badil/home-assistant_helios-vallox](https://github.com/Tom-Bom-badil/home-assistant_helios-vallox) | GPL-3.0 |
| Vallox | Legacy SE RS485 | external ha | [Tom-Bom-badil/home-assistant_helios-vallox](https://github.com/Tom-Bom-badil/home-assistant_helios-vallox) | GPL-3.0 |
| Elco | Unspecified | research only | — | — |
| Wolf | Unspecified | research only | — | — |
| Enervent | eAir / eWind | research only | — | — |
| Koja | KojaControl | research only | — | — |
| Regin | Corrigo | existing core | — | — |
| Ouman | EH / Ouflex | existing core | — | — |
| Danfoss | ECL / MCX | existing core | — | — |
| Siemens | Climatix / Desigo | research only | — | — |
| Honeywell | CentraLine | research only | — | — |
| Fidelix | FX | research only | — | — |
| Schneider | SpaceLogic | research only | — | — |
| Grundfos | CIM500 | research only | — | — |
| Wilo | Stratos | research only | — | — |
| Kamstrup | MULTICAL | existing core | — | — |
| NIBE | F1355-28 | existing core | — | — |
| Thermia | Genesis | existing core | — | — |
| Mango | Tuya Local | existing core | — | — |

Vallox and Zehnder native HA documentation: https://www.home-assistant.io/integrations/vallox/ and https://www.home-assistant.io/integrations/comfoconnect/. Root license checks are not a full dependency audit. P1P2MQTT software has NC/ND restrictions: no redistribution or commercial use without appropriate permissions; consult upstream. GPL and MPL gateways remain external; no bundled binaries. For Midea, use only a Heatman profile explicitly matching the exact OEM model. No claims are made for Elco/Wolf until a specific source and model are established.

## Setup for existing integrations

1. Install and commission the upstream integration or gateway following its own instructions. Ensure local telemetry is available in Home Assistant. For restricted software, confirm your intended use is permitted first.
2. Add OpenLVI Bridge, select manufacturer and a model marked "(via HA)". No direct Modbus, MQTT or ESPHome connection is opened by this route.
3. In the mapping field, enter JSON using actual sensor entity IDs. Example only:

```json
{"outdoor":"sensor.example_outdoor","l1_supply":"sensor.example_flow","l1_return":"sensor.example_return","thermal_kw":"sensor.example_heat","electrical_kw":"sensor.example_power","controller_alarm_active":"binary_sensor.example_alarm"}
```

Supported keys and units are defined in custom_components/openlvi/entity_bridge.py. Source units must match (W to kW and Fahrenheit to Celsius are supported conversions). Choose a source freshness limit appropriate to its reporting cadence. Unavailable, unknown, stale and implausible readings are not replaced with zero. Derived pairs require report timestamps within 30 seconds; timestamps are reporting times, not proof of simultaneous physical sampling. Only map independent, measured heat and total electric power with matching system boundaries and operation mode. Do not map OpenLVI outputs or indirectly dependent templates back into OpenLVI. Current entity mapping is manual, not automatic discovery.

## Samsung native RTU alpha

The MIT-licensed upstream Samsung EHS register decoder is copied unchanged with attribution and license. Use model "EHS MIM-B19N (direct RTU alpha)" only with a confirmed MIM-B19N and single indoor unit (index 0), correct isolated RS485 connection, unit ID and baud rate, 8E1. Do not run another master on the same bus. The native adapter reads FC03 blocks 0–2 and 50–79; it never enables extended NASA registers (which would require writes). No model auto-identification is claimed; verify temperatures, raw communication status and errors at the display. This new adapter is not yet hardware accepted or released.

## Diagnostics and roadmap

[Wärmewacht](https://github.com/waermewacht/integration) is an optional independently installed MIT-licensed diagnostics integration. It is not bundled or automatically configured here. For automatic source discovery and additional native drivers, review upstream maps, model/firmware, units, license and failure behavior before each new adapter. Keep physical and HA lifecycle acceptance as release gates. The HACS staging artifact is still experimental.

[Third-party attribution](../modules/development/UPSTREAM_ATTRIBUTION.md).
