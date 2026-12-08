# F1355-28 EMMY COM USB setting-write field report

The 8 December 2026 capture identifies NIBE F1355-28 display firmware 9445R7 via `b`. The `RV` reply is `9445, 43, 38`. The two independent sessions in the [redacted wire transcript](write-trace-redacted.txt) verify writes to heating curve register 47007.

| Session | Initial RI | WI target | Acknowledgement | Subsequent RI |
| --- | --- | --- | --- | --- |
| 1 | A | B | `1\r\n` | B |
| 2 | B | A | `1\r\n` | A |

A denotes the original setting and B the temporary setting. The two original files each contain 17 records. All 34 Python bytes representations match their hexadecimal fields byte for byte. The verification counts the TX records as transmissions and excludes TX_ATTEMPT records from those counts. The device accepted both requests and returned the original value in the final RI reply. The earlier panel-driven test was separate. These wire logs show the last blank CRLF transmission in each session. They contain no independent indication of display state, successful disarm or persistence across a restart.

## Protocol scope

Requests and replies are ASCII with CRLF. RI replies here carry a trailing space before CRLF. WI replies here are an integer acknowledgement. The command shape in the trace is `WI 47007 <value>`. A missing or malformed reply leaves the result uncertain. This trial covers one register and two values on one model and firmware.

USB descriptors identify VID:PID `03EB:6119`, CDC ACM control and data interfaces, bulk OUT `0x01`, bulk IN `0x82` and interrupt IN `0x83`. This interface is distinct from the USB-stick menus and from RS485 MODBUS 40. An RI zero can be ambiguous. The RV auxiliary fields have no verified board mapping.

The service tooling uses offline capture analysis and a separate one-shot hardware identity mode. There is no hardware setting-write endpoint. A firmware or memory export operation has not been established in the manufacturer's F1355 documentation or the upstream reference. [Upstream EMMY COM protocol notes](https://github.com/tumik/nibe-service-usb/blob/a765946e674d2de81912886e28041ab9ef203855/docs/pump-interface.md)
