# F1355-28 S1 heating curve verified by panel change

On 2026-12-08, the F1355-28 (9445R7) accepted a panel change from curve 6 to 7, followed by restoration to 6. The operator confirmed both actions. A new USB read succeeded after the earlier serial interruption. The reason for that interruption remains unverified.

| Phase | Local timestamp (+02:00) | Panel curve | USB RI 47007 | USB RI 47011 | USB RI 43009 |
|---|---|---:|---:|---:|---:|
| Last sample before change | 16:04:42.527 | 6 | 6 | +2 | 366 |
| First changed sample | 16:04:47.530 | 7 | 7 | +2 | 366 |
| First restored sample | 16:05:12.524 | 6 | 6 | +2 | 369 |

S2–S4 curve IDs 47006, 47005 and 47004 held at 9. Their offset IDs held at 0. The S1 target register is a calculated value that varied during the trial, with a raw range of 366–369 across these phases. Divide raw target values by 10 for °C. Its behavior is separate from the direct curve setting readback.

The control experiment verifies that EMMY COM RI 47007 reflects the S1 panel curve directly for the tested settings 6 and 7 (scale 1, index offset 0). It agrees with the manufacturer's F1355 Modbus register map for this setting. The earlier photo labelled 5 was not captured with a matching USB sample. This trial leaves the earlier discrepancy unexplained and makes no claim about the full USB register map or WI support.

Local evidence uses suffix 20261208_160357_207987 and includes decoded sample JSONL, timestamped TX/RX JSONL with ASCII and HEX, a binary stream, and separate BEFORE, AFTER and RESTORED snapshots. All USB commands used read-only requests plus the empty CRLF line for RTS disarming. Setting changes were performed at the panel.
