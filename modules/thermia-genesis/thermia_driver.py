"""Read-only FC01–04 client and versioned Thermia measurement model."""
import json
import socket
import struct
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

from thermia_quality import validate

ROOT = Path(__file__).resolve().parent
MAPS = {"genesis-9-candidate": "thermia_genesis_9.json", "mega-v14": "thermia_registers.json"}
EXCEPTIONS = {1: "Illegal Function", 2: "Illegal Data Address", 3: "Illegal Data Value",
              4: "Server Device Failure", 5: "Acknowledge", 6: "Server Device Busy",
              8: "Memory Parity Error", 10: "Gateway Path Unavailable",
              11: "Gateway Target Device Failed to Respond"}
DEMANDS = {1: "manual", 2: "defrost", 3: "hot_water", 4: "heat", 5: "active_cooling",
           6: "pool", 7: "anti_legionella", 8: "passive_cooling", 98: "standby",
           99: "no_demand", 100: "off"}


def load_map(version):
    profile = json.loads((ROOT / MAPS[version]).read_text())
    if "base" in profile:
        base = json.loads((ROOT / profile["base"]).read_text())
        profile["registers"] = [r for r in base["registers"] if r["key"] in profile["keys"]]
    return profile


def receive(sock, size, deadline):
    data = bytearray()
    while len(data) < size:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("Modbus response deadline exceeded")
        sock.settimeout(remaining)
        chunk = sock.recv(size - len(data))
        if not chunk:
            raise ConnectionError("Modbus peer closed the connection")
        data.extend(chunk)
    return bytes(data)


def groups(rows):
    batches = []
    for row in rows:
        last = batches[-1][-1] if batches else None
        if last and row["fc"] == last["fc"] and row["address"] == last["address"] + 1 and len(batches[-1]) < 24:
            batches[-1].append(row)
        else:
            batches.append([row])
    return batches


class ThermiaDriver:
    def __init__(self, host, port=502, unit=1, *, site="local", device="mega-s",
                 profile="genesis-9-candidate", timeout=1.5):
        if not (1 <= port <= 65535 and 0 <= unit <= 255 and timeout > 0):
            raise ValueError("Invalid Modbus connection parameters")
        self.host, self.port, self.unit, self.timeout = host, port, unit, timeout
        self.site, self.device = site, device
        self.profile = load_map(profile)
        self.lock = threading.Lock()
        self.transaction = 0

    def _read(self, sock, batch):
        fc, address, count = batch[0]["fc"], batch[0]["address"], len(batch)
        if fc not in (1, 2, 3, 4):
            raise ValueError("Only Modbus read functions FC01–04 are supported")
        self.transaction = (self.transaction + 1) % 65536
        sock.settimeout(self.timeout)
        sock.sendall(struct.pack(">HHHBBHH", self.transaction, 0, 6, self.unit, fc, address, count))
        deadline = time.monotonic() + self.timeout
        transaction, protocol, length, unit = struct.unpack(">HHHB", receive(sock, 7, deadline))
        if (transaction, protocol, unit) != (self.transaction, 0, self.unit) or not 3 <= length <= 254:
            raise ValueError("Invalid Modbus MBAP header")
        body = receive(sock, length - 1, deadline)
        if len(body) == 2 and body[0] == fc | 0x80:
            return {}, body[1]
        size = (count + 7) // 8 if fc <= 2 else count * 2
        if len(body) != size + 2 or body[:2] != bytes([fc, size]):
            raise ValueError("Invalid Modbus response body")
        readings = {}
        for i, row in enumerate(batch):
            raw = (body[2 + i // 8] >> (i % 8)) & 1 if fc <= 2 else struct.unpack_from(">H", body, 2 + i * 2)[0]
            value = raw - 65536 if row["type"] == "int16" and raw >= 32768 else raw
            readings[row["key"]] = {"raw": raw, "value": value / row["scale"]}
        return readings, None

    def snapshot(self, keys=None, *, isolate=False):
        rows = [r for r in self.profile["registers"] if keys is None or r["key"] in keys]
        if not rows:
            raise ValueError("No matching documented registers")
        result = {
            "time": datetime.now(timezone.utc).isoformat(),
            "site": self.site, "device": self.device, "host": self.host,
            "port": self.port, "unit": self.unit, "profile": self.profile["version"],
            "modbus_responded": False, "online": False, "error": None,
            "registers": {}, "requests": [], "derived": {},
        }

        def request(sock, batch):
            row = batch[0]
            entry = {"fc": row["fc"], "address": row["address"], "count": len(batch)}
            result["requests"].append(entry)
            try:
                readings, code = self._read(sock, batch)
            except (OSError, ValueError) as exc:
                entry["error"] = str(exc)
                raise
            result["modbus_responded"] = True
            if code is None:
                result["registers"].update(readings)
            else:
                entry.update(exception=code, error=EXCEPTIONS.get(code, "Unknown Modbus exception"))
            time.sleep(0.35)
            return code

        terminal_exceptions = (4, 5, 6, 10, 11)
        with self.lock:
            try:
                with socket.create_connection((self.host, self.port), self.timeout) as sock:
                    for batch in groups(rows):
                        code = request(sock, batch)
                        if isolate and code == 2 and len(batch) > 1:
                            for row in batch:
                                code = request(sock, [row])
                                if code in terminal_exceptions:
                                    break
                        if code in terminal_exceptions:
                            break
            except (OSError, ValueError) as exc:
                result["error"] = str(exc)
        self._derive(result)
        validate(result["registers"])
        result["online"] = any(r["value"] is not None for r in result["registers"].values()) and result["error"] is None
        result["source"] = "gateway_poll"
        return result

    @staticmethod
    def _derive(result):
        values, derived = result["registers"], result["derived"]
        for prefix, scale in (("comp", 1), ("dhw", 1), ("energy", 10)):
            msb, lsb = (prefix + "_msb", prefix + "_lsb")
            if msb in values and lsb in values:
                key = "electric_meter_kwh" if prefix == "energy" else prefix + "_hours"
                derived[key] = ((values[msb]["raw"] << 16) | values[lsb]["raw"]) / scale
        for prefix in ("fw", "control"):
            keys = [prefix + "_" + part for part in ("major", "minor", "micro")]
            if all(key in values for key in keys):
                derived[prefix + "_version"] = ".".join(str(values[key]["raw"]) for key in keys)
        for key in ("priority", "queued"):
            if key in values:
                derived[key] = DEMANDS.get(values[key]["raw"], "unknown")
        if "demands" in values:
            derived["hot_water_running_demand"] = bool(values["demands"]["raw"] & 4)
