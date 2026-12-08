# OpenHVAC architecture

## Current state and target

The current repository contains Home Assistant integrations and research code. The planned standalone core is not yet implemented or released. Extract working protocol logic incrementally rather than rewriting the existing drivers.

The target separates transport, device semantics, normalized measurements and application lifecycle. Home Assistant, Service Pro and building gateways can consume the same core through a Python SDK or optional service interfaces.

## Proposed boundaries

1. Protocol adapters: Modbus TCP/RTU, EMMY USB, Ouman USB, local Tuya, BACnet and other documented interfaces. Own framing, timeouts, exclusive access and reconnects.
2. Versioned device profiles: manufacturer, model, firmware, point mapping, units, scaling, sentinel values and evidence.
3. Unified measurement model: source and normalized value, unit, source/receive timestamps, quality, device identity and verification scope. Never equate unrelated measurements.
4. Core: device sessions, scheduling, event stream, calculations, deterministic diagnostics and approved write policy. No Home Assistant imports.
5. Optional interfaces: Python SDK, standalone CLI/server, REST, WebSocket and MQTT.
6. Consumers: Home Assistant integration, Service Pro, and Raksense Gateway. Existing Home Assistant may also supply measurements through an optional connector.

Avoid concurrent access to physical serial links or fragile gateways. A single collector can share observations with several consumers.

## Migration and compatibility

First extract and test one read-only driver in an environment without Home Assistant. Thermia Modbus TCP is a candidate; keep firmware maps separate. Test with fixtures before supervised field acceptance. Do not label simulator coverage hardware verification.

Keep the existing `custom_components/openlvi` domain and source as legacy compatibility and extraction material until a replacement is validated. Preserve entity/unique IDs, installed configurations and pinned legacy branches. Mango Tuya Local and Ouman EH-800B legacy remain independently installable.

The former experimental bridge, Lovelace dashboard, ESP32 demo and supplementary automation examples are no longer active distribution targets. Their source and historical downloads are retained; they are not maintained as part of the new core direction. Do not delete dependencies before reviewing imports, tests and migration requirements.

## Safety and data quality

Read-only by default. Enforce model/firmware-specific write allowlists and bounds at the driver boundary, explicit approval, fresh pre-read, readback and uncertain-write handling. No arbitrary register writes or AI-controlled physical settings. Preserve native safety functions. Never publish raw device ports or credentials.

Distinguish physically verified reads/writes from simulations, research and unverified profile semantics. Treat unavailable, invalid and stale values explicitly.

## Release management

Main is reviewed source; feature branches are development; stable branches are pinned historical releases. The active package allowlist is `modules/catalog.json`. Download branches for retired modules are historical and are not refreshed. Package validation and CI must pass before publishing. See [downloads](DOWNLOADS.md) and [development index](../modules/development/README.md).
