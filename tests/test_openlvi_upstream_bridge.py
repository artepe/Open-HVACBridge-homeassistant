"""Offline tests for external-HA bridge and upstream Samsung decoder."""
import importlib
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import AsyncMock, patch

ROOT = Path(__file__).resolve().parents[1] / "custom_components" / "openlvi"
pkg = types.ModuleType("_openlvi_upstream_test")
pkg.__path__ = [str(ROOT)]
sys.modules[pkg.__name__] = pkg
bridge = importlib.import_module(pkg.__name__ + ".entity_bridge")
samsung = importlib.import_module(pkg.__name__ + ".samsung_readonly")
now = datetime(2026, 12, 8, tzinfo=timezone.utc)

def state(value, unit=None, age=0):
    return types.SimpleNamespace(state=str(value), attributes={"unit_of_measurement": unit},
                                 last_updated=now-timedelta(seconds=age))

class BridgeTests(unittest.TestCase):
    def test_catalog_matches_selectable_models(self):
        rows = json.loads((ROOT / "upstream_catalog.json").read_text())["devices"]
        expected = {(r["vendor"], r["model"] + " (via HA)") for r in rows if r["route"].startswith("external_")}
        actual = {(v, m) for v, models in bridge.EXTERNAL_MODELS.items() for m in models}
        self.assertEqual(expected, actual)
        self.assertEqual(len(actual), 21)

    def test_map_validation(self):
        self.assertEqual(bridge.parse_mapping('{"outdoor":"sensor.out"}'), {"outdoor":"sensor.out"})
        for raw in ('{}', '{"bad":"sensor.out"}', '{"outdoor":"switch.out"}', '{"outdoor":"binary_sensor.out"}',
                    '{"outdoor":"sensor.out","l1_supply":"sensor.out"}'):
            with self.assertRaises(ValueError):
                bridge.parse_mapping(raw)

    def test_units_quality_and_age(self):
        self.assertEqual(bridge.read_value("thermal_kw", state(3500, "W"), now, 300)[0], 3.5)
        self.assertEqual(bridge.read_value("outdoor", state(32, "°F"), now, 300)[0], 0)
        self.assertEqual(bridge.read_value("controller_alarm_active", state("off"), now, 300)[0], 0)
        self.assertIsNone(bridge.read_value("outdoor", state("unknown", "°C"), now, 300))
        self.assertIsNone(bridge.read_value("outdoor", state(5, "°C", 301), now, 300))
        self.assertIsNone(bridge.read_value("outdoor", state(5, "K"), now, 300))
        self.assertIsNone(bridge.read_value("outdoor", state("nan", "°C"), now, 300))

    def test_cop_needs_matched_positive_power(self):
        mapping = {"thermal_kw":"sensor.q", "electrical_kw":"sensor.p"}
        values = {"sensor.q":state(6000, "W"), "sensor.p":state(2, "kW")}
        self.assertEqual(bridge.snapshot(mapping, values.get, now, 300)["measured_cop"], 3)
        values["sensor.p"] = state(2, "kW", 31)
        self.assertNotIn("measured_cop", bridge.snapshot(mapping, values.get, now, 300))
        values["sensor.p"] = state(0, "kW")
        self.assertNotIn("measured_cop", bridge.snapshot(mapping, values.get, now, 300))

class SamsungTests(unittest.IsolatedAsyncioTestCase):
    async def test_native_reads_only_standard_blocks(self):
        driver = samsung.SamsungReadOnlyDriver(dict(vendor="Samsung", model="EHS MIM-B19N (direct RTU alpha)",
                                                    samsung_confirm=True, unit_id=1, allow_writes=True))
        indoor = [0]*30
        indoor[15], indoor[16], indoor[18], indoor[25] = 300, 350, 360, 500
        driver.client = types.SimpleNamespace(connected=True, close=lambda: None,
            read_holding_registers=AsyncMock(side_effect=[
                types.SimpleNamespace(registers=[0,0,0],isError=lambda:False),
                types.SimpleNamespace(registers=indoor,isError=lambda:False)]))
        client = driver.client
        with patch.object(samsung.asyncio, "sleep", new_callable=AsyncMock):
            values = await driver.async_read()
        self.assertEqual(values["l1_supply"], 35)
        self.assertEqual(values["l1_return"], 30)
        self.assertEqual(values["dhw_top"], 50)
        self.assertFalse(driver.data["allow_writes"])
        self.assertEqual([x.kwargs["address"] for x in client.read_holding_registers.await_args_list], [0,50])
        with self.assertRaises(ValueError):
            await driver.async_write(None, 1)
        await driver.async_close()
        self.assertIsNone(driver.client)
