# NIBE F1355-28 service USB

The active read test on 2026-12-08 identified an F1355-28 with display software 9445R7. The test used the macOS CDC serial device at nominal 115200 baud with RTS and DTR asserted. Each request ended in CRLF. On exit the host lowered RTS, sent one empty CRLF line, waited for its output queue to empty and closed after a 100 ms settling interval. The test performed no retries. [NIBE service USB protocol and disarm sequence](https://github.com/tumik/nibe-service-usb/blob/a765946e674d2de81912886e28041ab9ef203855/docs/pump-interface.md#usb-bus-reset-hang-and-disarming)

| Request | Reply (CRLF omitted) | First byte | Complete line |
|---|---|---:|---:|
| `RV` | `9445, 43, 38` | 1.671 ms | 1.832 ms |
| `b` | `1, version: 9445R7, F1355-28` | 0.950 ms | 1.264 ms |
| `RI 40004 40015 40016 40071 40152 43005 43009 45001` | `23 6 -30 257 235 -1119 365 270 ` | 2.331 ms | 2.684 ms |

Times run from the start of the host write to receipt through PySerial. The JSONL records timestamped ASCII and HEX for each transmission and reply.

## Earlier RS485 sample

The USB response was captured at 15:36:02.114 and the RS485 follow-up at 13:37:18.424 on the same day, about 1 hour 59 minutes apart. Scaling uses the F1355 RS485 register map. These observations establish that the USB query returned eight integers in request order. They do not measure transport agreement at the same operating point.

| Register | Meaning | USB | RS485 |
|---|---|---:|---:|
| 40004 | BT1 outdoor | 2.3 °C | 3.3 °C |
| 40015 | BT10 brine in | 0.6 °C | 0.8 °C |
| 40016 | BT11 brine out | −3.0 °C | −6.4 °C |
| 40071 | BT25 external supply | 25.7 °C | 29.5 °C |
| 40152 | BT71 external return | 23.5 °C | 26.2 °C |
| 43005 | Degree minutes | −111.9 | −492.2 |
| 43009 | Calculated supply S1 | 36.5 °C | 35.8 °C |
| 45001 | Alarm code | 270 | 0 |

Compare code 270 against the display alarm status and a contemporaneous RS485 observation before assigning it a meaning.

## Read monitor and setting comparison

`emmy_read.py` requires macOS and PySerial. Each live sample checks the serial device for existing users, validates identity, reads the eight registers, then disarms and closes. It emits one JSON sample with raw values and stores ASCII, HEX, host timing and errors separately. A failure ends the run.

```sh
python3 emmy_read.py --port /dev/cu.usbmodem0123456789AF1 --watch 12 --interval 5
python3 emmy_read.py --port /dev/cu.usbmodem0123456789AF1 --snapshot BEFORE
python3 emmy_read.py --port /dev/cu.usbmodem0123456789AF1 --snapshot AFTER
python3 emmy_read.py --compare EMMY_BEFORE_<timestamp>.json EMMY_AFTER_<timestamp>.json
```

Record the display value and time when taking BEFORE. Make one change on the display, record that change, allow the display value to update, then take AFTER. Compare the raw register deltas and record the original setting if the trial includes restoring it through the display. Snapshots include the eight telemetry registers and two documented setting candidates, heating curve S1 (47007) and curve offset S1 (47011). The two setting candidates remain untested on service USB. The comparison command works offline.

## Wider register coverage

The local F1355 catalogue has 1,556 documented IDs with 1,045 marked R and 511 marked R/W on RS485. The access flag describes the register and does not change the read-only nature of an RI request. The equipment test covered eight IDs. A staged expansion can query explicitly selected catalogue IDs in batches of up to nine five-digit IDs per line, with one request outstanding and strict CRLF and field-count validation. RI can return zero for unknown IDs and time/date registers. The upstream implementation documents RL for distinguishing unknown IDs (ERR) and reading time/date values, with F1355 behavior still to verify. Scaling, signedness and special values need confirmation against the F1355 catalogue and paired display or RS485 observations. [RI/RL framing and limits](https://github.com/tumik/nibe-service-usb/blob/a765946e674d2de81912886e28041ab9ef203855/docs/pump-interface.md#commands-the-server-uses)

## Subsequent write field report (2026-12-08)

The S1 curve mapping was subsequently verified by a panel-driven 6 → 7 → 6 experiment: [panel trial](EMMY_CURVE_CONFIRMED_20261208.md). The operator then reported successful USB writing following a manual Terminal test. The raw write trace and restoration are pending evidence review; see [write field report and release gates](EMMY_WRITE_FIELD_REPORT_20261208.md). The committed reader remains read-only; no production write support is claimed.
