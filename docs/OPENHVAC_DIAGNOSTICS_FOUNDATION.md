# OpenHVAC diagnostic foundation: first implementation

This branch builds on the physically investigated EH-201/V native branch. It adds offline tools only; it does not change the live serial driver, HA entities or Service Pro UI. No external application code has been vendored.

## Record and inspect

In the existing EH-201/V virtual environment, record an authorized read-only bench sample:
```sh
python ouman201.py live --interval 5 --samples 120 > ouman-live.jsonl
python tools/ouman_diagnostics.py ouman-live.jsonl
```
The report uses timestamped quality-tagged values. A sensor fault marker is an observation, not an electrical diagnosis. Reported valve reversals are not confirmed mechanical movement. A deviation rule requires an explicitly verified `dhw_setpoint` point; this is absent from the current native driver and must not be inferred from ID 16. The defaults (3 K for 300 seconds, 4 valve reversals with 3 percentage-point steps within 300 seconds, maximum sample gap 30 seconds) are adjustable library investigation thresholds, not universal equipment or safety limits. Gaps and invalid quality break the observation window. No settings are changed.

```sh
python tools/ouman_profile_inspect.py list
python tools/ouman_profile_inspect.py show EH201L
python tools/ouman_profile_inspect.py decode EH201V 24 "15 7c" --byteorder big
python -m unittest discover -s tests -p 'test_ouman_diagnostic_rules.py' -v
python -m unittest discover -s tests -p 'test_ouman_reference_profiles.py' -v
```
Eight source-attributed profiles (72 points) can be inspected offline. Explicit model and byte-order assumptions are required for interpreting payloads. No unverified models are enabled. See [external catalog](UPSTREAM_HVAC_REFERENCE_CATALOG.md) and [candidate data](../research/upstream-hvac/ouman_legacy_candidate_points.json). No field tests of the new code are claimed.

## Service Pro next
Reuse the pure diagnostic engine in a bounded per-device live session buffer and show observations, evidence, data gaps, thresholds and unavailable states in a dedicated Diagnostics panel. Provide report export, timeline and drill-down into source points. Keep simulator/recorded mode clearly labeled. Test session isolation, stale data and reconnect. Do not mix independent controller sessions or automatically adjust setpoints. Subsequent milestones include scoped device discovery, SCADA, historian and multi-site management; none is implemented by this patch.

## Verification
13 new unittest cases and CI wiring are included. Review actual CI results before merging. Existing native transport, writes and HA integration behavior are unchanged. The branch must be reviewed against current main separately; it is based on the EH-201/V development branch, not main.
