"""Run with python -m unittest discover -s tests -p test_ouman_catalog_offline.py."""
import importlib.util
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("ouman_decode", ROOT / "tools/ouman_decode.py")
decoder = importlib.util.module_from_spec(spec)
spec.loader.exec_module(decoder)

class CatalogTests(unittest.TestCase):
    def test_alarm_example(self):
        for raw, active, unacked in ((39, True, True), (37, True, False), (36, False, False)):
            data = decoder.decode_alarm(raw)
            self.assertEqual((data["active"], data["unacknowledged"], data["priority_raw"], data["group_bits_raw"]), (active, unacked, 1, 1))

    def test_weekly(self):
        words = [127, 18, 30, 2] + [0] * 116
        data = decoder.decode_weekly(words)
        self.assertEqual(len(data[0]["days"]), 7)
        self.assertEqual(data[0]["state_raw"], 2)
        with self.assertRaises(ValueError):
            decoder.decode_weekly([128, 18, 30, 2] + [0] * 116)

    def test_profiles(self):
        expected = {"flex_ui8": 37, "flex_ao8": 44, "flex_do4_r": 24, "flex_do4_trs": 24}
        for name, count in expected.items():
            data = json.loads((ROOT / "examples/ouman_profiles" / (name + ".json")).read_text())
            points = data["registers"]
            self.assertEqual(len(points), count)
            self.assertEqual(len({p["key"] for p in points}), count)
            addresses = set()
            for p in points:
                self.assertFalse(p["writable"])
                self.assertEqual(p["area"], "holding")
                for address in range(p["address"], p["address"] + (2 if p["kind"].endswith("32") else 1)):
                    self.assertNotIn(address, addresses)
                    addresses.add(address)
            self.assertFalse({2203, 2204} & addresses)
