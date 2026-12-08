"""Offline fixture tests; no controller connections."""
import importlib.util
from pathlib import Path
import unittest

root = Path(__file__).resolve().parents[1] / "custom_components" / "openlvi"
def load(name):
    spec = importlib.util.spec_from_file_location(name, root / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

p = load("heatpump_profiles")
c = load("heatpump_connections")

class HeatpumpTests(unittest.TestCase):
    def test_nibe_field_values(self):
        data = p.nibe_decode(b"23 6 -30 257 235 -1119 365 270 6 \r\n")
        self.assertEqual(data["brine_out"], -3.0)
        self.assertEqual(data["l1_supply"], 25.7)
        self.assertEqual(data["alarm_code"], 270)
        self.assertEqual(data["s1_curve"], 6)
        self.assertEqual(p.heatpump_metrics(data)["brine_delta_t"], 3.6)
        self.assertNotIn("controller_alarm_active", p.heatpump_metrics(data))

    def test_nibe_rejects_bad_frames(self):
        for frame in (b"ERR\r\n", b"1 2\r\n", b"1 2 3 4 5 6 7 8 9\n",
                      b"1 2 3 4 5 6 7 8 9 10\r\n"):
            with self.assertRaises(ValueError):
                p.nibe_decode(frame)

    def test_sentinel_is_missing(self):
        self.assertNotIn("outdoor", p.nibe_decode(b"-32768 6 -30 257 235 -1119 365 0 6\r\n"))

    def test_thermia_signed_and_bounds(self):
        row = next(r for r in p.THERMIA_POINTS if r[0] == "brine_out")
        self.assertEqual(p.thermia_decode(row, 65536 - 124), -1.24)
        self.assertIsNone(p.thermia_decode(row, 32768))
        row = next(r for r in p.THERMIA_POINTS if r[0] == "brine_pump")
        self.assertIsNone(p.thermia_decode(row, 10001))

    def test_alarm_unknown_vs_false(self):
        self.assertNotIn("controller_alarm_active", p.heatpump_metrics({"alarm_a": 0}))
        self.assertIs(p.heatpump_metrics(dict(alarm_a=0, alarm_b=0, alarm_c=0))["controller_alarm_active"], False)
        self.assertIs(p.heatpump_metrics(dict(alarm_a=0, alarm_b=1, alarm_c=0))["controller_alarm_active"], True)

    def test_no_cop_from_temperatures(self):
        self.assertEqual(p.heatpump_metrics(dict(condenser_out=35, condenser_in=30)), {"condenser_delta_t": 5})

    def test_duplicate_tcp(self):
        self.assertEqual(c.connection_key(dict(transport="modbus_tcp", host="PUMP", port=502, unit_id=1)),
                         c.connection_key(dict(transport="thermia_genesis_tcp", host="pump", port=502, unit_id=1)))
