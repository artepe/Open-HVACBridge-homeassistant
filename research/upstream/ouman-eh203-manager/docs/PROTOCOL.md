# Native serial protocol (experimental)

## Wire parameters
RS-232 electrical levels, **4800 baud, 8 data bits, no parity, 1 stop bit**, no RTS/CTS, DSR/DTR or XON/XOFF flow control. This is **not TTL UART** and is **not Modbus RTU**.

## Observed read request
```text
02 81 02 00 PP CC
STX  operation?  length?  reserved?  parameter ID  checksum
```
Only the read request's exact bytes are proven; names of intermediary fields are provisional. `CC=(0x81+0x02+0x00+PP)&0xFF`.

Example reading parameter 18 (`0x12`): `02 81 02 00 12 95`.

## Observed response
```text
02 HH NN 00 PP DD ... DD CC
```
- `HH` varies (`02`, `06`, etc.); **do not assign alarm semantics**.
- `NN` is the response's logical length; full frame is `NN+4` bytes.
- The `00 PP` prefix echoes the parameter ID for accepted responses.
- Data starts at absolute frame offset **5** (zero-based). Thus `frame_offset=data_offset+5`.
- `CC=sum(frame[1:-1])&0xFF`.
- The rejected response includes `00 FF` instead of `00 PP` and has `NN=02`: e.g. `02 01 02 00 FF 02`.
- Do not rely on the response header's exact value to decide success.

Example ID 18 normal outdoor temperature `-4.10°C`:
```text
02 02 04 00 12 FE 66 7C
```
Data `FE 66` is signed big-endian int16 `-410`; divide by 100. At sensor-disconnection a raw `86 5A` was observed and must be treated as invalid rather than -311.42°C.

Other observed response sizes include ID 98 and 99, each 188 bytes (182 data bytes). Size receiving buffers for a full response, and do not assume every ID has a 31-byte data field.

## Parser invariants
1. STX must equal `0x02`.
2. Read first three bytes, then `length+1` additional bytes.
3. Enforce full length == `length+4` and validate checksum.
4. Before using a response, verify the `00 PP` echo (or handle the `00 FF` rejection).
5. Preserve raw bytes and metadata for offline re-analysis; timestamps and changing sensor values are not setting changes.
6. Start with read-only operations. Clock and ID 13 room setpoint writes are verified; other configuration writes and recovery remain untested.

## Open protocol questions
- Meaning of response header bits and changing event/status bytes.
- Whether addressing above single-byte IDs exists.
- Configuration-block write semantics, rejection handling and persistence.
- Read/transfer semantics for large blocks and any hidden EEPROM/configuration areas.
- Firmware-dependent layouts.

## Observed write request

`02 82 NN 00 PP DATA... CC`, where NN = data length + 2 and CC is SUM8 excluding STX. Acknowledge by checking length, checksum and echoed ID, then independently read back. ID 2 clock, ID 12 L1 room compensation gain and ID 13 L1 room setpoint writes are verified.

## First successful serial write — 2026-11-26

Bench EH-203 firmware 2.15, ID 2 clock. Operator-confirmed single write followed by two reads. Exact terminal transcript (all six frames checked for length and SUM8):

```text
TX: 02 82 09 00 02 07 EA 0B 1A 12 20 17 EC
RX: 02 06 02 00 02 0A
TX: 02 81 02 00 02 85
RX: 02 2E 09 00 02 07 EA 0B 1A 12 20 17 98
TX: 02 81 02 00 03 86
RX: 02 06 09 00 03 07 EA 0B 1A 12 20 19 73
```

Written clock: 2026-11-26 18:32:23; ID 2 readback identical; ID 3 readback 18:32:25. The write acknowledgement has no data beyond the echoed ID. Header 06 was observed, not established as a universal success indicator. Persistence across power loss, ID 3 writability and configuration-block writes remain untested.

## ID 13 configuration write and persistence — 2026-11-26

Bench firmware 2.15: L1 room setpoint 25.0→25.1°C, U16 BE at data offsets 1–2. Read-modify-write preserved the other bytes; operator reported only offset 2 changed FA→FB and full block match. LCD independently confirmed 25.1°C. Operator subsequently confirmed the setting survived the requested power-cycle test; no post-reboot raw serial capture was supplied. Memory technology, endurance and general persistence of other fields remain unknown.

```text
TX: 02 82 21 00 0D 00 00 FB 00 8C 00 32 00 00 00 96 00 D7 00 8C 00 32 00 00 00 96 00 00 00 00 00 00 00 00 00 00 2A
RX: 02 06 02 00 0D 15
TX: 02 81 02 00 0D 90
RX: 02 06 21 00 0D 00 00 FB 00 8C 00 32 00 00 00 96 00 D7 00 8C 00 32 00 00 00 96 00 00 00 00 00 00 00 00 00 00 AE
```

All four transcript frames checked for length and SUM8; the 31-byte write and readback data match exactly. Avoid redundant writes, automatic retries and periodic writes of unchanged settings.

## ID 13 restoration — 2026-11-26

L1 room setpoint restored 25.1→25.0°C after the persistence test. Operator transcript reports only offset 2 FB→FA and full block match. All four frames independently checked for length and SUM8; write and readback data identical. Successful acknowledgement header 16 and readback header 1E demonstrate that success must not require header 06. No post-restoration LCD or power-cycle check reported.

```text
TX: 02 82 21 00 0D 00 00 FA 00 8C 00 32 00 00 00 96 00 D7 00 8C 00 32 00 00 00 96 00 00 00 00 00 00 00 00 00 00 29
RX: 02 16 02 00 0D 25
TX: 02 81 02 00 0D 90
RX: 02 1E 21 00 0D 00 00 FA 00 8C 00 32 00 00 00 96 00 D7 00 8C 00 32 00 00 00 96 00 00 00 00 00 00 00 00 00 00 C5
```

## ID 12 room compensation gain write — 2026-11-26

Firmware 2.15 bench: L1 gain 5.0→4.9, U8 /10 at data offset 7. Operator reports only offset 7 changed 32→31, full block match and LCD confirmation. All four frames checked for length and SUM8; write/readback data match exactly. Acknowledgement header 2E, readback header 36. Persistence and restoration of this field not yet tested.

```text
TX: 02 82 21 00 0C 26 19 14 0F 32 00 00 31 0A 1E 05 0F 46 FA 02 00 64 00 00 02 05 00 01 00 00 00 19 00 00 00 00 77
RX: 02 2E 02 00 0C 3C
TX: 02 81 02 00 0C 8F
RX: 02 36 21 00 0C 26 19 14 0F 32 00 00 31 0A 1E 05 0F 46 FA 02 00 64 00 00 02 05 00 01 00 00 00 19 00 00 00 00 2B
```

## ID 65 L1 five-point curve Y3 serial write — 2026-11-26

Dry run `ouman-write-fo016u6o.json`; actual write `ouman-write-lxoj52t3.json`. Firmware 2.15, Y3 25→26°C at ID 65 data offset 3. All 16 actual TX/RX frames independently validated for STX, length, SUM8 and echoed ID. Write ACK `02 06 02 00 41 49`. Full 31-byte readback matches proposed block; only offset 3 changes 19→1A. ID 12 mirror automatically changes only offset 1 from 19→1A without an ID 12 write. Operator confirms LCD 0°C=26°C. Persistence and restoration not yet tested. This proves synchronization for this field and direction only. Raw JSON remains local.

## ID 65 Y3 persistence and restoration — 2026-11-26

Operator confirmed LCD 0°C=26°C after power cycle. Post-cycle dry run `ouman-write-kw8vnk5z.json` shows ID 65 offset 3 and ID 12 offset 1 both 1A. Restoration `ouman-write-7x8hhuye.json` 26→25°C: all 16 TX/RX frames independently validated with Python for STX, length, SUM8 and echoed ID; proposed/readback match, only ID 65 offset 3 and ID 12 offset 1 change 1A→19. ACK `02 02 02 00 41 45`. Operator confirms LCD restoration with a small unmeasured display delay. Automatic mirror synchronization verified for increasing and decreasing Y3 via ID 65, not reverse ID 12 writes or other points. No post-restoration power cycle reported. Raw JSON not committed.

## ID 65 signed X2 experiment — 2026-11-26

Dry run `ouman-write-k2wni0jf.json`, write `ouman-write-cx2byrsk.json`, restoration `ouman-write-n32yr9lf.json`. X2 −12→−11→−12°C, signed byte at offset 6 F4→F5→F4. Both actual logs report verified and operator confirms LCD. ID 12 remains byte-identical in both directions. Restoration independently validated in Python: all 16 frames pass STX, length, SUM8 and ID echo; proposed equals readback, only offset 6 changes. X2 power-cycle persistence not separately tested. Raw logs not committed.

## ID 16 DHW setpoint write experiment — 2026-11-26

Dry run `ouman-write-xo_bodgm.json`, actual write `ouman-write-lt3_h3d1.json`, restoration `ouman-write-gri329gh.json`. U16BE offsets 1–2, scale 0.1°C, 58.0→58.1→58.0°C (0244→0245→0244). Both actual logs report verified; operator confirmed LCD both ways, restoration immediately visible. Restoration independently checked in Python: 10/10 frames pass STX, length, SUM8 and ID echo, write payload and readback match proposed, only offset 2 changes. ACK `02 06 02 00 10 18`. Persistence not separately tested. Raw logs not committed.

## 2026-11-27 read-only payload discoveries

IDs 42, 51 and weekly schedule pairs 4/5 and 6/7 are decoded in [PARAMETER_MAP.md](PARAMETER_MAP.md). LCD experiments do not establish serial write semantics. ESPHome/HA must use 0x81 exclusively. Header variations remain uninterpreted.

## Relay read-only discoveries

IDs 8/9, 14, 44, 45, 58 and 59 are documented in [PARAMETER_MAP.md](PARAMETER_MAP.md). With burner control active, all IDs 128–255 returned the valid rejection frame `02 01 02 00 FF 02`. This does not establish behavior on other firmware or commands. No relay serial writes tested.

## Digital input and alarm response observations

ID43 packs three digital input function nibbles (Dig1 low and Dig2 high nibble of data byte 1; Dig3 low nibble of byte 0). See PARAMETER_MAP.md for codes. In the pump alarm experiment ID43 response header changed 02 → 06 on alarm, then 02 on LCD acknowledgement while the alarm remained displayed, and stayed 02 after clearance. Do not interpret header bit 2 globally: IDs 96–101 returned 06 even after clearance. ID46 retained its timestamp after acknowledgement and clearance; its exact event semantics are unknown. Header values must not be used alone to infer active alarms.

## Measurement 6 context-dependent decoding

ID17 routing offsets 8/9/11/19 select L2 room/free temperature/wind/pressure respectively when set to 05. ID27 cannot be decoded as temperature unconditionally: pressure mode uses BE /100 bar; wind scaling unverified. ID54 candidate BE /1000 bar in pressure mode. ID47 offsets 0–3 pressure settings /10 bar. See PARAMETER_MAP.md for evidence and limitations. LCD changes do not validate serial writes.

### 2026-11-27 — Bus measurement and stale-value checkpoint (firmware 2.15)

ID17 data offsets are zero-based, excluding the echoed address and ID. Routing code 0x0B (bus) was observed at offset 8 (L2 room), 11 (wind), and 12 (solar); disabling each restored 0x0C. Physical measurement 6 uses 0x05. Disabling measurement 6 restored offset 19 to 0x0C and ID27 to 00 00, but ID54 retained 17 70 (consistent with the previous 6.0 bar reading). Outdoor bus selection was refused as channel already occupied; L1 room, energy and water bus routing remain unverified. Actual LCD menu includes wind and solar separately, not S-compensation. Dig3 remained configured for energy during bus tests (ID43 04 03).

L2 bus without a source produced a room error and ID15 final L2 target rose from 48 to 70 °C; disabling restored 48 °C. Wind bus without a source displayed 96.1 m/s with an alarm; encoding remains unknown. Solar bus selection unexpectedly displayed a network pressure alarm at 6.0 bar despite pressure routing being disabled. After disabling solar and acknowledging, operator confirmed the alarm disappeared; ID54 still retained 17 70. Suspected firmware defect or stale alarm handling, not a proven root cause. Do not treat ID54 alone as live pressure or infer valid bus measurements from routing alone. ID46 timestamp and response header flags are not reliable universal alarm indicators.

Manual Dig3 energy pulses at 1.0 kWh/pulse changed LCD instantaneous power but did not establish a serial power or energy field; IDs60/61 remain unidentified. Continuous pulse scan had missing responses at IDs46,54,59; cause unknown. Defer until controlled pulse generator testing. Across ten checkpoint captures, 2557 present TX/RX frames passed STX, length, SUM8 and ID echo checks; three responses were absent. No serial writes performed. ESPHome remains read-only; portable restore must exclude stale/live measurements and alarm state. Bus routing writes are not validated.

## 2026-11-27 checkpoint: remaining settings, GSM and DHW boost

Bench firmware 2.15, read-only captures. Data offsets exclude the two-byte response payload prefix.

- Room temperature delay: ID12 offset20 and ID14 offset16 both 05 -> 0F for 0.5 -> 1.5 h; U8 /10 h, UI 0–2 h in 0.5 h steps. LCD synchronizes both copies; serial write synchronization untested.
- Power limit: ID44 offsets5–6 U16BE, 03 E7 -> 01 41 for 999 -> 321 kW; UI 0–999 kW, step 1. Zero semantics unknown. Subsequently restored to 999.
- GSM device ID: ID95 offset0 00 -> 01 enables ID; offsets1–4 ASCII four digits (1234 tested), preserve leading zeros; offsets5–10 ASCII EH-203 model designation, unchanged. SMS protocol role of model string unknown. GSM1 number accepted by long OK press, retained on menu reentry without GSM module, but no serial storage field identified. Editor accepts digits, + and comma. GSM2, maximum length and power-cycle persistence untested. Do not publish real phone numbers.
- Finnish/Swedish language selection has no identified field in current read scan. Trend display is live data, not a portable setting.
- ID16 offset4 DHW boost 00 -> 05, UI 0–25 °C; offset6 DHW high alarm 41 -> 48 (65 -> 72 °C), UI 65–120 °C. Adjacent preceding bytes at offsets3 and5 are zero; U16BE layout plausible but high-byte meaning unverified. Distinguish high alarm from deviation alarm at offsets23–24.
- ID42 offset0 low nibble DHW operating mode: 00 auto, 04 mechanical manual, 05 electrical manual, 06 no boost, 07 continuous boost. Non-auto warning appeared on LCD; no reliable serial warning flag established. Auto restored in lv_schedule capture.
- DHW boost schedule confirmed in shared heating table ID4/5 and ID6/7: with 14 existing L1/L2 events, ID6 offsets1–2 = 04 51 (1105 min, 18:25), offsets3–4 = 04 D3 (1235 min, 20:35); ID7 offsets0–1 = 15 2A (Mon/Wed/Fri and Tue/Thu/Sat), offsets14–15 = 12 22 (boost on/off). Event high nibble 1 on, 2 off; low nibble 0 L1, 1 L2, 2 DHW, 3 relay1, 4 relay2. Relay events observed in ID8/9. ID10/11 role and total capacity remain unconfirmed.
- All eleven checkpoint captures contain 128 records, 72 accepted and 56 rejected each. All 2816 TX/RX frames passed STX, length, SUM8, ID echo and payload correspondence checks. This is structural validation, not proof of every semantic mapping.
- No new serial writes validated. ESPHome/HA remains strictly read-only. Portable backup may represent identified persistent settings and schedules; restoration remains restricted to write-tested fields, preserving unknown bytes and excluding live operating overrides. Next open investigation: relay temperature-control hysteresis.

## 2026-11-27 checkpoint: command space and alarm experiments

Bench firmware 2.15. Relay temperature-control hysteresis changed from 1 to 10 °C on LCD and retained after reboot (operator observation); the two scans differ only in IDs 2, 3, 25, 36, 38 (clock/measurement data). No serial field identified; do not confuse it with ID44 offset28 or burner hysteresis. ID54 stale pressure value cleared on reboot.

- Command sweep: MODE=0, ID=1, all command bytes except 82 and 84. 254 probes, 27 controls; 237 rejected and 17 accepted probes. Commands 81,89,91,99,A1,A9,B1,B9,C1,C9,D1,D9,E1,E9,F1,F9 returned ID1. Mask (command & 0x87)==0x81 describes these observed aliases only, not a general decoder guarantee. 85 returned ID46 once. Separate 80/83/85 probes rejected. MODE 2,128,255 with 81/ID1 returned the same identity as MODE0; no general MODE semantics established.
- Single 84/ID1 probes sometimes returned ID46, including during active pump alarm; other attempts including fresh alarm rejected. 84/ID0 and 85/ID1 or ID46 rejected during active alarm. Neither command demonstrated LCD alarm acknowledgement. ID46 data from accepted 84 matched subsequent 81/ID46. Do not label 84/85 as confirmed read or acknowledgement commands.
- Three ID sweeps: 84 and 85, MODE0, IDs 0–255, starting states active unacknowledged, active acknowledged, clear. Each had 512 rejected probes and 108 successful controls (54 identity, 54 ID46); all 1536 probes rejected. Header counts (hex): unack 01:512,02:106,2E:1,3A:1; ack 01:512,02:108; clear 01:511,02:106,2E:1,32:1,39:1. Exceptional headers cluster at start; bit5 is not a reliable active alarm indicator. ID46 payload constant within each sweep; unack/ack identical, clear differs only timestamp (15:01:22 to 15:06:25 controller time). Initial state labels are operator observations, not continuously verified state.
- Structural revalidation of four JSONL sweeps and 14 single probes: 4310 TX/RX frames, zero STX/length/SUM8 failures. Post-command-sweep scan compared to reboot scan: only IDs 2,3,25,36,38,46 payloads changed; no observed persistent setting change in that comparison, not proof of absence of side effects.
- Open hypothesis: event flags or queue may be consumed by traffic; initial 81 controls could influence subsequent probes. Original MODBUS-200/EH-485 accessory may use a different transaction sequence or active protocol translation between controller-side serial interface and external RS-485 bus. Not verified; RS-485 electrical signaling alone does not establish Modbus framing on the controller side. Future work: passive capture on verified electrical interfaces of original accessory, compare both sides, no injection on production bus.
- Production ESPHome/HA and backup acquisition use canonical 81 only. No reliable alarm-state sensor yet. Unknown opcodes and aliases remain bench-only; no new write fields approved. Next implementation: raw backup and portable known-settings representation, followed by guarded restore using existing write-tested allowlist, preserving unknown bytes and excluding identity/live state. Unknown alarm commands and hysteresis mapping are not blockers.

## Parallel-shift dependency (EH-203 2.15, isolated bench, 2026-11-28)

A canonical 0x82 settings write to ID 12 changing payload offset 27 from 0x00 to 0xFB (-5 °C) returned ACK and an exact ID 12 readback, but also changed ID 65 offset 9 to 0xFB. All other monitored restore blocks matched. A subsequent two-block physical test changed L1 -5 to -3 and L2 0 to -4; exact full restore-block readback and LCD values confirmed the corresponding L2 dependency (ID 14 offset 23 -> ID 66 offset 9).

The planner predicts this one-byte mirror as a side effect of the settings write. It must not issue an additional write to the curve block. Other curve bytes remain subject to exact comparison; a mismatch is a stop condition. Both restore and draft planning share the dependency rule. Physical persistence of the newly expanded settings and restore regression remain to be tested. No production authorization or curve-mode expansion is implied.

## Common layout profile and experimental configuration migration

The read-only layout evidence for firmware 2.15 and 2.16 is the same accepted set of 72 IDs and the same payload lengths. The original source capture stays immutable; firmware is derived from ID 1, never the expected_firmware metadata. Matching layout is necessary, not sufficient, for a safe write.

The shared restore planner now accepts source interpretation evidence independently of target-side write evidence. 2.15 is the only bench-validated write target; 2.16 is an experimental source, not a write target. Unknown source firmware and unknown targets remain blocked. Both source and target need complete, structurally verified captures with the observed layout, separate controller and firmware mismatch approval, and an exact approved plan. The GUI additionally requires the existing BENCH confirmation for physical writes. Identity bytes and excluded blocks are not copied.

The first physical migration is 2.16 -> 2.15 on an isolated bench with loads disconnected. The same field allowlist, bounds, dependency checks, target identity checks and full monitored-block readback apply. Unsupported transitions block the entire plan, rather than silently skipping settings. In particular, relay mode 5, populated schedule replacement, certain routing assignments and other untested transitions may block a real configuration; they must be validated separately. A verified readback does not establish persistence until a power-cycle capture and comparison have been performed. No production writes or general firmware compatibility claim is implied.

## Field case: district-heated residence and isolated spare (2026-11-29)

The source controller is an EH-203 firmware 2.16 in a district-heated house with hydronic underfloor heating and domestic hot water. It regulates two automatic valves (TV1/TV2); the installation includes a heating circulation pump (P2) and a domestic hot-water circulation pump (P1). The owner's historical system description identifies a 45 °C underfloor heating limit and a separate room-thermostat-controlled distribution manifold. The low-temperature curve is installation-specific, not a universal EH-203 default. Oil-heating and other configurations require their own functional validation. The 2021 description inferred wind compensation was not in use; the owner clarifies the cable endpoints are unknown. The present routing byte at ID17 offset 11 suggests a configured wind measurement under the provisional mapping. A 2026 wiring photograph appears to show inputs 1, 2, 4, 7 and 8 connected, with input 6 signal terminal unoccupied (manufacturer manual p. 45). This supports an unused physical wind input, not a confirmed absence of the software configuration. Do not infer sensor wiring or active wind compensation from a raw byte alone. Verify the LCD configuration on the isolated spare and distinguish historical documentation from current observations.

The source was captured read-only. Physical experiments use a factory-reset firmware 2.15 spare with all loads disconnected. Private captures, serial numbers, installation photographs and service credentials are not published.

Two exact candidate writes are available via the separate research CLI:
`python -m ouman_eh203.bench_probe --port /dev/ttyUSB0 --field l1_deviation_alarm --output-dir bench-captures`
and
`python -m ouman_eh203.bench_probe --port /dev/ttyUSB0 --field dhw_high_alarm --output-dir bench-captures`.
The first tests 25 -> 27 °C (ID12 offset 26); the second tests 65 -> 70 °C (ID16 offset 6), only with boost zero and adjacent high bytes zero. Each takes a current capture, requires BENCH confirmation, rechecks identity/state, creates a safety capture and journal, and verifies all 16 restore blocks exactly. Check LCD, then power cycle and acquire a new full backup. A mismatch or uncertain write stops the experiment; no retries. Physical acceptance on 2026-11-29: both exact transitions succeeded; LCD and power-cycle persistence confirmed by operator, 169 tests passed. DHW journal independently checked: only ID16 offset 6 changed (41→46), all 16 blocks match expected; both 72-ID pre-write captures have valid checksums and hashes. The L1 value 27 is also present in the DHW pre-write captures. L1's separate journal and post-reboot capture have not been independently reviewed. Restore now permits these exact transitions, not arbitrary alarm changes. ID17 differences not explained by currently authorized routing updates now explicitly block planning.

## LCD checkpoint investigation: pump and sensor discovery

The Finnish EH-203 manual (https://ouman.fi/wp-content/uploads/2018/08/EH-203__manual__fi.pdf), p. 17, states that Starttitoiminta recognizes connected and removed sensors and enables sensor alarms; the supply sensors determine available heating circuits. Factory reset also recognizes installed sensors (p. 28). Consequently the production/bench differences in ID17 offsets 3, 7, 10, 15, 16 may describe discovered sensor availability rather than transferable configuration. This is a hypothesis; do not copy these bytes or classify them as ignorable before an isolated physical test. Offset 11 still needs a separate measurement-6 selection experiment (p. 30).

Page 26 describes relay 1 heating pump Auto and summer shutdown, including circuit-specific valve behavior. Code 05 at ID44 offset 10 is a candidate for pump control; ID44 offset 8 and ID12 offset 22 are not yet established as summer threshold/valve behavior.

Use the read-only CLI `python -m ouman_eh203.bench_trace --port /dev/ttyUSB0 --output NEW.json [--previous OLD.json]`. It verifies each capture, requires a common identity for comparison, and prints every accepted payload difference (including non-restore blocks). No write commands are sent. Keep each file private. On the isolated 2.15 spare with all loads disconnected, capture before and after each LCD action: pump Auto, summer stop threshold change to 25, then change one L1 valve behavior; restore the chosen setting only after capturing it. Separately capture before/after Starttitoiminta with the same sensor connections; if needed repeat with only simulated inputs 1, 2, 4, 7, 8 connected, powered off for changes. Do not select or change live production settings. Measurement 6 selection is a separate checkpoint. No serial write authorization added.

The actual restore build now rejects any unexplained difference in ID17, not just its Dig3 mirror. The current ORDER deliberately does not include serial writes to ID17; its exact physical semantics must be established before changing that.

### Pump Auto LCD checkpoint (2026-11-29, firmware 2.15)

Both 72-ID captures verified: record hashes, all 288 TX/RX frames, identical identity and lengths. Selecting heating pump Auto changed only ID44 payload offset 10 (00 -> 05) in the monitored settings; remaining payload changes were clock/timestamp bytes in IDs 2, 3, 36, 38. Operator reports L1 valve close selected, L2 valve regulate selected, and summer outdoor threshold 19 °C. ID12[22]=01, ID14[18]=00 and ID44[8]=13 hex (19) are correlations only, not independently established mappings. Next change threshold alone 19 -> 25 °C and capture, then change L1 valve behavior alone from close to regulate and capture. No serial write or persistence verification for pump mode yet.

### Pump summer stop LCD mapping

The next two 72-ID captures verified without checksum or length errors. Changing the outdoor threshold 19 -> 25 °C changed only ID44[8] among restore blocks (13 -> 19 hex). Selecting L1 regulate instead of close changed only ID12[22] (01 -> 00). Other changes were clock and live data in IDs 2, 3, 15, 23, 36, 38. The old provisional registry key valve_center_close is replaced by pump_summer_threshold (°C); l1_summer_valve_close is a separate enum (0 regulate, 1 close). ID14[18] is still a hypothesis, not a mapped field.

Exact experimental CLI probes now cover r1_config 0 -> 5, pump_summer_threshold 19 -> 25, and l1_summer_valve_close 1 -> 0. Return the isolated spare to the observed baseline on LCD (L1 close, threshold 19, R2 unused, R1 unused; leave L2 regulate) before these tests. Run each separately in that order, using the existing bench_probe CLI, stop on any unexpected readback, verify LCD and power-cycle persistence. Metadata/reporting is updated; restore allowlists are unchanged pending serial evidence. No private captures committed.

### Pump serial-write evidence (2026-11-29, isolated 2.15)

Operator reports the three probes and LCD checks succeeded; the automatic suite passed after registry-consumer fixes. The two supplied single-field journals independently establish ID44[8] 19 -> 25 and ID12[22] 1 -> 0: valid write/ACK checksums, exact expected/observed equality across all 16 monitored restore IDs, and no other monitored payload changes. Three supplied 72-ID captures passed record SHA-256, frame checksums, ID and payload correspondence. The threshold journal's observed state equals the valve journal's before state. R1 mode 05 is present in the threshold pre-write capture; its separate write journal was not supplied. Both supplied journals are readback-only; power-cycle persistence is pending. No new restore authorization in this documentation commit.

Prior LCD experiments (2026-11-27, PARAMETER_MAP.md) already locate R2 at ID44[9] and establish codes 00 unused, 01 weekly time control and 04 coupled 230 V motor control. R1 and R2 are not interchangeable mode sets; coupled motor mode changes both. Before further serial authorization, capture after reboot, then independently change L2 summer valve regulate -> close with R1 pump mode selected (candidate ID14[18]), and capture. R2 weekly control can be checked separately on LCD with all loads disconnected and R1 pump mode held constant; compare every payload and return R2 to unused before migration. No private captures included.

### Pump persistence and R2 LCD evidence (2026-11-29)

The operator confirms power-cycle persistence. Three subsequent 72-ID captures were independently verified (record hashes, 432 TX/RX frames, identical controller identity). The post-reboot capture has ID44[8]=25, ID44[9]=0, ID44[10]=5, ID12[22]=0, ID14[18]=0, ID12[26]=27 and ID16[6]=70. The three pump settings therefore survived the reported power cycle.

Within the R1 heating pump menu, changing L2 valve from regulate to closed changes exactly ID14[18] from 00 to 01 among restore blocks; L1 remains regulate. This establishes the LCD mapping for L2 summer behavior (0 regulate, 1 close), not serial-write acceptance. The subsequent selection of R2 weekly time control changes only ID44[9] from 00 to 01 among all non-clock payloads. R1 remains 05. The operator reports five available R2 menu choices: Ei käytössä (unused), Pumppu (pump), Aikaohjelma (weekly time control), 230V moottoriohjaus (coupled motor control), Sähköv. ohjaus (electric resistance heater control). The pump and electric-heater numeric codes remain to be established by individual LCD captures. Do not infer the R2 codes from R1 or menu order. No further serial write authorization was added in this documentation commit; keep all loads disconnected and return R2 to unused and L2 to regulate before the migration test.

### R2 pump and electric heater LCD checkpoints (2026-11-29)

Both new 72-ID captures passed record SHA-256, frame length, SUM8, ID echo and payload correspondence checks (288 TX/RX frames). Relative to R2 weekly time control (01), selecting Pumppu / Varapumppu (backup pump) changed ID44[9] 01 -> 03. Selecting Sähköv. ohjaus (electric resistance heater control) then changed ID44[9] 03 -> 08, with R1 remaining 05. ID45[1] also changed 07 -> 17 (R2 commanded-state bit). Other differences were in clock/timestamp and live measurement blocks. Thus 03 is established for the backup-pump selection, not necessarily every pump subtype. Operator reports two further pump choices: LV pumppu (DHW pump), Vuorottelup (alternating pump). Electric heater menu shows Sähköv. ON 50 and Eroalue 5; candidate offsets ID14[27]=32 hex and ID14[28]=05 are not yet independently verified. Change each LCD setting separately to establish mapping. No serial-write authorization for these R2 or L2 options; experiments only on isolated controller with loads disconnected. Return R2 to unused and L2 summer valve to regulate for migration.

### 2026-11-29 — R2 subtype and heater parameters (LCD evidence, firmware 2.15)

Four 72-ID checkpoints passed SHA-256, frame length, SUM8, echo and payload validation (576 TX/RX frames), compared against the preceding electric-heater capture. Offsets below are zero-based payload offsets.

| ID | Offset | Field | Observed values |
|---|---:|---|---|
| 14 | 18 | L2 valve during R1 summer stop | 0 regulate, 1 close |
| 14 | 27 | R2 electric heater start threshold (°C) | 50 -> 60 (32 -> 3C hex) |
| 14 | 28 | R2 electric heater hysteresis (°C) | 5 -> 8 |
| 44 | 9 | R2 mode | 00 unused, 01 weekly time, 03 pump, 04 coupled motor, 08 electric heater |
| 47 | 5 | R2 pump subtype (when mode 03) | 00 backup, 01 DHW, 02 alternating |

Each heater setting changed exactly its own byte among restore blocks. The pump subtype is independent of the main R2 code; DHW and alternating pump both had mode Auto on LCD and ID59 payload 00000000. Auto/On/Off encoding is not independently confirmed for these pump subtypes; do not treat operational overrides as portable configuration. R2 relay commanded state changed when alternating pump was selected (ID45[1] 17 -> 07). R1 code stayed 05. Heater settings remained stored when selecting pump control. All four new persistent fields are now included in the 87-field read-only registry and metadata, not authorized for serial writes by this change. Code 08 has different meanings for R1 and R2. No private captures committed. Before migration, return R2 heater values to 50/5, pump subtype to backup, R2 to unused and L2 summer valve to regulate through LCD (loads disconnected); keep R1 heating pump, threshold 25, L1 regulate. Verify baseline and investigate Starttitoiminta separately.

### Starttitoiminta with unchanged simulated sensors (2026-11-29)

Two 72-ID read-only checkpoints before and after Starttitoiminta passed record SHA-256, frame length, SUM8, echo and payload correspondence (288 frames). Fixed resistors simulating the sensors remained connected. The LCD offered L1/L2 basic, self-learning or disabled, and DHW controller enabled or disabled; the operator retained L1/L2 basic and DHW enabled. All 16 restore blocks, including the complete ID17 routing payload, were unchanged. Only IDs 2, 3, 15, 36 and 38 changed (clock/time stamps and live status). This supports stability when the physical inputs and controller selections remain unchanged; it does not yet establish automatic routing discovery with removed sensors. ID14[18] is still 01 (L2 valve close) in both snapshots; restore the baseline separately after the investigation. Next isolate one sensor input at a time with power disconnected and loads disconnected, then capture before and after Starttitoiminta retaining the same controller selections where available. Do not copy unverified ID17 bytes or infer that the controller modes are fully represented in the current backup. No private captures committed; no new write authorization.

### T3 removal and Starttitoiminta (2026-11-29, firmware 2.15)

With loads disconnected, the operator powered off and removed the fixed resistor simulating input 3. After restart the LCD reported "Mittaus 3, L1 Huone err." (16:25). ID21 changed from 09 C4 (25.00 °C under existing decoding) to 86 5A (observed disconnected-input value; do not interpret as ordinary temperature). ID17[3] remained 02 after reboot. After acknowledging the alarm and running Starttitoiminta, retaining L1/L2 basic and DHW enabled, ID17[3] changed 02 -> 0C; all other 15 restore blocks and other ID17 offsets remained unchanged. ID21 still contained 86 5A. ID46 also changed at offsets 7, 8 and 16..22 during the combined acknowledge/start sequence; attribution to either action alone is not established. Both new 72-ID snapshots passed record SHA-256, frame length, SUM8, echo and payload correspondence (288 frames). This confirms physical input 3 discovery/removal by the combined LCD sequence, not ordinary reboot. Do not extrapolate every routing slot or authorize direct writes from this single result. Next reproduce the intended source sensor topology on the isolated spare, with only inputs 1, 2, 4, 7, 8 simulated if consistent with the physical wiring evidence; run Starttitoiminta with L2 disabled if offered after removing its supply sensor. Record any other controller-selection changes. Investigate measurement 6 routing separately. Retain all ID17 equality checks until the full sequence is established. No private captures committed.

### Production-like sensor topology (2026-11-29, isolated 2.15)

After retaining simulated inputs 1, 2, 4, 7 and 8 and running Starttitoiminta, the operator reports that L2 was automatically disabled. The new 72-ID capture passed SHA-256, frame lengths, SUM8, echo and payload correspondence (144 TX/RX frames). Relative to the T3 removal/start checkpoint, ID17 offsets 7, 10, 15, 16 changed respectively 04, 09, 0A, 08 -> 0C; all other 15 restore blocks remained byte-identical. L2 settings and curve remain stored despite the disabled circuit. ID33, ID34 and ID41 changed to 0000; ID21 also became 0000 after an earlier disconnected-input sentinel. Do not equate zero live values with valid measurements without considering routing.

The complete ID17 payload now differs from the private 2.16 source at only offset 11 (bench 0C, source 05). Five original differences were resolved by physical topology plus Starttitoiminta, without serial writes. Next select physical measurement 6 as wind compensation through the LCD special-service menu, leaving input 6 disconnected and loads disconnected, then capture. This tests matching the source routing even if the input is physically unused; do not infer valid wind measurements or enable this on a live installation. The existing final ID17 equality guard remains unchanged. Other outstanding restore-block differences are IDs 12, 14 (L2 summer valve 01 vs source 00), 16, 65 and 66. ID44 and ID47 already match the source byte-for-byte. The 3-to-5-point curve conversion still needs a regression on this topology. No raw private snapshots committed, no new serial write authorization.

### Exact source routing obtained through LCD setup (2026-11-29)

The wind checkpoint passed SHA-256 and 144 TX/RX frame checks. Selecting physical measurement 6 as wind changed ID17[11] from 0C to 05; all other 15 restore blocks were unchanged. The operator reports the Komp/Mitt/Viesti limits 0% and 100%, consistent with ID12[15:17] = 00 64. ID27 changed from 0000 to 26FC and ID46 changed as well; no valid physical wind signal is established. ID17 is now byte-identical to the private 2.16 source. This is configuration equivalence, not proof of correct sensor operation. Do not copy this routing to an unrelated installation. Eleven of sixteen restore blocks now match the source byte-for-byte; outstanding blocks are 12, 14, 16, 65 and 66. The existing pump mode (R2 unused, R1=5) may now pass the restore validator only if ID44 remains entirely unchanged. No new relay-mode transition authorization. A separate exact isolated probe permits ID14[18] 1 -> 0 with pump threshold 25, R2 unused, R1 pump, L1 regulate, and L2 supply route unassigned. This is experimental and not added to restore validation. After that probe, obtain a fresh full backup and test the offline plan before any combined restoration. No raw private captures committed.

### L2 summer valve isolated serial-write acceptance (2026-11-29)

Operator reports 180 automated tests passed. Independently checked both 72-ID current/safety captures: record SHA-256, frame length, STX, SUM8 excluding STX, ID echo, accepted payload correspondence and target identity. Both captures' 16 restore blocks equal the journal's before state. The safety hash matches the journal. The 0x82 write and ACK have valid checksums and the write payload equals the expected ID14. All 16 expected blocks equal observed readback; exactly ID14[18] changed 01 -> 00 with L2 disabled and R1 heating pump already configured. Journal verification is readback_only, not a new power-cycle acceptance. The observed restore state differs from the original private 2.16 source in exactly 16 bytes across IDs 12 (5), 16 (1), 65 (8), 66 (2); twelve blocks already match. Next acquire a fresh full 256-ID capture of the isolated spare and inspect the offline restore preview before executing any combined restore. Keep existing write guards; no direct ID17 writes and no production writes. No private captures committed.

### Full pre-migration checkpoint (2026-11-29)

The private 2.15 pre-migration capture and original 2.16 source both passed SHA-256, frame length, SUM8, echo and payload validation (1024 TX/RX frames; 72 accepted and 184 rejected IDs each). All 16 restore blocks in the restarted spare match the L2 valve journal's observed state, confirming persistence per operator's reboot procedure. The offline GUI preview reports 13 changed known fields and 5 planned operations. Twelve restore blocks match byte-for-byte; the 16 remaining byte differences are confined to IDs 12, 16, 65 and 66. The disabled Apply button despite a valid preview is consistent with the nested QMessageBox event loop dispatching QThread.finished before capture_done has set approved_steps. Refresh action state after both capture processing and worker completion, retaining firmware/device confirmation, stale-plan checks and explicit BENCH authorization. Added deterministic regressions for both completion orderings, declined confirmation and blocked preview. No change to write authorization or production access. The combined physical migration is still pending.

### First physical 2.16 -> 2.15 configuration migration (2026-11-29)

The operator reports the GUI restoration and LCD curve check succeeded. Independently verified all three full captures (source, pre-migration, post-migration): record SHA-256, 1536 TX/RX frames, 72 accepted and 184 rejected IDs each, consistent accepted data and rejection frames. The post-migration target identity remains unchanged. All 16 restore block payloads are byte-identical to the source; exactly the 16 intended bytes changed across IDs 12 (5), 16 (1), 65 (8), 66 (2). Outside the restore set, only IDs 2, 3, 15, 36, 38 and 46 changed, consistent with clock/live state/alarm data. This establishes configuration readback equivalence for this specific 2.16 source and isolated 2.15 target after physical topology preparation, not arbitrary firmware compatibility, live functional acceptance, or power-cycle persistence. The combined restore journal was not supplied; collect it and a post-reboot full capture before final acceptance. The operator also reported absent visible progress during writes. Added phase notifications and a GUI bar for verified write steps, with explicit messages during controller settling, curve stabilization and final verification; close remains disabled while busy. No write policy or timing changed. No private captures committed.


### Cross-project temperature mapping (2026-12-02)

[ESPHome integration PR #6](https://github.com/ollavarma-create/ha-esphome-ouman-eh203/pull/6) adds decimal IDs34 and 41 as T10/T11 temperature channels using signed BE /100 and the existing 865A missing-sensor rule (sentinel regression tested; physical disconnect not separately observed for these IDs). Independent resistor-change sequence and HA publication are recorded in PARAMETER_MAP.md. ID27 requires a unique physical T6 temperature route at ID17 offset8 (L2 room) or offset9 (free temperature); reject ambiguous or non-temperature routes. Manager verifies ID17 again after an eligible ID27 read, suppressing the value when routing changes. Not atomic. Firmware number is not a hard gate for these read-only mappings; identical block lengths are not proof of semantic equivalence. No changes to guarded write/restore policy.


### 2026-12-02 — L2 target cross-project LCD comparison

[ESPHome PR #7](https://github.com/ollavarma-create/ha-esphome-ouman-eh203/pull/7): ID15 payload offset26 published 46.00 °C at 13:52:41.605; operator reports LCD L2 Menovesi, “Käyrän muk. 46C”. This confirms baseline agreement with the curve-derived LCD value. Earlier controlled experiments showed offset15 remained 46 while offset26 changed with autumn correction, parallel shift and shutdown. Thus the final corrected-target interpretation is strongly supported but not conclusively confirmed by this baseline LCD observation. Compare the corrected/final LCD target with offset26 under a nonzero correction before promoting that semantic claim. No new Manager decoder, write authorization or release change.


### 2026-12-02 — L2 corrected target verified by parallel shift

[ESPHome PR #7](https://github.com/ollavarma-create/ha-esphome-ouman-eh203/pull/7), firmware 2.15: baseline LCD curve-derived value and ID15[26] both 46 °C. With L2 parallel shift +5 °C, operator reported LCD Yhteisvaikutus (combined effect) = 51 °C, and ESPHome published ID15[26] = 51.00 °C at 14:00:45.209. This controlled change confirms ID15 zero-based payload offset26 as the corrected L2 target, unsigned °C, in the tested configuration. ID15[15] remains the base-value interpretation supported by earlier raw captures; not directly read in this test log. Manager now publishes l2_target from the existing ID15 poll. No additional read or write authorization, no release change. Regression payload reconstructed from observed values; not a new raw capture.


### 2026-12-02 — independent L1/L2 valve command diagnostics

Bench EH-203 2.15, ESPHome PR #7. ID49 (one-byte payload) changed 0 → 3 → 45 → 88 → 100 at 14:50:03.134, 14:50:35.345, 14:51:07.566, 14:51:39.778 and 14:52:12.040, while ID50 remained 0. Operator confirmed final L1 LCD 100%. Subsequently L2 was tested with 0–10 V actuator configuration: ID50 rose 29 → 72 → 100 at 14:54:21.209, 14:54:53.423 and 14:55:25.657, while ID49 remained 100. Operator confirmed L2 LCD left at 100%; both raw values remained 0x64 at 14:55:57.703/909. Independent circuit association and upper endpoint agreement established. Intermediate samples are not paired with simultaneous LCD readings; exact 1:1 intermediate scaling, L1 actuator configuration during this test and three-state behavior remain unverified. Operator noted LCD permits 74 and 76 but not 75 in L2 voltage mode; cause unknown. Rising raw values may indicate an internal ramp/estimated position, not measured physical feedback. Retain diagnostic-only handling until intermediate plateau and return to zero are verified. ID16 DHW setpoint repeatedly published 58.00 °C in same bench logs (e.g. 14:56:05.496). No writes or release changes.


### 2026-12-02 — L2 descending command and three-state negative test

With L2 configured for 0–10 V, ID50 fell 100 → 64 → 21 → 0 at 14:57:34.610, 14:58:06.888, 14:58:39.099 and 14:59:43.615; operator confirmed LCD L2 0%. ID49 stayed 100. Both endpoints and directions are established for L2 voltage mode, but simultaneous intermediate LCD/raw comparison remains pending. Operator then restored L2 three-state actuator type and exercised electrical manual control: ID50 stayed 00 at 15:00:48.040, 15:01:20.297, 15:01:52.501 and 15:02:24.793, while ID49 remained 64. No response to tested three-state manual commands; zero must not be interpreted as physical closed position. Earlier Manager captures establish actuator type at ID12 payload offset21 (L1) and ID14 offset17 (L2), codes 0 three-state, 1 0–10 V, 2 2–10 V. Proposed future monitoring: validate actuator configuration and suppress percentage entities for three-state or unknown type, never infer physical feedback. 2–10 V and L1 three-state behavior remain unverified. Keep ID49/50 diagnostic-only for now. No new code or writes. 


### 2026-12-02 — L2 2–10 V command scaling confirmed

Operator configured L2 for 2–10 V and reported that LCD percentage matched the diagnostic values, including intermediate settings. ID50 raw U8 samples: 00 (0) at 15:05:06.048, 1C (28) at 15:05:38.322, 34 (52) at 15:06:10.520, 4A (74) at 15:06:42.735, 64 (100) at 15:07:14.939. ID49 remained 100. Operator explained earlier incomplete comparisons were caused by changing settings before the next diagnostic probe. This confirms L2 2–10 V command scaling 1:1 with LCD, not actual output voltage or valve position. Together with 0–10 V endpoints and three-state negative test, supports type-conditional monitoring; codes 1 and 2 are voltage modes, code 0 must not be interpreted as percentage feedback. L1 voltage-mode intermediate comparison and explicit actuator-type confirmation remain pending. No new decoder or writes in this documentation commit.


### 2026-12-02 — L1 2–10 V descending command scaling confirmed

Bench EH-203 2.15. Following the requested L1 2–10 V manual-control test, operator reported 100 → 0 with matching LCD values. ID49 raw U8: 64 (100) at 15:10:28.199, 48 (72) at 15:11:00.409, 24 (36) at 15:11:32.614, 00 (0) at 15:12:04.889. ID50 remained 64 (100) throughout. L1 2–10 V LCD scaling and independent circuit association confirmed, including intermediate and zero values. Together with L2 tests, supports a shared U8 0–100 voltage-mode command decoder, conditional on validated actuator type (ID12 offset21 for L1, ID14 offset17 for L2). Codes 1/2 denote voltage modes; suppress percentage publication for code 0 or unknown type. L1 0–10 V explicit type confirmation and L1 three-state behavior remain pending; L2 0–10 V intermediate LCD comparison remains pending. No measured output voltage or actual valve feedback. Documentation only; no runtime behavior changed.
