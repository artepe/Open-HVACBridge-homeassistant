# Optional Genesis 12 write controller

This standalone experimental utility is separate from the read-only integration.
Manufacturer source: [Thermia Mega Genesis 12.00, ACME01UG0502](https://www.thermia.fi/media/70526/protocol_doc-00079973.pdf), printed pp. 4–6, 8, 16–17 and 26. The manual describes external Modbus, not arbitrary drive access.

## Manufacturer interfaces and functions

- TCP: display RJ45, BMS menu, default port 502.
- RTU: external MBe port on the BM board, BMS menu. Documented factory settings: 19200 baud, even parity, address 1, 8 data bits, 1 stop bit. Verify actual configuration; do not connect to the internal inverter bus or disrupt cascade communication. RTU is documented here but not implemented in the new CLI.
- FC05/15 write coil values; FC06/16 write holding registers. FC01/03 read those same spaces. The CLI implements only FC06 and FC16 for one allowlisted curve point, not coils or arbitrary registers.
- Main heating curve points occupy zero-based holding addresses 6–12 (40007–40013 in reference notation), warmest outdoor coordinate first. Corresponding outdoor coordinates are FC04/20–26. Scale 100: e.g. 35.00 C is raw 3500. Do not mix the reference notation with wire addresses.

## Commissioning procedure (additional project safeguards, not manufacturer temperature limits)

Stop other pollers, obtain site authorization, verify system design and record all current settings. Use a local connection only; never expose TCP 502 publicly. Verify the outdoor coordinate, actual supply temperature, heating curve and site-approved safe limits at the display.

Preview with a documentation-only IP and illustrative values (replace all values with approved site-specific ones):

    python3 tools/thermia_curve_write.py 192.0.2.10 --point 4 --expect 40 --value 39.5 --site-min 30 --site-max 50 --audit /tmp/thermia-write.jsonl

Preview is read-only. For approved commissioning only, add --apply and type APPLY when prompted. Select --method 16 to use the documented multiple-register function for a single point instead of default FC06. The utility requires the exact field-observed firmware pair 12.1.10 / 12.1.5 (read validation only), expected current value, coordinate order, curve monotonicity and a maximum 1 C adjustment. The 0–80 C encoding envelope is a project constraint, NOT a manufacturer's operating or safe site limit. The site limits are mandatory and must be established separately. Existing curve values can exceed the applied maximum due to clipping; the program does not change those limits. The proposed value must lie within the intersection of operator-approved limits and live FC03/3–4 limits. The firmware, curve, coordinates and controller limits are rechecked after approval.

Readback checks the complete curve. If an acknowledgement or readback fails, stop and inspect the local display; do not automatically retry with the alternative function. A write might already have succeeded. Audit records include the previous raw curve; keep locally. Reversal is a separate approved operation using the verified current value as the expected value. No automatic rollback or bulk changes. The compare-before-write check is not atomic; do not use with other active writers.

Excluded: alarm reset, operating mode, heat/hot-water enable, HGW, brine protections, pump commands, compressor limits and external sensor overrides. No automatic or AI-driven writes. Do not activate unconnected HGW. Existing monitoring remains read-only. No physical write has been verified by this project. Offline tests cover both function encodings, changed limits, wrong firmware, readback and uncertain outcomes. The Genesis 9.01 field session is not an approved write profile. Use --unit to specify the actual BMS address; the writer uses bounded reply deadlines and logs interrupted writes as uncertain.

## Independent implementation evidence

The existing [pythermiagenesis](https://github.com/CJNE/pythermiagenesis) library includes [examplewrite.py](https://github.com/CJNE/pythermiagenesis/blob/main/examplewrite.py), which demonstrates a comfort-wheel write. This corroborates the existence of the Modbus write interface, not physical verification on our Mega S. The existing OpenLVI native Thermia alpha in PR #45 remains read-only. Do not expose write entities before supervised on-device write, complete readback, panel confirmation, restoration and reconnect validation. Preserve the existing firmware gate; do not extend it to Genesis 9.01 by assumption.
