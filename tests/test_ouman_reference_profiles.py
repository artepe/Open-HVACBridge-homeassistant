import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "custom_components" / "openlvi"))
from ouman_native.reference_profiles import load_catalog, inspect_payload

CATALOG = ROOT / "research/upstream-hvac/ouman_legacy_candidate_points.json"


class ReferenceProfileTests(unittest.TestCase):
    def setUp(self):
        self.models = load_catalog(CATALOG)

    def test_counts_and_model_specific_meanings(self):
        self.assertEqual(len(self.models), 8)
        self.assertEqual(sum(len(p["points"]) for p in self.models.values()), 72)
        a = inspect_payload(self.models, "EH202G", 24, b"\x15\x7c", byteorder="big")
        b = inspect_payload(self.models, "EH201V", 24, b"\x15\x7c", byteorder="big")
        self.assertNotEqual(a["point"], b["point"])
        self.assertEqual(b["value"], 55)
        self.assertEqual(b["quality"], "external_reference_only")
        self.assertFalse(b["runtime_enabled"])

    def test_signed_and_ambiguous_values(self):
        decode = lambda data: inspect_payload(self.models, "EH201V", 24, data, byteorder="big")
        self.assertEqual(decode(bytes.fromhex("ff9c"))["value"], -1)
        self.assertIsNone(decode(bytes.fromhex("865a"))["value"])
        self.assertIsNone(decode(bytes.fromhex("0000"))["value"])

    def test_invalid_length_model_id(self):
        for model, address, raw in (("bad", 24, b"aa"), ("EH201V", 255, b"aa"), ("EH201V", 24, b"a")):
            with self.assertRaises(ValueError):
                inspect_payload(self.models, model, address, raw, byteorder="big")

    def test_reject_runtime_enabled_and_duplicate_id(self):
        for invalid in ("enabled", "duplicate"):
            data = json.loads(CATALOG.read_text())
            if invalid == "enabled":
                data["profiles"][0]["runtime_enabled"] = True
            else:
                data["profiles"][0]["points"][1]["id"] = data["profiles"][0]["points"][0]["id"]
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "catalog.json"
                path.write_text(json.dumps(data))
                with self.assertRaises(ValueError):
                    load_catalog(path)


if __name__ == "__main__":
    unittest.main()
