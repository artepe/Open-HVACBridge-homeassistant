"""Offline driver regression tests; not a physical controller test."""
import asyncio
import importlib
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import AsyncMock, Mock, patch

ROOT = Path(__file__).resolve().parents[1] / "custom_components" / "openlvi"
pkg = types.ModuleType("_openlvi_safety_test")
pkg.__path__ = [str(ROOT)]
sys.modules[pkg.__name__] = pkg
with patch.dict(sys.modules, {
    "homeassistant": types.ModuleType("homeassistant"),
    "homeassistant.helpers": types.ModuleType("homeassistant.helpers"),
    "homeassistant.helpers.aiohttp_client": types.SimpleNamespace(async_get_clientsession=Mock()),
}):
    transport = importlib.import_module(pkg.__name__ + ".transport")
Register = transport.Register

def result(words=None):
    return types.SimpleNamespace(isError=lambda: False, registers=words or [])

class ModbusSafety(unittest.IsolatedAsyncioTestCase):
    def make_driver(self, enabled=True):
        driver = transport.ModbusDriver(dict(model="A203", firmware="2.0.2",
                                              transport="modbus_tcp", unit_id=1,
                                              allow_writes=enabled))
        driver.client = types.SimpleNamespace(
            connected=True, close=Mock(),
            read_holding_registers=AsyncMock(return_value=result([210])),
            write_register=AsyncMock(return_value=result()),
            write_registers=AsyncMock(return_value=result()))
        point = next(p for p in driver.points if p.writable)
        return driver, point

    async def test_only_exact_profile_member_can_write(self):
        driver, point = self.make_driver()
        forged = Register(point.key, point.name, point.address+1, minimum=5,
                          maximum=50, writable=True)
        for candidate in (forged, driver.points[0]):
            with self.assertRaises(ValueError):
                await driver.async_write(candidate, 21)
        driver.client.write_register.assert_not_awaited()

    async def test_disabled_writes(self):
        driver, point = self.make_driver(False)
        with self.assertRaises(ValueError):
            await driver.async_write(point, 21)
        driver.client.write_register.assert_not_awaited()

    async def test_valid_write_and_readback(self):
        driver, point = self.make_driver()
        await driver.async_write(point, 21)
        driver.client.write_register.assert_awaited_once_with(point.address-1, 210, device_id=1)
        driver.client.read_holding_registers.assert_awaited_once_with(
            address=point.address-1, count=1, device_id=1)
        self.assertFalse(driver._write_uncertain)

    async def test_lost_reply_does_not_retry_or_allow_another_write(self):
        driver, point = self.make_driver()
        driver.client.write_register.side_effect = TimeoutError("lost reply")
        with self.assertRaises(TimeoutError):
            await driver.async_write(point, 21)
        self.assertTrue(driver._write_uncertain)
        with self.assertRaises(ValueError):
            await driver.async_write(point, 22)
        driver.client.write_register.assert_awaited_once()

    async def test_mismatch_and_cancel_latch(self):
        for error in (None, asyncio.CancelledError()):
            driver, point = self.make_driver()
            driver.client.read_holding_registers.return_value = result([190])
            driver.client.write_register.side_effect = error
            with self.assertRaises(asyncio.CancelledError if error else ValueError):
                await driver.async_write(point, 21)
            self.assertTrue(driver._write_uncertain)

    async def test_write_waits_for_read_lock(self):
        driver, point = self.make_driver()
        async with driver._io_lock:
            task = asyncio.create_task(driver.async_write(point, 21))
            await asyncio.sleep(0)
            driver.client.write_register.assert_not_awaited()
        await task
        driver.client.write_register.assert_awaited_once()

    async def test_poll_reconnects_without_writing(self):
        driver, _ = self.make_driver()
        driver.client.connected = False
        old = driver.client
        async def reconnect():
            driver.client.connected = True
        driver.async_connect = AsyncMock(side_effect=reconnect)
        self.assertTrue(await driver.async_read())
        driver.async_connect.assert_awaited_once()
        old.close.assert_called_once()
        old.write_register.assert_not_awaited()

if __name__ == "__main__":
    unittest.main()
