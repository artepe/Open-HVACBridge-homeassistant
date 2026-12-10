# OpenHVAC Service Pro 0.4

The macOS Service Pro app runs a loopback-only service and keeps equipment connections, session history, parameter backups and customer details local. The desktop bundle contains its own Python runtime and uses an Apple Silicon native WebKit shell.

## Parameter engineering

| Profile | Available in Service Pro | Verification and scope |
|---|---|---|
| NIBE F1355 EMMY USB | Known RI and archive definitions, measurement snapshots, curve 47007 preview, verified readback journal and separately approved restoration | Original 47007 operations observed on F1355-28 / 9445R7. The v0.4 engine is software-tested. Read-only snapshots remain the default. Continuous EMMY polling is still Research because reset and disarm handling need further physical validation. |
| NIBE S1155/S1255/S1156/S1256 | Manufacturer-documented FC04 temperatures using the existing TCP reader | Read only. The operator selects the actual model. The exact available addresses depend on the product and accessories, and the controller can export its installed register map. |
| Thermia Genesis | Documented firmware catalogs, per-address raw reads rechecking detected version, existing compressor/water/brine telemetry, heating curve and DHW catalog views | Physical TCP is read only. 12, 14 and 17.1 have per-address reads. 10 is catalog only. 9.01 is a labeled comparison map. Curve changes are simulated. |
| Mango Energy R290 | Existing HA WebSocket, Mirror and direct reads. Local Tuya 3.5 category reads with the upstream driver. 770 parameter routes in 17 groups, including matching HA entity values when the existing Mango integration publishes them | Direct writes and HA control calls remain disabled. The captures and entity write-permission flag establish individual protocol behavior but do not validate device firmware or independently guarantee that the current Service Pro integration is approved for the device. |
| Ouman EH-800/EH-800B | Live USB measurements via the existing `MEASUREMENTS` parser on the documented USB VID:PID. EH-800B L1 setting catalog | No USB setting endpoint is exposed. The existing PROPERTY acknowledgement is not proof of an independent readback. PID and manual valve controls are outside the Service Pro catalog. |
| Ouman EH-201/V | Native RS232 4800 8N1 with FT232R detection, live plots, parameter browser, raw settings backup, serial diagnostics, sensor faults and local health report | Read-only on the physical EH-201/V running 1.28. [Research and tests](../../research/ouman-eh201v/ouman_eh201v_research.md). |

Search, categories, local favorites, numeric proposals, comparison with a named parameter snapshot and the verified-change journal are in **Parameter Engineering**. A proposal alone changes no device state. Numeric Tuya values in this view are raw and the display shows observed field ranges when available. Model selection and catalog definitions do not certify an attached physical device.

The NIBE writer arms only after a read-only identity check, accepts one approved 6 ↔ 7 transition on 47007, and rechecks the exact model, display firmware and original value. The pre-write journal entry is committed before the WI transmission. No automatic replay or restoration occurs. The transaction verifies an independent RI and requires successful transport exit before recording the success. If a transaction is interrupted after the durable claim, the journal blocks further writes across restarts. A restoration is a new transaction against the same device and the verified current value. If USB provides no serial number, restoration is scoped to the same Service Pro session and USB port.

## Measurement and reports

Mango calculations require valid source timestamps no more than 30 seconds apart. Optional Home Assistant sensors may supply measured whole-heat-pump electrical input in W or kW and refrigerant liquid-line temperature after the condenser in °C. These measurements enable COP and a subcooling calculation when their other inputs are valid. The app does not use inverter output for electrical input. Valid alarm and defrost transitions are recorded locally. A defrost duration requires an observed start and end and is withheld across rejected samples. CSV/JSON measurement exports and a PDF option in the native print dialog are available. Service notes associate the customer and equipment with the measured session in local history.

## Commissioning Thermia writes

The isolated [commissioning procedure](catalog/thermia-write.md) describes the source branch's prerequisites, manual authorization, firmware check, adjustment bounds, single-point change, full curve readback and separate restoration. A future release needs positive physical commissioning evidence before enabling a write path. Service Pro 0.4 cannot send Modbus writes from the TCP transport. The simulator needs no equipment connection.

## Source and build

The source inventory includes current main, feature/stable/research branches and open and merged PRs. Key implementation references are [NIBE USB v2](https://github.com/artepe/Open-HVACBridge-homeassistant/tree/feature/nibe-emmy-usb-v2/tools/nibe_usb_v2), [NIBE field evidence](https://github.com/artepe/Open-HVACBridge-homeassistant/tree/research/nibe-f1355-emmy-archive-20261208/research/nibe-f1355-emmy), [Thermia PR 39](https://github.com/artepe/Open-HVACBridge-homeassistant/pull/39), [native heat pumps PR 45](https://github.com/artepe/Open-HVACBridge-homeassistant/pull/45), [Mango profile PR 51](https://github.com/artepe/Open-HVACBridge-homeassistant/pull/51), [Mango Tuya](../../docs/MANGO_TUYA_LOCAL.md) and [EH-800B controls](../../docs/EH800B_CONTROLS.md). The [NIBE S-series technical guide](https://www.nibe.eu/download/18.42a6470a1963dded290bb1/1746538843623/Technical%20information%20Modbus%20S-Series.pdf) supplies the TCP profile addresses.

The Tuya protocol/client and Ouman USB implementation are sourced from this repository's existing integrations. The Tuya client has a Python 3.12 exception-syntax compatibility edit. The NIBE USB v2 read parser is reused, with the established Service Pro macOS serial lifecycle and a separately gated 47007 command. Thermia catalogs pair the PR 39 index and manufacturer-document register labels.

```sh
cd tools/service_pro
python3.12 -m pip install -r requirements-mango.txt
OPENHVAC_DATA="$(mktemp -d)" python3.12 -B -m unittest discover
./build_macos.sh "/path/to/previous Service Pro.app" "/path/to/new Service Pro.app"
```

The build script requires an existing Service Pro bundle as the template for its portable Python 3.12 runtime, icon and bundle metadata. It builds and ad-hoc signs an arm64 executable. Use the app's local connection profiles for installation-specific addresses. Profiles do not retain HA access tokens or Tuya keys.
