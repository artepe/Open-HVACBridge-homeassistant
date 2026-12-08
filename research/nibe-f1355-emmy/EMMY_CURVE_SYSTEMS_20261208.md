# F1355-28 EMMY COM curve register comparison

Device identity from USB: F1355-28, display firmware 9445R7. The operator independently reviewed the earlier photograph and reported a curve number of 5 in the blue circle and offset +2. The USB baseline at 16:01:09.789 +02:00 returned curve 6 and offset +2 for the documented S1 IDs.

NIBE's F1355 Modbus Manager 8238 register list (pages 14 and 25) gives these IDs. Curve and offset are signed 8-bit, factor 1, with respective ranges 0–15 and −10 to +10. Supply target is signed 16-bit, factor 10 (divide raw by 10 for °C). The addresses descend as system number increases.

| System | Curve ID | USB raw | Offset ID | USB raw | Target ID | USB raw |
|---|---:|---:|---:|---:|---:|---:|
| S1 | 47007 | 6 | 47011 | 2 | 43009 | 364 |
| S2 | 47006 | 9 | 47010 | 0 | 43008 | 200 |
| S3 | 47005 | 9 | 47009 | 0 | 43007 | 200 |
| S4 | 47004 | 9 | 47008 | 0 | 43006 | 200 |

All 12 IDs returned numeric USB data. This alone does not establish that each ID is tied to a live climate system. The prior RS485 capture contains 43009 but no measured values for 47004–47011. A difference of one between a photographed display value and the USB reading does not establish a one-based USB index. Confirmation requires an observed panel change and restoration, with all four system IDs monitored.

The read-only monitor samples every five seconds, checks identity, reads up to nine IDs per request and disarms the port after every sample. Evidence lives in the matching EMMY_SAMPLES and EMMY_TX_RX files (decoded sample JSONL, traffic JSONL, and raw BIN). No USB setting write is part of this test.

## Monitoring result

Twelve samples from 16:01:09.789 through 16:02:04.638 (+02:00) showed no change in any curve or offset register. The next RV transmission attempt at 16:02:27.527 (+02:00) failed with macOS error 6 (Device not configured). The RTS deassert ioctl also failed, so disarming could not be confirmed for that final attempt. The host closed the file descriptor and sent no retry. The logger distinguishes the attempted transmission from successfully written bytes. The raw BIN was checked against the exact concatenation of the successful TX and recorded RX events.

The operator was asked to keep or restore the display curve to 5 after the interruption. The controlled change and restoration remain unverified. No USB setting write was sent.
