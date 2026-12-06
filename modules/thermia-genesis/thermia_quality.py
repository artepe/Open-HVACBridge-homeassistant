"""Conservative gateway checks; these are not manufacturer sentinel definitions."""
from datetime import datetime, timezone
from math import isfinite


def validate(registers):
    """Preserve raw and decoded values while suppressing unusable readings."""
    def value(key):
        return registers.get(key, {}).get("value")

    running = (value("rpm") or 0) > 0
    warm_supply = (value("supply") or 0) > 20
    top_alarm = value("dhw_top_alarm") == 1
    for key, reading in registers.items():
        v = reading["value"]
        reason = None
        if not isinstance(v, (int, float)) or not isfinite(v):
            reason = "non_finite"
        elif key in ("dhw_top", "dhw_bottom", "dhw_weighted") and not 0 <= v <= 100:
            reason = "outside_gateway_plausibility_range"
        elif key == "dhw_top" and top_alarm:
            reason = "sensor_alarm_active"
        elif key == "return" and v == 0 and running and warm_supply:
            reason = "zero_return_while_supply_warm_and_compressor_running"
        reading["quality"] = "suspect" if reason and reason.startswith("zero_return") else "invalid" if reason else "ok"
        if reason:
            reading["decoded_value"] = v
            reading["value"] = None
            reading["quality_reason"] = reason
    return registers


def current_view(snapshot, max_age=45, now=None):
    """Never expose an expired reading as live; preserve history unchanged."""
    now = now or datetime.now(timezone.utc)
    age = (now - datetime.fromisoformat(snapshot["time"])).total_seconds()
    if 0 <= age <= max_age:
        return {**snapshot, "stale": False}
    return {**snapshot, "online": False, "stale": True, "registers": {},
            "derived": {}, "error": "Measurement snapshot expired"}
