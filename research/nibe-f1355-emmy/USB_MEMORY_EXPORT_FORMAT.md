# F1355 USB memory exports

The F1355-28 display's USB memory export provides three ASCII formats with CRLF framing. STORE.SET begins with `[NIBS;YYYYMMDD]` and DOCKING.SET begins with `[NIBD;YYYYMMDD]`. Each row starts with a five-digit identifier followed by decimal integer fields. Some STORE rows have more than two fields. Preserve their order and retain unknown IDs. A match with an RS485 catalogue address identifies a candidate, and the USB readback corroborates the first field for the S1 heat curve. The meaning of the second field can vary or remains unverified.

The measurement log defines per-column scales in a `Divisors` line and then gives column names with register IDs in parentheses. Use column position because IDs can repeat, and quarantine malformed data lines. Display version 9445 and revision 7 were observed via this export, in agreement with the EMMY COM identity. See the [register observations](usb-export-registers.json) and the [wire-verified write report](EMMY_WRITE_FIELD_REPORT_20261208.md).

The new decoder operates on files and has no device I/O. Tests use synthetic IDs, timestamps and payloads. The observed export formats account for settings, configuration and measurements. No firmware package was identified in the readable source files.
