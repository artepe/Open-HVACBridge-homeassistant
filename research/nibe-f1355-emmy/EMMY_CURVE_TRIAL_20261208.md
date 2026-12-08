# F1355-28 heating curve trial

On 2026-12-08 at 15:48:17 +02:00 the unit identified itself as F1355-28, firmware 9445R7. The operator reported menu 1.9.1.1 showing curve 5, offset +2 and a target of 38 °C at outdoor 0 °C. USB returned the following values in a single RI response.

| Register | Raw | Interpretation |
|---|---:|---|
| 47007 | 6 | Heat Curve S1 |
| 47011 | 2 | Heat Offset S1 |
| 43009 | 363 | Calculated supply target 36.3 °C |
| 40004 | 21 | Outdoor temperature 2.1 °C |
| 45001 | 270 | Alarm register raw value |

The USB curve differs from the reported display value, so the trial stopped at BEFORE. No settings were changed and no write command was sent. The USB calculated target is for the current operating point. The display value reported for outdoor 0 °C is a curve reference point.

NIBE's F1355 Modbus Manager register list for 8238, page 25, lists 47007 as Heat Curve S1, R/W, signed 8-bit, factor 1, range 0–15. This establishes access in the documented Modbus register map. EMMY COM write support for this register on 9445R7 remains unverified. The upstream WI protocol expects a CRLF-terminated numeric acknowledgement of 1 after successful register writes. The upstream implementation's write allowlist omits 47007. [Upstream transport documentation](https://github.com/tumik/nibe-service-usb/blob/a765946e674d2de81912886e28041ab9ef203855/docs/pump-interface.md#write-commands)

Local evidence consists of the BEFORE snapshot EMMY_BEFORE_20261208_154817_582640.json and the matching EMMY_TX_RX_20261208_154817_582640.jsonl and .bin files. JSONL events index the binary stream by offset and length.
