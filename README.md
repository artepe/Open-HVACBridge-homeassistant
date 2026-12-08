<div align="center">

# Open HVAC

### Local HVAC monitoring and control for Home Assistant (experimental)



[Download modules](#download-modules) · [Development modules](#development-modules) · [Getting started](#getting-started) · [Verified](#verified--physical-equipment) · [Research](#research--hardware-verification-pending) · [Equipment and verification limits](#equipment-and-verification-limits) · [Developer guide](CONTRIBUTING.md)

[![Module packages](https://github.com/artepe/Open-HVACBridge-homeassistant/actions/workflows/module-packages.yml/badge.svg)](https://github.com/artepe/Open-HVACBridge-homeassistant/actions/workflows/module-packages.yml)
[![Core checks](https://github.com/artepe/Open-HVACBridge-homeassistant/actions/workflows/openlvi-core.yml/badge.svg)](https://github.com/artepe/Open-HVACBridge-homeassistant/actions/workflows/openlvi-core.yml)
[![MIT License](https://img.shields.io/badge/license-MIT-2563eb.svg)](LICENSE)
[![Home Assistant](https://img.shields.io/badge/platform-Home%20Assistant-18bcf2.svg)](https://www.home-assistant.io/)

</div>

---

OpenHVAC is a Home Assistant-first open-source project for heat pumps,
heating controllers, ventilation and building automation using **local
interfaces where technically supported**. Home Assistant is the primary
user interface, automation engine and deployment target. The existing
OpenLVI Bridge integration (`openlvi`) is the multi-vendor core; existing
independently installable integrations remain supported.

The goal is to reduce unnecessary vendor-cloud dependencies, preserve
local ownership of equipment, and make device protocols openly testable.

> [!IMPORTANT]
> **Experimental project.** The modules have different verification levels.
> Ouman EH-800B legacy v0.1.2 has been physically tested on one controller,
> while OpenLVI multi-vendor drivers are largely simulator-tested.
> Mango Tuya Local supports a captured device profile, not every Tuya heat
> pump. Never assume a supported brand implies plug-and-play operation.

## Developers and hardware testers needed

OpenHVAC is actively looking for developers, HVAC technicians, building
automation specialists and Home Assistant users to help move experimental
integrations toward reliable, reproducible hardware support.

You do not need to know how to code to contribute. Access to real equipment
and the ability to verify readings against the controller are valuable.

[Join the project or volunteer to test](#contribute) · [Open an issue](https://github.com/artepe/Open-HVACBridge-homeassistant/issues/new)

## Verified — physical equipment

Green labels apply **only to the stated function on the stated equipment**, not to an entire manufacturer, firmware family or integration. The evidence below is reported by project field testers; it is not independent certification.

| Equipment / version | Verified function | Evidence and limitations |
|---|---|---|
| Ouman EH-800B, legacy v0.1.2 | ![Integration](https://img.shields.io/badge/Integration-verified-238636) | [Hardware-tested legacy release](docs/STABLE_RELEASE_v0.1.2.md): USB monitoring and legacy property-write support on one controller. PID writes have known problems; newer OpenLVI core is not covered. |
| Mango Energy R290, captured Tuya 3.5 profile | ![Selected writes](https://img.shields.io/badge/Selected%20writes-verified-238636) | [Device-specific evidence](docs/MANGO_TUYA_LOCAL.md): selected physical write commands only; 770 mapped routes are not 770 verified controls. Beta module. |
| NIBE F1355-28, display firmware 9445R7 | ![Selected reads](https://img.shields.io/badge/Selected%20reads-verified-238636) ![One write](https://img.shields.io/badge/One%20write-verified-238636) | [USB evidence](modules/development/nibe-direct-usb/README.md): selected RI reads and S1 curve register 47007 write, readback and restoration in the supplied trace. Not a released HA driver. |
| Thermia Genesis, reported field inventory on Genesis 12 | ![Field reads](https://img.shields.io/badge/Field%20reads-verified-238636) | [Field evidence](modules/development/thermia-genesis/README.md): reported address reads by a separate collector; not proof of all register meanings, full HA integration or physical writes. |

**Only Ouman legacy v0.1.2 has a documented hardware-tested integration release.** NIBE and Thermia are development modules; their verified observations are not released integrations.

## Research — hardware verification pending

Research includes simulator-tested code, manufacturer documentation, prototypes, unverified register maps and functions outside the verified scope above. None of these alone constitutes physical compatibility. See [the complete equipment and verification limits](#equipment-and-verification-limits).

| Research scope | Outstanding verification |
|---|---|
| OpenLVI Bridge Core | Multi-vendor hardware acceptance; simulated tests do not count as field tests. |
| Mango Energy R290 / other Tuya devices | Remaining parameters, units, firmware variants and untested commands. |
| NIBE Direct USB / RS485 | Other registers, models and commands; full HA module acceptance; RS485 transport. |
| Thermia Genesis | Register semantics, other firmware versions, full HA module acceptance and physical writes. |
| Ouman newer drivers, other models, Swegon, Danfoss, Regin, BACnet/IP and M-Bus | Model- and function-specific physical validation. |
| Jäspi, Roth, DEVIreg, Vallox, Siemens, Honeywell, Uponor, Tosibox and all other candidates | Physical evidence required; documented interfaces and site-specific maps are research until tested. |
| CO₂ Blueprints, SCADA, ESP32 demo | Hardware/end-to-end acceptance of the distributed modules. |

A single HACS-installable core is a goal, not available today. See [verification criteria](CONTRIBUTING.md#device-support-acceptance) and the [development index](modules/development/README.md).

## Development modules

| Module | Interface | Hardware evidence | Development |
|---|---|---|---|
| **NIBE Direct USB** | EMMY COM / USB CDC ACM | F1355-28, 9445R7: selected reads; S1 curve write and readback restoration | [Development hub](modules/development/nibe-direct-usb/README.md) |
| **Thermia Genesis** | Modbus TCP | Selected field reads; complete module acceptance pending | [Development hub](modules/development/thermia-genesis/README.md) |

Planned independent driver alpha releases are not yet published; the primary acceptance target is Home Assistant. Neither module is in the main distribution catalog. [Development index and release gates](modules/development/README.md).

## Download modules

**Choose only what you need.** Each link opens a small, dedicated download
branch. Select **Code → Download ZIP** on that branch. These snapshots are
automatically maintained from main. Back up your HA configuration before installing.

| Module | What you get | Validation | Download |
|---|---|---|---|
| **OpenLVI Bridge Core** | Ouman, Modbus, BACnet/IP, M-Bus, monitoring and selected controls | Research (simulator-tested) | [OpenLVI ZIP branch](https://github.com/artepe/Open-HVACBridge-homeassistant/tree/download/openlvi-bridge) |
| **Mango Tuya Local VILP** | Local Tuya 3.5; captured Mango heat pump profile and control panel | Beta; selected writes verified, remaining routes Research | [Tuya VILP ZIP branch](https://github.com/artepe/Open-HVACBridge-homeassistant/tree/download/mango-tuya-local) |
| **Ouman EH-800B Legacy** | Separate USB integration v0.1.2 | ![Legacy v0.1.2](https://img.shields.io/badge/Legacy%20v0.1.2-verified-238636) (one device) | [Ouman ZIP branch](https://github.com/artepe/Open-HVACBridge-homeassistant/tree/download/ouman-eh800b-legacy) |
| **CO₂ Blueprints** | Shelly 0–10 V auxiliary ventilation and CO₂ alerts | Research | [Blueprint ZIP branch](https://github.com/artepe/Open-HVACBridge-homeassistant/tree/download/co2-blueprints) |
| **OpenLVI SCADA** | Read-only isometric Lovelace visualization | Research | [SCADA ZIP branch](https://github.com/artepe/Open-HVACBridge-homeassistant/tree/download/scada-dashboard) |
| **ESP32-S3 Ouman Demo** | Prototype controller dashboard and examples | Research (prototype) | [ESP32 ZIP branch](https://github.com/artepe/Open-HVACBridge-homeassistant/tree/download/esp32-s3-ouman-demo) |
| **Jäspi Tehowatti dry contact** | ESPHome example: local temperature setback for conventional electric boiler, not Modbus | Research (documented interface) | [Tehowatti ZIP branch](https://github.com/artepe/Open-HVACBridge-homeassistant/tree/download/jaspi-tehowatti-contact) |
| **Roth Touchline PL monitor** | ESPHome sample for passive local heat-source relay status (NO/COM), no per-zone controls | Research (documented contacts) | [Roth PL ZIP branch](https://github.com/artepe/Open-HVACBridge-homeassistant/tree/download/roth-touchline-pl-contact-monitor) |
| **DEVIreg 330 price setback** | Independent circuit price automation via an already commissioned external timer/setback relay | Research (manufacturer-documented) | [DEVIreg ZIP branch](https://github.com/artepe/Open-HVACBridge-homeassistant/tree/download/devireg330-price-setback) |

**Other download options:** [GitHub Actions module ZIPs](https://github.com/artepe/Open-HVACBridge-homeassistant/actions/workflows/module-packages.yml)
(build artifacts), [versioned releases](https://github.com/artepe/Open-HVACBridge-homeassistant/releases) (when published)
and [SHA256 package checksums](docs/DOWNLOADS.md). See the
[complete downloads and installation guide](docs/DOWNLOADS.md).

> [!NOTE]
> Separate download branches are **not separate HACS repositories**.
> Install these modules manually as documented. The Tuya integration also
> has its own [upstream repository](https://github.com/artepe/chinaheatpump-tuya-local-home-assistant).
> The umbrella repository is not advertised as a single-click HACS integration.

## Getting started

1. [Pick a module](#download-modules) based on your actual device and interface.
2. Download its branch ZIP (or the named ZIP package from Actions/releases).
3. For Home Assistant integrations, copy the included
   **custom_components/<domain>** folder to **/config/custom_components/<domain>**.
   The OpenLVI package also includes its required Ouman USB protocol reader.
4. Back up Home Assistant, restart it, then configure the selected integration
   according to its device-specific guide. Start with **read-only checks**.
5. Confirm values on the physical equipment before using any control entity.

**Write permission:** Both OpenLVI and Mango Tuya Local default to read-only for device setpoints. Open **Settings → Devices & services → (integration) → Configure**, explicitly enable **Allow reviewed writes** or **Enable parameter writes**, and save. Only the specific driver's existing bounded write operations become available. No permission toggle creates undocumented Modbus registers, grants MCX coil control, or changes physical safety protections. See [write permission guide](docs/WRITE_PERMISSION.md).

Installation guides: [Danfoss MCX / DEVIreg 330](docs/DANFOSS_MCX_DEVIREG330.md) · [Roth Touchline PL](docs/ROTH_TOUCHLINE_PL.md) · [Jäspi Tehowatti](docs/JASPI_TEHOWATTI.md) · [OpenLVI](docs/OPENLVI_BRIDGE.md) ·
[Mango Tuya](docs/MANGO_TUYA_LOCAL.md) ·
[Ouman EH-800B](docs/STABLE_RELEASE_v0.1.2.md) ·
[SCADA](docs/OPENLVI_EXTENSIONS.md) ·
[ESP32](esp32_s3/README.md).

## Equipment and verification limits

A manufacturer in the setup menu is not evidence of compatibility. The table below describes interface coverage. Anything not explicitly listed in [Verified](#verified--physical-equipment) is **Research** for physical hardware compatibility, including simulator-tested or manufacturer-documented functionality.

| Equipment | Interface / scope | Current validation |
|---|---|---|
| Ouman EH-800B | USB monitoring; legacy and experimental control paths | Legacy tested on one unit |
| Mango Energy R290 heat pump | Captured Tuya 3.5 profile with 770 parameter routes | Partial device evidence; other routes experimental |
| Ouman EH-800, A203, S203, C203, H23 | HTTP / limited model-specific Modbus profiles | Experimental |
| Swegon CASA Genius, Danfoss ECL, Regin Corrigo | Documented Modbus subsets | Automated tests only |
| BACnet/IP and wired M-Bus devices | Selected read-only discovery / telemetry | Experimental |
| Jäspi Tehowatti electric boiler | Isolated NO dry-contact temperature setback (Shelly / ESPHome) | Manufacturer documented, not hardware tested |
| Jäspi Tehowatti AIR with MODBUS 40 | Modbus RTU; requires user-provided verified read-only register list | Vendor model in OpenLVI; no automatic point map |
| Roth Touchline PL, 8-channel 230V | Standalone ESPHome read-only monitoring of unused isolated heat-source relay; **no Modbus** | Manufacturer-documented output; hardware unverified |
| Danfoss MCX programmable controllers | Optional RS485 Modbus RTU with application-exported, operator-supplied read-only point list | Hardware/program unknown; no automatic register map or writes |
| DEVIreg 330 (+5...+45 C) | External 5 C setback, via separate correctly installed relay and per-zone HA price blueprint; **not Modbus** | Manufacturer-documented feature; hardware unverified |
| Vallox, Siemens, Honeywell, Uponor, Tosibox and others | Candidate integrations and/or site-specific maps | Research; not universal plug-and-play |

For the NIBE and Thermia research tracks, see [Development modules](#development-modules). These tracks are not yet released integrations.

For exact point maps, limitations and references, read the
[engineering reference](docs/ENGINEERING_REFERENCE.md),
[manufacturer catalog](docs/FINLAND_BUILDING_AUTOMATION_CATALOG.md) and
[register/source map](docs/REGISTER_AND_CONTROL_SOURCE_MAP.md).

## Architecture

- **main** — reviewed source of truth for all modules and documentation.
- **feature/*** — development and testing branches; open pull requests to main.
- **download/*** — automatically generated, isolated module snapshot branches.
- **modules/catalog.json** — explicit allowlist controlling what each ZIP contains.
- **tools/package_modules.py** — reproducible standalone ZIPs and SHA256 manifest.
- **GitHub Actions** — validates every package, publishes download branches
  from main and attaches standalone ZIPs to version-tagged releases.

[Architecture and contribution rules](docs/ARCHITECTURE.md) ·
[Module catalogue](modules/catalog.json) ·
[Downloads](docs/DOWNLOADS.md)

## Security and project scope

Local-first does not mean every product is automatically offline: some devices
need a provisioned local key or a separately validated physical interface.
Do **not** expose raw controller ports directly to the internet.
Keep manufacturer frost, pressure, fire, pump and overheat protection active;
do not let Home Assistant replace safety-rated control.

The project **does not bundle cloud-dependent EZVIZ camera proxies**.
See [Security](SECURITY.md) for vulnerability reporting and safe deployment.

## Contribute

We need contributors in the following areas:

- **Hardware testing:** verify readings on real heat pumps, ventilation units
  and building automation controllers, especially NIBE, Thermia, Ouman,
  Swegon and other documented research targets.
- **Development:** improve Python and Home Assistant integrations, Modbus,
  BACnet and USB protocol support, automated tests and error handling.
- **Documentation and field feedback:** improve installation instructions,
  document firmware differences and report reproducible compatibility issues.

To volunteer, open an issue titled `Hardware tester: manufacturer and model`
or `Developer: area of interest`. For hardware reports, include the exact
model, firmware version, interface, expected and observed behavior, and
redacted logs where available. Do not share credentials or local keys.

Start with read-only testing. Verify readings against the physical controller
and do not enable unreviewed writes on live equipment. Unsupported functions
should remain read-only. Developers can submit focused pull requests with
tests and documented evidence.

Both small contributions and longer-term collaboration are welcome.

[Report an issue](https://github.com/artepe/Open-HVACBridge-homeassistant/issues) · [Contributing guide](CONTRIBUTING.md) ·
[Changelog](CHANGELOG.md) · [MIT license](LICENSE)

<sub>Independent community project. Not affiliated with or endorsed by device manufacturers.</sub>
