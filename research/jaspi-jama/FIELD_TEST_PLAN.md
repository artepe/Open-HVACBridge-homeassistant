# Field validation plan

## Priority
1. Jämä Star Inverter 43/28: confirm identity against the previous NIBE F1355 observations; record exact display/controller software separately.
2. Jämä Star RST 6: replicate the upstream NibeGW observation on an authorized device; compare to the physical panel.
3. Jäspi TW AIR and MCU 40: start with an installed, documented MODBUS 40 accessory. Identify outdoor unit, accessory firmware, unit ID, serial configuration and word order.
4. Remaining models: collect manuals and controller information before selecting a protocol.

## Read-only acceptance
Record model, firmware, controller and accessory revision, source document and physical panel readings. Redact serial numbers, site identifiers and network addresses. Verify connection electrically and use an isolated test installation without competing bus masters. Do not disconnect existing controls or probe arbitrary live terminals. If a service connection is marked nonfunctional, it is not an approved interface. No USB reset or active console commands until a separate reviewed procedure exists for the exact controller.

Capture raw frames and timestamps for a bounded set of documented read points. Check outdoor, supply, return, target, DHW, compressor operation, alarm/status, pump speeds and energy meters when present. For ground source also check brine temperatures; for air source defrost and outdoor unit data. Distinguish missing/sentinel values, status codes, alarm history and actual faults. Compare each value to the panel, including scale and units. Do not infer COP without compatible thermal and electrical power measurements.

Verify timeouts, missing responses, disconnect/reconnect, stale values, multiple-unit identification and Home Assistant setup/unload. No new write operations, no compressor safety parameter changes, no firmware export or modification. Future writes require exact model/firmware, documented ranges, independent review, baseline and readback, failure handling and separate authorized field acceptance.

## Acceptance record
Record each point with source, raw value, decoded value, timestamp, panel comparison and status (candidate / observed / verified). Only enable reviewed profiles after hardware and HA acceptance; unknown models remain disabled.
