"""Read-only diagnostic observations from timestamped, quality-tagged HVAC samples.

No device I/O, setpoint writes, or safety decisions are performed here.
Thresholds are engineering defaults for investigation, not regulatory limits.
"""
from __future__ import annotations

from datetime import datetime
from math import isfinite


def _number(point):
    if not isinstance(point, dict) or point.get("quality") != "verified_route":
        return None
    value = point.get("value")
    if type(value) not in (int, float) or not isfinite(value):
        return None
    return value


def _stamp(value):
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is None or dt.utcoffset() is None:
        raise ValueError("Sample timestamp must have a timezone")
    return dt


def analyze(samples, *, max_gap_s=30, deviation_c=3, deviation_s=300,
            valve_step_pct=3, reversal_count=4, valve_window_s=300):
    """Analyze the latest contiguous window; preserve unknown and unavailable states.

    Expected records are ouman201.py live JSONL objects. Optional setpoint
    must use the explicit dhw_setpoint key and verified_route quality.
    Never infer a setpoint from the unverified ID 16 block.
    """
    for value in (max_gap_s, deviation_c, deviation_s, valve_step_pct, valve_window_s):
        if type(value) not in (int, float) or not isfinite(value) or value <= 0:
            raise ValueError("Thresholds must be finite and positive")
    if type(reversal_count) is not int or reversal_count < 2:
        raise ValueError("At least two reversals required")
    if valve_step_pct > 100:
        raise ValueError("Valve step must not exceed 100 percent")

    latest = None
    segment = []
    gaps = 0
    count = 0
    for sample in samples:
        stamp = _stamp(sample["time"])
        if latest is not None:
            elapsed = (stamp - latest).total_seconds()
            if elapsed <= 0:
                raise ValueError("Samples must be in strictly increasing time order")
            if elapsed > max_gap_s:
                segment.clear()
                gaps += 1
        latest = stamp
        count += 1
        if sample.get("available") is not True:
            segment.clear()
            gaps += 1
            continue
        points = sample.get("points")
        if not isinstance(points, dict):
            raise ValueError("Available sample requires a points mapping")
        segment.append((stamp, points))

    result = {
        "schema_version": 1,
        "mode": "read_only_observation",
        "samples": count,
        "latest_sample": latest.isoformat() if latest else None,
        "gap_events": gaps,
        "latest_segment_samples": len(segment),
        "findings": [],
        "checks": {"sensor_fault": "unavailable", "dhw_deviation": "unavailable",
                   "reported_valve_oscillation": "unavailable"},
    }
    if not segment:
        return result

    findings, checks = result["findings"], result["checks"]
    end, current = segment[-1]
    sensor_keys = ("dhw_supply", "dhw_return", "measurement_9", "measurement_10", "measurement_11")
    measured = [current[k] for k in sensor_keys if isinstance(current.get(k), dict)]
    if measured:
        checks["sensor_fault"] = ("no_marker_observed" if any(
            p.get("quality") == "verified_route" for p in measured) else "unavailable")
    for key, point in current.items():
        if isinstance(point, dict) and point.get("quality") == "sensor_fault_marker":
            checks["sensor_fault"] = "observed"
            findings.append({"rule": "sensor_fault_marker", "point": key,
                             "severity": "investigate", "raw": point.get("raw")})

    # Only the newest uninterrupted deviation of one sign can qualify.
    # A missing/invalid sample, threshold crossing or sign change ends it.
    start = None
    direction = None
    for stamp, points in reversed(segment):
        actual = _number(points.get("dhw_supply"))
        target = _number(points.get("dhw_setpoint"))
        if actual is None or target is None:
            break
        if start is None:
            checks["dhw_deviation"] = "insufficient_duration"
        delta = actual - target
        if abs(delta) < deviation_c:
            if start is None:
                checks["dhw_deviation"] = "within_threshold"
            break
        sign = 1 if delta > 0 else -1
        if direction is not None and sign != direction:
            break
        direction, start = sign, stamp
    if start is not None:
        duration = (end - start).total_seconds()
        if duration >= deviation_s:
            checks["dhw_deviation"] = "observed"
            findings.append({"rule": "sustained_dhw_deviation",
                             "severity": "investigate",
                             "direction": "above" if direction > 0 else "below",
                             "duration_s": duration, "threshold_c": deviation_c})

    # Evaluate only the latest continuous valid valve samples in the
    # configured time window. A reversal is a reported movement, not
    # proof of mechanical movement or a faulty valve.
    valve = []
    for stamp, points in reversed(segment):
        if (end - stamp).total_seconds() > valve_window_s:
            break
        position = _number(points.get("dhw_valve_position"))
        if position is None or not 0 <= position <= 100:
            break
        valve.append(position)
    if len(valve) >= 3:
        checks["reported_valve_oscillation"] = "below_threshold"
        values = list(reversed(valve))
        anchor = values[0]
        last_direction = None
        reversals = 0
        for position in values[1:]:
            delta = position - anchor
            if abs(delta) < valve_step_pct:
                continue
            sign = 1 if delta > 0 else -1
            reversals += int(last_direction is not None and sign != last_direction)
            last_direction = sign
            anchor = position
        if reversals >= reversal_count:
            checks["reported_valve_oscillation"] = "observed"
            findings.append({"rule": "reported_valve_oscillation",
                             "severity": "investigate", "reversals": reversals,
                             "window_s": valve_window_s, "step_pct": valve_step_pct})
    return result
