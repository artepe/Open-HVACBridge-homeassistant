"""Read-only Luxtronik 2.x CFI transport.

Wire format and selected point IDs from Bouni/python-luxtronik 0.3.14.
Use the upstream datatype converters; implement bounded async framing here
because the old released socket client assumes recv(4) returns four bytes
and has no explicit timeout. No parameter or visibility requests.
"""
import asyncio
import struct
from math import isfinite
from .profiles import Register

MODEL = "Luxtronik 2.x (CFI alpha)"
TRANSPORT = "luxtronik_cfi"
VENDORS = ("Alpha Innotec", "Novelan")
# key, label, upstream calculation index, datatype, unit, inclusive bounds
FIELDS = (
    ("l1_supply", "Flow temperature", 10, "Celsius", "°C", -30, 120),
    ("l1_return", "Return temperature", 11, "Celsius", "°C", -30, 120),
    ("return_target", "Return temperature target", 12, "Celsius", "°C", -30, 120),
    ("hot_gas", "Discharge temperature", 14, "Celsius", "°C", -50, 180),
    ("outdoor", "Outdoor temperature", 15, "Celsius", "°C", -80, 80),
    ("dhw_top", "DHW sensor temperature", 17, "Celsius", "°C", 0, 100),
    ("dhw_target", "DHW target", 18, "Celsius", "°C", 0, 100),
    ("source_in", "Heat source inlet temperature", 19, "Celsius", "°C", -60, 100),
    ("source_out", "Heat source outlet temperature", 20, "Celsius", "°C", -60, 100),
    ("compressor_1_active", "Compressor 1 output (raw state)", 44, "Bool", None, 0, 1),
    ("compressor_2_active", "Compressor 2 output (raw state)", 45, "Bool", None, 0, 1),
    ("compressor_1_runtime_s", "Compressor 1 operating time", 56, "Seconds", "s", 0, 2147483647),
    ("compressor_1_starts", "Compressor 1 start count", 57, "Pulses", None, 0, 2147483647),
    ("compressor_frequency", "Compressor frequency", 231, "Frequency", "Hz", 0, 300),
)
MAX_WORDS = 4096
TIMEOUT = 8

def decode_calculations(words):
    from luxtronik import datatypes
    values = {}
    for key, name, idx, kind, _, low, high in FIELDS:
        if idx >= len(words):
            continue
        raw = words[idx]
        if kind == "Bool" and raw not in (0, 1):
            continue
        if raw in (-32768, 32767, -2147483648, 2147483647):
            continue
        value = getattr(datatypes, kind)(name).from_heatpump(raw)
        if isinstance(value, bool):
            value = int(value)
        if isinstance(value, (float, int)) and isfinite(value) and low <= value <= high:
            values[key] = value
    # A heat source can be air, water or brine. Do not label it brine
    # universally. Model-specific absent sensors can still report zero.
    return values

async def read_calculations(host, port):
    writer = None
    try:
        async with asyncio.timeout(TIMEOUT):
            reader, writer = await asyncio.open_connection(host, port)
            writer.write(struct.pack(">ii", 3004, 0))
            await writer.drain()
            cmd, status, count = struct.unpack(">iii", await reader.readexactly(12))
            if cmd != 3004 or not 21 <= count <= MAX_WORDS:
                raise ValueError("Unexpected Luxtronik calculation frame")
            # Status semantics are not established by the upstream library.
            # Do not interpret the header as a controller alarm.
            words = struct.unpack(f">{count}i", await reader.readexactly(count * 4))
            return decode_calculations(words)
    finally:
        if writer is not None:
            writer.close()
            try:
                await asyncio.wait_for(writer.wait_closed(), timeout=1)
            except (OSError, TimeoutError):
                pass

class LuxtronikDriver:
    def __init__(self, data):
        if data.get("vendor") not in VENDORS or data.get("model") != MODEL or not data.get("luxtronik_confirm"):
            raise ValueError("Confirm a Luxtronik 2.x CFI controller and site-specific applicability")
        self.data = {**data, "allow_writes": False}
        self.points = [Register(key, name, idx, "s32", 1 if kind=="Celsius" else 0, unit)
                       for key, name, idx, kind, unit, _, _ in FIELDS]
        self._lock = asyncio.Lock()

    async def async_connect(self):
        return

    async def async_read(self):
        async with self._lock:
            values = await read_calculations(self.data["host"], self.data["port"])
            if not all(key in values for key in ("l1_supply", "l1_return", "outdoor")):
                raise ValueError("Required Luxtronik temperatures unavailable")
            return values

    async def async_close(self):
        async with self._lock:
            pass

    async def async_write(self, point, value):
        raise ValueError("Luxtronik alpha is read-only")
