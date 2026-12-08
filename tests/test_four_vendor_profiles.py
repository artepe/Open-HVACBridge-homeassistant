"""Regression checks for candidate register profiles; no hardware I/O."""
import importlib.util
from pathlib import Path
import sys
import unittest

path = Path(__file__).resolve().parents[1] / "custom_components/openlvi/profiles.py"
spec = importlib.util.spec_from_file_location("four_vendor_profiles_under_test", path)
profiles = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = profiles
spec.loader.exec_module(profiles)


class CandidateProfileTests(unittest.TestCase):
    def get(self, model, firmware, app):
        points = profiles.profile_for(model, firmware, "", app)
        self.assertTrue(points)
        self.assertEqual(len({p.key for p in points}), len(points))
        for point in points:
            self.assertFalse(point.writable)
            with self.assertRaises(ValueError):
                profiles.encode(0, point)
        return {p.key: p for p in points}

    def test_dimplex_family(self):
        for family, status in (("H", 14), ("J", 43), ("L", 103), ("M", 103)):
            points = self.get("WPM / NWPM", family, "NWPM-CLASSIC")
            self.assertEqual(points["status_code"].address - 1, status)
            self.assertAlmostEqual(profiles.decode([65526], points["outdoor_temperature"]), -1.0)

    def test_swegon_areas(self):
        points = self.get("CASA Smart", "example", "SMART-1.2")
        self.assertEqual(points["operation_mode"].area, "holding")
        self.assertEqual(points["outdoor_temp"].area, "input")
        self.assertEqual(points["outdoor_temp"].address, 6201)

    def test_volcano_zero_and_sentinel(self):
        points = self.get("HMI VOLCANO EC", "example", "VOLCANO-EC-ZERO-BASED")
        room = points["room_temperature"]
        self.assertEqual(room.address - 1, 0)
        self.assertIsNone(profiles.decode([0x8000], room))
        self.assertAlmostEqual(profiles.decode([1850], room), 18.5)

    def test_lampoassa_raw(self):
        for model in ("VSi ÄssäControl", "VMi ÄssäControl"):
            points = self.get(model, "example", "PCO5PLUS-VERIFIED-OFFSETS")
            self.assertEqual(points["room_target_raw"].address - 1, 5203)
            self.assertIsNone(points["room_target_raw"].unit)

    def test_requires_explicit_map(self):
        for model in ("WPM / NWPM", "CASA Smart", "HMI VOLCANO EC",
                      "VSi ÄssäControl", "VMi ÄssäControl"):
            with self.assertRaises(ValueError):
                profiles.profile_for(model, "L23", "", "")


if __name__ == "__main__":
    unittest.main()
