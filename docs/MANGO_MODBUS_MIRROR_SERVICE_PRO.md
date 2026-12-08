# Mango R290 diagnostics via OpenHVAC Modbus Mirror

OpenHVAC Service Pro on macOS reads the read-only `GET /snapshot` endpoint from OpenHVAC Modbus Mirror v0.2.0 on HAOS. Select **Mango R290** and **Modbus Mirror HTTP**, then enter the endpoint for your installation. Service Pro requests the entire JSON snapshot every five seconds. The source is the HA state mirror and its entity report times.

## Physical verification on 8 December 2026

A Mac reached the physical HAOS endpoint over HTTP and received HTTP 200. The packaged Service Pro Python runtime then ingested three complete snapshots of 124 points each. The two measured polling intervals were 5.012 and 5.001 seconds. Service Pro accepted 36, 35, and 35 points respectively. The availability count can change as HA report timestamps age. Calculated suction superheat was 0.3 K during these three samples. Water-side power was withheld because the source temperature timestamps exceeded the allowable input skew. A separate calculation test with time-aligned input verified the water-power formula.

This verifies the HTTP path from HAOS to Service Pro. The upstream snapshot reported `hardware_verified: false`, so the HTTP test establishes connectivity and data ingestion for the HA mirror.

## Quality and diagnostics

- The register view shows all points, including duplicate register aliases, with function code, address, raw word, HA observation, source quality, and source report timestamp. Session trends can plot each point and each calculated result. Rejected samples leave gaps.
- The client requires a fresh upstream snapshot, checks its timestamp against a 20-second limit, and caps accepted HA point age at 300 seconds. A timestamp more than ten seconds in the future also fails validation. An unchanged value carries either the same report timestamp or a newer report with the same value. Repeated polls never advance the source timestamp.
- `0x8044` appeared in observed fan, power and other signals. `0x8042` was reconstructed from two signed temperature observations of −3270.2 °C, using the configured 0.1 °C scale. In the three integration snapshots, Service Pro flagged 24 and 2 points respectively. The mirror can omit the raw word when a state is stale. Service Pro then identifies exact matches from the preserved HA observation, matching units and the configured scale and offset. Both words are treated as sentinel candidates and are excluded from calculations. Their device-specific meaning remains unverified.
- Water-side power is a water estimate: flow in L/h × (supply − return) in K × 4.18 / 3600. The sign follows the temperature difference. The view also calculates suction superheat from suction and evaporating temperatures, compares it with controller superheat, displays pressure and saturation-temperature differences, and compares actual and target speed for the compressor and both fans. Each calculation requires approved inputs with matching units and no more than 30 seconds between report timestamps.
