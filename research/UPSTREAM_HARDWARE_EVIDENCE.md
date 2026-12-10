# External hardware evidence

Reviewed 2026-12-10. This register records upstream reports of physical hardware compatibility, not OpenHVAC hardware acceptance. No claim of 100% reliability, all-firmware compatibility or comprehensive write verification is made. Neither code nor firmware is imported by this document.

## Candidates with explicitly named physical models

| Project | External physical evidence | Proposed reuse | Licensing |
|---|---|---|---|
| [HeishaMon](https://github.com/heishamon/HeishaMon) | [User-confirmed Aquarea model identification table](https://github.com/heishamon/HeishaMon/blob/main/HeatPumpType.md) includes WH-MDC05H3E5, WH-MDC07H3E5, WH-MDC09H3E5, WH-MDC05J3E5, WH-MDC07J3E5, WH-MDC09J3E5, plus K/L/M generation entries. This establishes reported model recognition, not every command or telemetry field. | Reuse existing separately installed gateway via MQTT or HTTP JSON. Do not duplicate its native serial implementation. | [MPL-2.0](https://github.com/heishamon/HeishaMon/blob/main/LICENSE); review per-file notices. |
| [SwiCago/HeatPump](https://github.com/SwiCago/HeatPump) | [Maintainer's known-working model list](https://github.com/SwiCago/HeatPump/wiki/Supported-models) includes MSZ-GL, MSZ-FH, MSZ-SFVE, MSZ-GE80VA2, MSZ-GE35VAD. | Existing CN105 gateway/ESPHome bridge; compare available telemetry and configuration. No assumption that Ecodan supports the same protocol. | Repository lists GPL-3.0; individual files/dependencies need license review. No vendoring into the MIT core. |
| [Konderi/esphome-mitsubishi-heatpump](https://github.com/Konderi/esphome-mitsubishi-heatpump) | README explicitly reports integration testing on MSZ-GL06NA, MFZ-KA09NA, MSZ-FH35V and MSZ-LN35VG2W. | Consume existing HA entities from a separately installed compatible bridge. Validate current ESPHome versions and hardware before adoption. | No clear license verified for this repository during review; do not copy code. |

## Other promising projects, not admitted as verified model profiles

| Project | Reason for deferral |
|---|---|
| [EMS-ESP](https://github.com/emsesp/EMS-ESP32) | [Supported heat pumps](https://emsesp.org/Heat-Pumps) and [entity database](https://docs.emsesp.org/All-Entities) are substantial, but this review did not establish exact physical test scope for each device/operation. Prefer external MQTT/API interoperability and review device-specific evidence before promotion. |
| [P1P2MQTT](https://github.com/Arnold-n/P1P2MQTT) | Extensive Daikin work, but model-specific test coverage needs review. Upstream license is CC BY-NC-ND 4.0 with exceptions; do not copy or adapt source into MIT OpenHVAC without appropriate permission. |
| VOLTTRON, XBOS, OpenMUC, Open-FDD | Platforms or analytics rather than proof of a particular HVAC controller's physical interoperability. Assess separately as optional infrastructure. |

## Acceptance and integration policy

Use the upstream installation as a separate optional gateway where possible. Record exact gateway revision, model, firmware, transport and operation; link specific test evidence. Validate transport, data schema, units, stale/unavailable behavior, reconnection, and display comparison on the connected model before listing an OpenHVAC integration as hardware verified. For HeishaMon prefer documented MQTT telemetry or single-topic JSON reads; full JSON requests may reset interval energy counters. Preserve device protections and avoid simultaneous conflicting controllers. Keep write capabilities disabled until separately validated with readback and authorized field/bench testing. Record actual test results including failures. Do not infer native device support from MQTT interoperability, nor present upstream test reports as OpenHVAC tests. No new runtime driver is enabled by this register.

The upstream projects are independently maintained and all license notices and source attributions must be retained if any code is later incorporated. This review records facts and links only.
