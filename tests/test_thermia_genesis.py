"""Offline regression tests for the standalone read-only Thermia module."""
import struct
import sys
import time
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "modules" / "thermia-genesis"))
from thermia_driver import ThermiaDriver
from thermia_quality import validate, current_view
from thermia_mqtt import discovery_messages


class FakeSocket:
    def __init__(self, value):
        self.value = value
        self.response = b""

    def settimeout(self, timeout):
        pass

    def sendall(self, request):
        transaction, protocol, length, unit, fc, address, count = struct.unpack(">HHHBBHH", request)
        body = bytes([fc, 2]) + struct.pack(">H", self.value)
        self.response = struct.pack(">HHHB", transaction, 0, len(body) + 1, unit) + body

    def recv(self, size):
        data, self.response = self.response[:size], self.response[size:]
        return data


class ThermiaTests(unittest.TestCase):
    def setUp(self):
        self.driver = ThermiaDriver("192.0.2.107")

    def test_signed_scaled_temperature(self):
        row = next(r for r in self.driver.profile["registers"] if r["key"] == "brine_out")
        result, error = self.driver._read(FakeSocket(65536 - 124), [row])
        self.assertIsNone(error)
        self.assertEqual(result["brine_out"]["value"], -1.24)

    def test_write_rejected(self):
        with self.assertRaises(ValueError):
            self.driver._read(FakeSocket(0), [{"fc": 6, "address": 0}])

    def test_quality_keeps_raw(self):
        readings = {k: {"value": v, "raw": int(v * 100)} for k, v in
                    {"dhw_top": 200, "return": 0, "rpm": 4499, "supply": 32, "brine_out": -1.24}.items()}
        validate(readings)
        self.assertIsNone(readings["dhw_top"]["value"])
        self.assertEqual(readings["dhw_top"]["raw"], 20000)
        self.assertEqual(readings["dhw_top"]["decoded_value"], 200)
        self.assertEqual(readings["return"]["quality"], "suspect")
        self.assertEqual(readings["brine_out"]["value"], -1.24)

    def test_zero_return_when_stopped(self):
        readings = {"return": {"value": 0, "raw": 0}, "rpm": {"value": 0, "raw": 0}}
        self.assertEqual(validate(readings)["return"]["value"], 0)

    def test_stale_data_not_live(self):
        now = datetime.now(timezone.utc)
        snap = {"time": (now - timedelta(seconds=46)).isoformat(), "online": True,
                "registers": {"rpm": {"value": 4499}}, "derived": {}}
        view = current_view(snap, now=now)
        self.assertTrue(view["stale"])
        self.assertFalse(view["online"])
        self.assertEqual(view["registers"], {})
        self.assertEqual(snap["registers"]["rpm"]["value"], 4499)

    def test_connection_failure(self):
        with patch("thermia_driver.socket.create_connection", side_effect=TimeoutError("timeout")):
            result = self.driver.snapshot({"rpm"})
        self.assertFalse(result["online"])
        self.assertEqual(result["registers"], {})

    def test_mqtt_availability_and_expiry(self):
        config = next(iter(discovery_messages(self.driver, {"dhw_top"})))[1]
        self.assertEqual(config["expire_after"], 45)
        self.assertIn("is not none", config["availability"][1]["value_template"])


if __name__ == "__main__":
    unittest.main()
