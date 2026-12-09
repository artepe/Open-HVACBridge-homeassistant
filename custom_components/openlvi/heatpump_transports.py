"""Native HA transport adapters. Experimental and strictly read-only."""
import asyncio
import array
import fcntl
import os
import termios
import threading
import time

from .profiles import Register
from .heatpump_profiles import (
    NIBE_MODEL, NIBE_VERSION, THERMIA_MODEL, THERMIA_VERSION, NIBE_POINTS,
    THERMIA_POINTS, THERMIA_ALARMS, nibe_decode, thermia_decode, heatpump_metrics,
)

# Process-wide port locks and failure latch survive HA config-entry reload.
# They do not prove external process exclusion; the TTY also uses TIOCEXCL.
_PORT_LOCK = threading.Lock()
_ACTIVE_PORTS = set()
_FAILED_PORTS = set()

def set_rts(connection, enabled):
    connection.rts = enabled
    flags = array.array("i", [0])
    fcntl.ioctl(connection.fileno(), termios.TIOCMGET, flags, True)
    if bool(flags[0] & termios.TIOCM_RTS) != enabled:
        raise ConnectionError("EMMY RTS state could not be verified")

def nibe_session(port):
    """A bounded read-only transaction. Stop after any uncertain USB session."""
    from serial import Serial
    from serial.tools.list_ports import comports
    path = os.path.realpath(port)
    with _PORT_LOCK:
        if path in _ACTIVE_PORTS or path in _FAILED_PORTS:
            raise ConnectionError("EMMY port busy or stopped after an uncertain session")
        _ACTIVE_PORTS.add(path)
    try:
        if not any(os.path.realpath(p.device) == path and (p.vid, p.pid) == (0x03EB, 0x6119)
                   for p in comports()):
            raise ValueError("Expected NIBE EMMY COM USB identity")
        s = Serial(baudrate=115200, timeout=0.1, write_timeout=1, exclusive=True)
        s.rts = False
        s.dtr = False
        s.port = port
        armed = False
        try:
            s.open()
            fcntl.ioctl(s.fileno(), termios.TIOCEXCL)
            armed = True
            s.dtr = True
            set_rts(s, True)
            time.sleep(0.2)
            def exchange(payload):
                if s.write(payload) != len(payload):
                    raise ConnectionError("Incomplete EMMY command")
                deadline = time.monotonic() + 3
                reply = bytearray()
                while time.monotonic() < deadline and len(reply) < 256:
                    reply.extend(s.read(1))
                    if reply.endswith(b"\r\n"):
                        return bytes(reply)
                raise ConnectionError("Incomplete EMMY reply")
            if exchange(b"RV\r\n") != b"9445, 43, 38\r\n":
                raise ValueError("Unexpected NIBE version tuple")
            if exchange(b"b\r\n") != b"1, version: 9445R7, F1355-28\r\n":
                raise ValueError("Unexpected NIBE model or firmware")
            # Keep the original eight-register field batch and the separately
            # verified curve query; combine only validated single-line replies.
            cmd = b"RI " + b" ".join(str(p[2]).encode("ascii") for p in NIBE_POINTS[:-1]) + b"\r\n"
            first = exchange(cmd)
            curve = exchange(b"RI 47007\r\n")
            import re
            if not re.fullmatch(rb"-?[0-9]{1,10}(?: +-?[0-9]{1,10}){7} *\r\n", first):
                raise ValueError("Invalid NIBE measurement batch")
            if not re.fullmatch(rb"[0-9]{1,10} *\r\n", curve):
                raise ValueError("Invalid NIBE curve reply")
            return nibe_decode(first[:-2].rstrip() + b" " + curve)
        finally:
            try:
                if armed:
                    set_rts(s, False)
                    if s.write(b"\r\n") != 2:
                        raise ConnectionError("EMMY disarm write incomplete")
                    deadline = time.monotonic() + 1
                    while s.out_waiting:
                        if time.monotonic() >= deadline:
                            raise ConnectionError("EMMY disarm drain timed out")
                        time.sleep(0.01)
                    time.sleep(0.1)
            finally:
                if s.is_open:
                    s.close()
    except BaseException:
        with _PORT_LOCK:
            _FAILED_PORTS.add(path)
        raise
    finally:
        with _PORT_LOCK:
            _ACTIVE_PORTS.discard(path)

class NibeEmmyDriver:
    def __init__(self, hass, data):
        if (data.get("vendor"), data.get("model"), data.get("firmware")) != (
            "NIBE", NIBE_MODEL, NIBE_VERSION
        ) or not data.get("lab_confirm"):
            raise ValueError("Exact F1355 profile and experimental USB acknowledgement required")
        self.hass = hass
        self.data = {**data, "allow_writes": False}
        self.points = [Register(key, name, address, "s16", 1 if scale == 10 else 0, unit)
                       for key, name, address, scale, unit in NIBE_POINTS]
        self.points.append(Register("brine_delta_t", "Brine temperature difference", 0, unit="K"))
        self._lock = asyncio.Lock()

    async def async_connect(self):
        return

    async def async_read(self):
        async with self._lock:
            values = await self.hass.async_add_executor_job(nibe_session, self.data["port"])
        if not values:
            raise ValueError("No valid NIBE measurements")
        values.update(heatpump_metrics(values))
        return values

    async def async_close(self):
        # Wait for the executor transaction on normal unload. No USB reset.
        async with self._lock:
            pass

    async def async_write(self, point, value):
        raise ValueError("NIBE HA alpha is read-only")

class ThermiaGenesisDriver:
    def __init__(self, data):
        if (data.get("vendor"), data.get("model"), data.get("firmware")) != (
            "Thermia", THERMIA_MODEL, THERMIA_VERSION
        ):
            raise ValueError("Exact Genesis 12 firmware profile required")
        self.data = {**data, "allow_writes": False}
        self.points = [
            Register(key, name, address, "s16" if unit == "°C" else "u16",
                     2 if scale == 100 else 0, unit, area="input")
            for key, name, address, scale, unit in THERMIA_POINTS
        ]
        self.points.extend(Register(key, name, address, "u16", 0, None, area="input")
                           for key, name, address in THERMIA_ALARMS)
        self.points.extend(Register(key, name, 0, unit="K") for key, name in (
            ("brine_delta_t", "Brine temperature difference"),
            ("condenser_delta_t", "Condenser temperature difference"),
        ))
        self.client = None
        self._lock = asyncio.Lock()

    async def async_connect(self):
        from pymodbus.client import AsyncModbusTcpClient
        if self.client:
            self.client.close()
        self.client = AsyncModbusTcpClient(self.data["host"], port=self.data["port"],
                                           timeout=2, retries=0)
        if not await self.client.connect():
            raise ConnectionError("Thermia connection failed")

    async def _words(self, address, count):
        r = await self.client.read_input_registers(
            address=address, count=count, device_id=self.data["unit_id"])
        if r.isError() or len(r.registers) != count:
            raise ValueError("Invalid Thermia register reply")
        return r.registers

    async def async_read(self):
        async with self._lock:
            try:
                if self.client is None or not self.client.connected:
                    await self.async_connect()
                sw = tuple(await self._words(57, 3))
                control = tuple(await self._words(311, 3))
                if (sw, control) != ((12, 1, 10), (12, 1, 5)):
                    raise ValueError("Genesis firmware does not match the reviewed pair")
                values = {}
                for start, count in ((5, 1), (7, 7), (15, 2), (18, 1), (39, 1), (44, 1)):
                    await asyncio.sleep(0.2)
                    words = await self._words(start, count)
                    for row in THERMIA_POINTS:
                        if start <= row[2] < start + count:
                            value = thermia_decode(row, words[row[2] - start])
                            if value is not None:
                                values[row[0]] = value
                alarms = await self.client.read_discrete_inputs(
                    address=0, count=3, device_id=self.data["unit_id"])
                if alarms.isError() or len(alarms.bits) < 3:
                    raise ValueError("Invalid Thermia alarm reply")
                values.update({key: int(alarms.bits[address]) for key, _, address in THERMIA_ALARMS})
                values.update(heatpump_metrics(values))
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
        raise ValueError("Thermia HA alpha is read-only")
