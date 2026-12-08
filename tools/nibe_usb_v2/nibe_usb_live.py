"""Simulated SCADA and read-only JSON endpoint for F1355 research."""
import argparse
import csv
from datetime import datetime, timezone
from decimal import Decimal
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
import re
import time

from nibe_usb_driver import Console, REGISTER_IDS
from nibe_usb_simulator import Simulator

HERE = Path(__file__).resolve().parent
DEFAULT_MAP = HERE.parents[1] / "NIBE_F1355_RESEARCH" / "NIBE_REGISTER_MAP.csv"


def register_map(path):
    selected = set(REGISTER_IDS)
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = {int(row["id"]): row for row in csv.DictReader(stream)
                if int(row["id"]) in selected}
    if set(rows) != selected:
        raise ValueError("Required F1355 map entries are missing")
    return rows


def decode(raw, meta):
    width = re.fullmatch(r"([su])(8|16|32)", meta["size"])
    factor = Decimal(meta["factor"])
    if width is None or not factor.is_finite() or factor <= 0:
        raise ValueError("Unsupported register format")
    bits = int(width[2])
    signed = width[1] == "s"
    minimum = -(1 << (bits - 1)) if signed else 0
    maximum = (1 << (bits - int(signed))) - 1
    if not minimum <= raw <= maximum:
        raise ValueError("Register outside documented numeric range")
    unavailable = meta["unit"] == "°C" and raw in (-32768, -32767)
    return dict(raw=raw, value=None if unavailable else float(Decimal(raw) / factor),
                unit=meta["unit"], title=meta["title"])


def snapshot(console, identity, rows):
    raw = console.registers(REGISTER_IDS[:9])
    raw.update(console.registers(REGISTER_IDS[9:]))
    return dict(schema_version=1, source="simulator", identity=identity,
                timestamp=datetime.now(timezone.utc).isoformat(),
                values={str(n): decode(value, rows[n]) for n, value in raw.items()})


def log_sample(writer, data):
    for reg, sample in data["values"].items():
        writer.writerow((data["timestamp"], data["source"], reg, sample["title"],
                         sample["raw"], sample["value"], sample["unit"]))


def handler_for(state):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path == "/api/v1/snapshot":
                data = json.dumps(state["latest"], ensure_ascii=False).encode()
                content_type = "application/json; charset=utf-8"
            elif self.path == "/":
                data = (HERE / "nibe_usb_scada.html").read_bytes()
                content_type = "text/html; charset=utf-8"
            else:
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

    return Handler


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--map", type=Path, default=DEFAULT_MAP)
    parser.add_argument("--csv", type=Path, required=True, help="new output file")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--once", action="store_true", help="log and print one sample")
    args = parser.parse_args()
    rows = register_map(args.map)
    simulator = Simulator()
    console = Console(simulator.exchange)
    identity = console.identity()
    latest = snapshot(console, identity, rows)
    with args.csv.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(("timestamp", "source", "id", "title", "raw", "value", "unit"))
        log_sample(writer, latest)
        stream.flush()
        if args.once:
            print(json.dumps(latest, ensure_ascii=False, indent=2))
            return
        state = {"latest": latest}
        with HTTPServer(("127.0.0.1", args.port), handler_for(state)) as server:
            server.timeout = 0.25
            print(f"Simulated SCADA: http://127.0.0.1:{server.server_port}", flush=True)
            next_poll = time.monotonic() + 2
            try:
                while True:
                    if time.monotonic() >= next_poll:
                        simulator.values[40004] = 40 + int(time.monotonic() // 2) % 7
                        state["latest"] = snapshot(console, identity, rows)
                        log_sample(writer, state["latest"])
                        stream.flush()
                        next_poll = time.monotonic() + 2
                    server.handle_request()
            except KeyboardInterrupt:
                pass


if __name__ == "__main__":
    main()
