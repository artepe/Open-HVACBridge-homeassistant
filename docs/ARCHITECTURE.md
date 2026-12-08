# Open HVAC architecture

## Design goals

1. **Home Assistant-first and local-first:** the integration is the primary product; use native configuration, devices, entities and automation. prefer LAN, USB and openly documented field protocols.
   Clearly distinguish local operation from cloud-based provisioning.
2. **Independent components:** a Tuya change must not modify the Ouman
   controller, ventilation blueprints or SCADA.
3. **Read-only by default:** unknown register maps must never authorize
   control writes, and native equipment safety remains active.
4. **Measured compatibility:** distinguish a simulated test from physical
   acceptance on the exact model and firmware.
5. **Small downloadable modules:** only allowlisted files reach download
   packages and distribution branches.

## Repository layout

    custom_components/
      openlvi/                 Experimental multi-vendor Home Assistant integration
      ouman_eh800/             Separate EH-800B USB reader/legacy integration
      mango_tuya_local/        Independent local Mango heat-pump integration
    blueprints/automation/openlvi/
    www/                       Optional Lovelace visualization
    esp32_s3/                  Microcontroller demo
    modules/catalog.json       Published package allowlist and status metadata
    modules/development/       Development index (not packaged)
      nibe-direct-usb/          NIBE development hub
      thermia-genesis/          Thermia development hub
    tools/package_modules.py   Deterministic ZIPs and SHA256 manifest
    tools/sync_download_branches.py
    docs/                      Device and installation instructions

## Home Assistant-first architecture

OpenHVAC is a Home Assistant integration project, not a replacement for
Home Assistant or a standalone desktop product. Use native config entries,
device/entity registries, coordinators, dashboards, recorder and notifications
where appropriate. Optional standalone diagnostic tools support field testing
and development; Service Studio is a possible companion feature.

### Target structure (planned, not implemented)

    custom_components/openlvi/
      drivers/                  Vendor-specific adapters and transports
        nibe/
        thermia/
        ouman/
        mango/
      register_maps/            Model- and firmware-specific definitions
      diagnostics/              Data quality and alarm interpretation
      config_flow.py            Manufacturer / model / connection selection
      coordinator.py            Shared polling and availability
      sensor.py                 Verified telemetry
      binary_sensor.py          Verified status and alarm entities
      number.py                 Explicitly reviewed bounded settings
      translations/             Home Assistant UI translations

The existing integration domain `openlvi`, legacy integrations and existing
entity identifiers must be preserved. Paths above describe the target,
not current files. Existing compatible drivers should be reused instead of
duplicated; any migration must be explicit, tested and reversible.

### Integration contract and acceptance

- One config entry per physical connection; enforce exclusive serial ownership.
- Identify the model and firmware before selecting a register profile.
- Use nonblocking HA I/O (async or bounded executor), coordinated polling,
  availability/staleness tracking, bounded reconnects and clean unload.
- Expose only validated units and meanings; unknown values are unavailable,
  not zero. Preserve stable unique IDs and device identifiers.
- Writes default to disabled. Require firmware-specific allowlists, limits,
  explicit opt-in and readback. Never retry an ambiguous write blindly.
- Use HA recorder, automations and notifications; COP requires valid measured
  heat and electrical energy inputs. No dependence on an external desktop UI.
- Test setup, reload, restart, duplicate connections, offline behavior and
  upgrade compatibility on supported Home Assistant versions and actual hardware.

The [development index](../modules/development/README.md) tracks NIBE and
Thermia separately from the distribution allowlist. Code remains on the
linked feature/research branches until reviewed. Never copy entire laboratory
directories into a release ZIP.

Independent driver alpha tags are planned, but the current workflow only
publishes version tags starting with v. Implement and verify the tag workflow
before releasing driver-specific assets. A future unified HACS package needs
a single-domain packaging review and installation tests; it is not available now.

## Branch strategy

| Branch | Function | Maintenance |
|---|---|---|
| main | Reviewed single source of truth | Pull requests |
| feature/* | New devices and experimental code | Review, test, merge to main |
| download/* | One small module per branch | Automated copies; no manual edits |
| stable/* | Previously validated/pinned versions | Never silently overwrite |

The package workflow validates each module on pull requests and main pushes.
When main passes it refreshes the distribution branches, with their
individual Git commit history preserved. A version tag starting with v
publishes named module ZIPs and checksums as GitHub Release assets.

Only the distribution-sync and tagged-release jobs require write permissions.
The package validation job is read-only. Untrusted PRs cannot publish
branches or releases.

## Adding a new module

1. Develop on a feature branch, defining the exact device, firmware,
   protocol, safety limits and validation status.
2. Prefer a vendor adapter under the existing OpenLVI core. A separate experimental module is acceptable during development; preserve existing domains and stable entity IDs.
3. Review and add only necessary files to modules/catalog.json.
4. Provide a Home Assistant installation guide, config-entry and entity tests, and clear physical
   verification limitations. Never commit passwords or device local keys.
5. Run module tests and the ZIP packager, then open a pull request to main.
6. The main workflow will generate the download branch automatically.
   Do not modify download branches by hand.

## Important boundaries

The OpenLVI package carries the legacy Ouman reader as a USB protocol
dependency; only one integration may actively poll a given serial port.
Mango Tuya Local has its own setup flow and dashboard, not a combined
OpenLVI wizard. The multi-domain umbrella repository is not advertised
as a single-click HACS integration; dedicated repos are preferable for
individual HACS distributions.

All live installations must preserve native frost, pump, pressure,
over-temperature, fire and ventilation safeguards. Modbus, BACnet and
unsecured local HTTP ports must never be exposed publicly.

EZVIZ cloud camera components are deliberately outside this distribution.
