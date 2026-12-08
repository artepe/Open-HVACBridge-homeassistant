# OpenHVAC Service Tool

The offline tool accepts a local F1355 register database JSON and an EMMY snapshot JSON. Run these commands from this directory.

```sh
python3 nibe_service_tool.py report NIBE_REGISTER_DATABASE.json SNAPSHOT.json --html report.html
python3 nibe_service_tool.py compare BEFORE.json AFTER.json
python3 nibe_service_tool.py alarm-observations SAMPLES.jsonl
python3 -m unittest discover -v
```

The catalogue has a top-level `registers` list. Each entry supplies `address`, `name`, `data_type` (such as `s16`), `unit`, `scale_divisor` and `usb_read_status`. Snapshots carry a `values` object of register ID strings to raw integers and optional `time`, `identity` and `version` fields. Comparison requires matching identity and version. The alarm command extracts time and raw 45001 readings from newline-delimited snapshots, retaining zero as observed. The output represents sampled register readings. It cannot establish a full alarm event history.

The existing v2 simulator serves a loopback JSON endpoint for Home Assistant REST evaluation. This example requires Home Assistant to reach the simulator within the same network namespace. The endpoint exposes synthetic values.

```yaml
rest:
  - resource: http://127.0.0.1:8765/api/v1/snapshot
    sensor:
      - name: "OpenHVAC simulated outdoor temperature"
        value_template: "{{ value_json['values']['40004']['value'] }}"
        availability: "{{ value_json.get('source') == 'simulator' }}"
        device_class: temperature
        unit_of_measurement: "°C"
```

The physical mode remains the separate one-shot identity command. The offline tool has no serial or settings-write entry point.
