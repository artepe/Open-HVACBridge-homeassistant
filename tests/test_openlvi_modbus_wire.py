"""Real pymodbus client against an independent local TCP test peer.

No physical HVAC equipment is contacted. The peer implements only FC03/06
for a synthetic A203-like register map, and records the actual wire frames.
"""
import asyncio
import importlib
from pathlib import Path
import struct
import sys
import types
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1] / "custom_components" / "openlvi"
pkg = types.ModuleType("_openlvi_wire_test")
pkg.__path__ = [str(ROOT)]
sys.modules[pkg.__name__] = pkg
with patch.dict(sys.modules, {
    "homeassistant": types.ModuleType("homeassistant"),
    "homeassistant.helpers": types.ModuleType("homeassistant.helpers"),
    "homeassistant.helpers.aiohttp_client": types.SimpleNamespace(async_get_clientsession=Mock()),
}):
    transport = importlib.import_module(pkg.__name__ + ".transport")

class WireTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.words = {}
        self.frames = []
        self.connections = set()
        self.tasks = set()
        self.reject_write = False
        self.server = await asyncio.start_server(self.peer, "127.0.0.1", 0)
        self.driver = transport.ModbusDriver(dict(model="A203", firmware="2.0.2",
            transport="modbus_tcp", unit_id=1, allow_writes=True,
            host="127.0.0.1", port=self.server.sockets[0].getsockname()[1]))
        self.point = next(p for p in self.driver.points if p.writable)
        self.words[self.point.address - 1] = 200
        await self.driver.async_connect()

    async def asyncTearDown(self):
        await self.driver.async_close()
        self.server.close()
        await self.server.wait_closed()
        for writer in list(self.connections):
            writer.close()
        if self.tasks:
            await asyncio.wait_for(asyncio.gather(*list(self.tasks)), timeout=5)

    async def peer(self, reader, writer):
        self.connections.add(writer)
        task = asyncio.current_task()
        self.tasks.add(task)
        try:
            while True:
                tid, protocol, length, unit = struct.unpack(">HHHB", await reader.readexactly(7))
                assert protocol == 0 and unit == 1 and length == 6
                pdu = await reader.readexactly(length - 1)
                self.frames.append(pdu)
                fc, address, argument = struct.unpack(">BHH", pdu)
                if fc == 3:
                    assert 1 <= argument <= 125
                    values = [self.words.get(a, 200) for a in range(address, address + argument)]
                    reply = bytes([3, argument * 2]) + struct.pack(">" + "H" * argument, *values)
                elif fc == 6:
                    if self.reject_write:
                        reply = bytes([0x86, 0x04])
                    else:
                        self.words[address] = argument
                        reply = pdu
                else:
                    reply = bytes([fc | 0x80, 0x01])
                writer.write(struct.pack(">HHHB", tid, 0, len(reply) + 1, unit) + reply)
                await writer.drain()
        except (asyncio.IncompleteReadError, ConnectionError):
            pass
        finally:
            writer.close()
            try:
                await writer.wait_closed()
            except ConnectionError:
                pass
            self.connections.discard(writer)
            self.tasks.discard(task)

    async def test_real_client_reads_and_writes_exact_wire_addresses(self):
        values = await self.driver.async_read()
        self.assertEqual(values[self.point.key], 20)
        self.assertTrue(self.frames)
        self.assertTrue(all(frame[0] == 3 for frame in self.frames))
        self.frames.clear()
        await self.driver.async_write(self.point, 21)
        addr = self.point.address - 1
        self.assertEqual(self.frames, [
            struct.pack(">BHH", 6, addr, 210),
            struct.pack(">BHH", 3, addr, 1),
        ])
        self.assertEqual(self.words[addr], 210)

    async def test_modbus_exception_blocks_followup_writes(self):
        self.reject_write = True
        with self.assertRaises(ValueError):
            await self.driver.async_write(self.point, 21)
        with self.assertRaises(ValueError):
            await self.driver.async_write(self.point, 22)
        self.assertEqual(len(self.frames), 1)
        self.assertEqual(self.frames[0][0], 6)
        self.assertEqual(self.words[self.point.address - 1], 200)

if __name__ == "__main__":
    unittest.main()
