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

# Simulated transport tests use the real adapter with fake I/O. Import under
# a private package so HA itself is not needed for this test suite.
import importlib
import sys
import types
from unittest.mock import patch, AsyncMock

package = types.ModuleType("_openlvi_heatpump_test")
package.__path__ = [str(root)]
sys.modules[package.__name__] = package
transport = importlib.import_module(package.__name__ + ".heatpump_transports")

class FakeNibe:
    def __init__(self, fail=False):
        self.fail = fail
        self.writes = []
        self.pending = b""
        self.is_open = False
        self.out_waiting = 0

    def open(self):
        self.is_open = True

    def close(self):
        self.is_open = False

    def fileno(self):
        return 123

    def write(self, payload):
        self.writes.append(payload)
        replies = {
            b"RV\r\n": b"9445, 43, 38\r\n",
            b"b\r\n": b"1, version: 9445R7, F1355-28\r\n",
            b"RI 40004 40015 40016 40071 40152 43005 43009 45001\r\n":
                b"23 6 -30 257 235 -1119 365 270 \r\n",
            b"RI 47007\r\n": b"6 \r\n",
            b"\r\n": b"",
        }
        self.pending = b"unexpected\r\n" if self.fail and payload == b"b\r\n" else replies[payload]
        return len(payload)

    def read(self, size):
        out, self.pending = self.pending[:size], self.pending[size:]
        return out

class NibeTransportTests(unittest.TestCase):
    def session(self, device, fail=False):
        fake = FakeNibe(fail)
        serial = types.ModuleType("serial")
        serial.Serial = lambda **kwargs: fake
        ports = types.ModuleType("serial.tools.list_ports")
        ports.comports = lambda: [types.SimpleNamespace(device=device, vid=0x03EB, pid=0x6119)]
        with patch.dict(sys.modules, {"serial": serial, "serial.tools": types.ModuleType("serial.tools"),
                                     "serial.tools.list_ports": ports}), \
             patch.object(transport.fcntl, "ioctl", return_value=0), \
             patch.object(transport, "set_rts", side_effect=lambda s, enabled: setattr(s, "rts", enabled)), \
             patch.object(transport.time, "sleep"):
            if fail:
                with self.assertRaises(ValueError):
                    transport.nibe_session(device)
                with self.assertRaises(ConnectionError):
                    transport.nibe_session(device)
            else:
                self.assertEqual(transport.nibe_session(device)["s1_curve"], 6)
        self.assertFalse(fake.is_open)
        self.assertFalse(fake.rts)
        self.assertEqual(fake.writes[-1], b"\r\n")
        self.assertFalse(any(line.startswith(b"WI") for line in fake.writes))

    def test_exact_identity_and_read_only_session(self):
        self.session("/dev/fake-nibe-success")

    def test_wrong_identity_disarms_and_latches(self):
        self.session("/dev/fake-nibe-failure", fail=True)

class FakeThermia:
    connected = True

    def __init__(self, wrong=False):
        self.wrong = wrong
        self.requests = []
        self.closed = False

    async def read_input_registers(self, *, address, count, device_id):
        self.requests.append((4, address, count))
        registers = {
            57: [12, 1, 10] if not self.wrong else [9, 0, 1],
            311: [12, 1, 5],
            5: [4499],
            7: [9084, 2872, 3363, 465, 65536 - 124, 3211, 413],
            15: [5245, 5245],
            18: [3352],
            39: [9999],
            44: [5000],
        }[address]
        return types.SimpleNamespace(registers=registers, isError=lambda: False)

    async def read_discrete_inputs(self, *, address, count, device_id):
        self.requests.append((2, address, count))
        return types.SimpleNamespace(bits=[False, True, False], isError=lambda: False)

    def close(self):
        self.closed = True

class ThermiaTransportTests(unittest.IsolatedAsyncioTestCase):
    def driver(self, wrong=False):
        driver = transport.ThermiaGenesisDriver(dict(
            vendor="Thermia", model=p.THERMIA_MODEL, firmware=p.THERMIA_VERSION,
            host="192.0.2.10", port=502, unit_id=1, allow_writes=True))
        fake = FakeThermia(wrong)
        driver.client = fake
        return driver, fake

    async def test_native_read_and_unload(self):
        driver, fake = self.driver()
        with patch.object(transport.asyncio, "sleep", new_callable=AsyncMock):
            values = await driver.async_read()
        self.assertEqual(values["condenser_delta_t"], 4.91)
        self.assertEqual(values["brine_out"], -1.24)
        self.assertTrue(values["controller_alarm_active"])
        self.assertFalse(driver.data["allow_writes"])
        self.assertTrue(all(fc in (2, 4) for fc, _, _ in fake.requests))
        with self.assertRaises(ValueError):
            await driver.async_write(None, 1)
        await driver.async_close()
        self.assertTrue(fake.closed)
        self.assertIsNone(driver.client)

    async def test_wrong_firmware_closes_without_measurements(self):
        driver, fake = self.driver(wrong=True)
        with self.assertRaises(ValueError):
            await driver.async_read()
        self.assertEqual(fake.requests, [(4, 57, 3), (4, 311, 3)])
        self.assertTrue(fake.closed)
        self.assertIsNone(driver.client)
