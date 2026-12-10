"""OpenLVI transport adapter for direct Ouman native serial."""
from __future__ import annotations

import asyncio

from .const import CONF_MODEL, CONF_PORT
from .ouman_native.profile import EH201V
from .ouman_native.protocol import ProtocolError
from .ouman_native.serial_client import Client
from .profiles import Register


class NativeOumanDriver:
    def __init__(self, hass, data):
        if data[CONF_MODEL] != EH201V.model:
            raise ValueError("Select the EH-201/V native profile")
        self.hass = hass
        self.client = Client(data.get(CONF_PORT))
        self._lock = asyncio.Lock()
        self.points = [
            Register(field.key, field.name, field.address,
                     f"{'s' if field.signed else 'u'}{field.size * 8}",
                     2 if field.divisor == 100 else 0, field.unit)
            for field in EH201V.fields if not field.mask
        ]
        self.binary_points = {
            field.key: (field.name, False) for field in EH201V.fields if field.mask
        } | {
            f"{field.key}_fault": (f"{field.name} sensor fault", True)
            for field in EH201V.fields if field.unit == "°C"
        }
        self.latest = None

    @property
    def device_key(self):
        return f"ouman:{self.client.device.wire_model}:{self.client.device.serial_number}"

    async def async_connect(self):
        """Defer opening and identity checking to the coordinator's first refresh."""

    async def async_read(self):
        async with self._lock:
            try:
                self.latest = await self.hass.async_add_executor_job(self.client.snapshot)
            except (OSError, ProtocolError):
                self.latest = None
                raise
            values = {key: point["value"] for key, point in self.latest["points"].items()}
            return values | self.latest["sensor_faults"]

    async def async_close(self):
        async with self._lock:
            await self.hass.async_add_executor_job(self.client.close)

    def diagnostic_payload(self):
        return self.client.diagnostics() | {
            "device": self.latest["device"] if self.latest else None,
            "quality": {key: point["quality"] for key, point in self.latest["points"].items()} if self.latest else {},
            "errors": self.latest["errors"] if self.latest else {},
        }
