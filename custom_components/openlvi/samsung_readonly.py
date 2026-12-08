"""Samsung MIM-B19N FC03 read-only adapter for OpenLVI.

Uses the upstream MIT register decoder unchanged. No NASA mapping writes,
setpoints, discovery scans, or controller commands. Single indoor unit only.
"""
import asyncio
from .profiles import Register
from . import samsung_upstream_registers as R

FIELDS = (
    ("l1_supply", "Water flow temperature", "water_out", "°C"),
    ("l1_return", "Water return temperature", "water_in", "°C"),
    ("l1_supply_target", "Water flow target", "water_out_set", "°C"),
    ("room_temperature", "Room temperature", "room_temp", "°C"),
    ("dhw_top", "DHW temperature", "dhw_temp", "°C"),
    ("module_error", "Module error bitfield", "module_error", None),
    ("outdoor_error", "Outdoor error code", "outdoor_error", None),
    ("indoor_error", "Indoor error code", "indoor_error", None),
    ("defrost_active", "Defrost active", "defrost", None),
    ("communication_status_raw", "Communication status (raw)", "comm_status", None),
)

class SamsungReadOnlyDriver:
    def __init__(self, data):
        if (data.get("vendor"), data.get("model")) != ("Samsung", "EHS MIM-B19N (direct RTU alpha)") or not data.get("samsung_confirm"):
            raise ValueError("Confirm a single indoor unit on the MIM-B19N")
        self.data = {**data, "allow_writes": False}
        self.points = [Register(key, name, 0, "s16", 1, unit)
                       for key, name, _, unit in FIELDS]
        self.client = None
        self._lock = asyncio.Lock()

    async def async_connect(self):
        from pymodbus.client import AsyncModbusSerialClient
        if self.client is not None:
            self.client.close()
        self.client = AsyncModbusSerialClient(
            port=self.data["port"], baudrate=self.data["baudrate"],
            parity="E", stopbits=1, bytesize=8, timeout=3, retries=0)
        if not await self.client.connect():
            raise ConnectionError("MIM-B19N Modbus connection failed")

    async def _words(self, address, count):
        r = await self.client.read_holding_registers(
            address=address, count=count, device_id=self.data["unit_id"])
        if r.isError() or len(r.registers) != count:
            raise ValueError("Invalid MIM-B19N FC03 response")
        return r.registers

    async def async_read(self):
        async with self._lock:
            try:
                if self.client is None or not self.client.connected:
                    await self.async_connect()
                module = await self._words(*R.MODULE_BLOCK)
                await asyncio.sleep(0.1)
                indoor = await self._words(R.indoor_base(0), R.INDOOR_BLOCK_LEN)
                decoded = R.decode(module, indoor, None)
                values = {}
                # Communication status is exposed raw; its meaning must be
                # verified at commissioning, not interpreted as good by default.
                for key, _, attr, unit in FIELDS:
                    value = getattr(decoded, attr)
                    if value is None:
                        continue
                    if unit == "°C" and not -50 <= value <= 120:
                        continue
                    values[key] = int(value) if isinstance(value, bool) else value
                return values
            except Exception:
                if self.client is not None:
                    self.client.close()
                    self.client = None
                raise

    async def async_close(self):
        async with self._lock:
            if self.client is not None:
                self.client.close()
                self.client = None

    async def async_write(self, point, value):
        raise ValueError("Samsung alpha is strictly read-only")
