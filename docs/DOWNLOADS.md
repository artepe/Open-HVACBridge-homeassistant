# OpenHVAC downloads

The active distribution catalog is deliberately limited to two existing device integrations. The standalone core is planned, not a downloadable release.

| Module | Source branch | ZIP |
|---|---|---|
| Mango Tuya Local | [Branch](https://github.com/artepe/Open-HVACBridge-homeassistant/tree/download/mango-tuya-local) | [ZIP](https://github.com/artepe/Open-HVACBridge-homeassistant/archive/refs/heads/download/mango-tuya-local.zip) |
| Ouman EH-800B legacy | [Branch](https://github.com/artepe/Open-HVACBridge-homeassistant/tree/download/ouman-eh800b-legacy) | [ZIP](https://github.com/artepe/Open-HVACBridge-homeassistant/archive/refs/heads/download/ouman-eh800b-legacy.zip) |

Follow the [Mango installation guide](MANGO_TUYA_LOCAL.md) or [Ouman legacy guide](STABLE_RELEASE_v0.1.2.md). Back up existing configuration, use read-only checks first, and do not configure duplicate serial pollers.

NIBE and Thermia remain [development modules](../modules/development/README.md). No released driver package is implied.

## Historical packages

The former experimental bridge, SCADA card, ESP32 demo, CO2 blueprints, Jäspi contact example, Roth relay monitor and DEVIreg setback blueprint are retired from active distribution. Prior snapshots and source remain for compatibility/reference. They are no longer refreshed by the active catalog. Existing installations are not removed automatically.

## Build and verification

    python3 tools/package_modules.py --out dist
    python3 tools/package_modules.py --out dist --verify
    python3 -m unittest discover -s tests -p 'test_module_distribution.py' -v

[Module CI](https://github.com/artepe/Open-HVACBridge-homeassistant/actions/workflows/module-packages.yml) builds active ZIPs and checksums. Historical releases remain available under [Releases](https://github.com/artepe/Open-HVACBridge-homeassistant/releases).

A download branch is not a separate HACS repository. Do not publish device keys or expose controller ports to the internet.
