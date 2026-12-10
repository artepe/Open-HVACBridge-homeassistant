"""Offline regression tests for advisory diagnostics (no controller access)."""
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components" / "openlvi"))
from ouman_native.diagnostic_rules import analyze


def point(value, quality="verified_route"):
    return {"value": value, "quality": quality}


def sample(seconds, actual=55, target=None, valve=30, available=True):
    points = {"dhw_supply": point(actual), "dhw_valve_position": point(valve)}
    if target is not None:
        points["dhw_setpoint"] = point(target)
    return {"time": (datetime(2026, 12, 10, tzinfo=timezone.utc)
                     + timedelta(seconds=seconds)).isoformat(),
            "available": available, "points": points}


class AdvisoryDiagnosticsTests(unittest.TestCase):
    def test_missing_setpoint_never_inferred(self):
        report = analyze([sample(t) for t in range(0, 301, 10)])
        self.assertEqual(report["checks"]["dhw_deviation"], "unavailable")
        self.assertEqual(report["findings"], [])

    def test_sustained_deviation(self):
        report = analyze([sample(t, actual=60, target=55) for t in range(0, 301, 10)])
        finding = report["findings"][0]
        self.assertEqual(finding["rule"], "sustained_dhw_deviation")
        self.assertEqual(finding["duration_s"], 300)
        self.assertEqual(finding["direction"], "above")

    def test_gap_resets_deviation(self):
        records = [sample(t, 60, 55) for t in range(0, 301, 10)]
        records.append(sample(400, 60, 55))
        report = analyze(records)
        self.assertEqual(report["gap_events"], 1)
        self.assertEqual(report["findings"], [])

    def test_unavailable_resets_window(self):
        records = [sample(0), sample(10, available=False)]
        self.assertEqual(analyze(records)["checks"]["sensor_fault"], "unavailable")

    def test_sensor_marker(self):
        record = sample(0)
        record["points"]["dhw_supply"] = {"quality": "sensor_fault_marker",
                                            "value": None, "raw": "86 5A"}
        self.assertEqual(analyze([record])["findings"][0]["rule"], "sensor_fault_marker")

    def test_valve_oscillation(self):
        records = [sample(i * 10, valve=p) for i, p in enumerate([20, 40, 20, 40, 20, 40])]
        self.assertEqual(analyze(records)["findings"][0]["rule"], "reported_valve_oscillation")
        records[3]["points"]["dhw_valve_position"] = point(40, "invalid_payload")
        self.assertEqual(analyze(records)["findings"], [])

    def test_unverified_setpoint_not_used(self):
        records = [sample(t, 60, 55) for t in range(0, 301, 10)]
        records[-1]["points"]["dhw_setpoint"]["quality"] = "candidate"
        self.assertEqual(analyze(records)["checks"]["dhw_deviation"], "unavailable")

    def test_bad_order_and_thresholds(self):
        with self.assertRaises(ValueError):
            analyze([sample(10), sample(0)])
        with self.assertRaises(ValueError):
            analyze([], max_gap_s=0)

    def test_missing_valve_and_invalid_number(self):
        records = [sample(i * 10, valve=p) for i, p in enumerate([20, 40, float("nan")])]
        self.assertEqual(analyze(records)["checks"]["reported_valve_oscillation"], "unavailable")


if __name__ == "__main__":
    unittest.main()
