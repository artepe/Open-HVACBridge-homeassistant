"""Command line diagnostics and local JSON API for the Open HVAC Thermia module."""
import argparse
import csv
import json
import logging
import sys
import time
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Event, Lock, Thread
from urllib.parse import urlsplit

from thermia_discovery import endpoint
from thermia_driver import MAPS, ThermiaDriver
from thermia_quality import current_view

LOGGER = logging.getLogger("thermia")
VIEWS = {
    "status": {"a", "b", "c", "rpm", "brine_in", "brine_out", "supply", "return",
               "dhw_top", "dhw_bottom", "dhw_enable", "demands", "priority", "queued", "start_ok",
               "start_timer", "fw_major", "fw_minor", "fw_micro", "control_major", "control_minor", "control_micro"},
    "compressor": {"compressor", "rpm", "rpm_pct", "comp_msb", "comp_lsb", "discharge", "low",
                   "high", "high_bubble", "high_dew", "evaporating", "expansion", "start_ok", "start_timer"},
    "alarms": {"a", "b", "c", "mix_alarm", "mix_sensor", "inverter_alarm", "hp_alarm", "lp_alarm",
               "dhw_mid_alarm", "dhw_top_alarm", "start_ok", "start_timer", "external_alarm", "evu"},
}


def monitor_keys(driver):
    return {r["key"] for r in driver.profile["registers"] if r["monitor"]} | ({"return", "dhw_top_alarm", "supply_target"} & {r["key"] for r in driver.profile["registers"]})


def poll(driver, keys, stop, callback, interval=15):
    """Reconnect on each cycle, keep the target rate bounded, and log changes."""
    interval = max(5, interval)
    previous = None
    while not stop.is_set():
        started = time.monotonic()
        result = driver.snapshot(keys)
        if previous != result["online"]:
            LOGGER.log(logging.INFO if result["online"] else logging.WARNING,
                       "%s/%s online=%s error=%s", driver.site, driver.device, result["online"],
                       result["error"] or next((r["error"] for r in result["requests"] if "error" in r), None))
            previous = result["online"]
        callback(result)
        stop.wait(max(0.35, interval - (time.monotonic() - started)))


class History:
    def __init__(self, path=None):
        self.path = Path(path) if path else None
        self.entries = deque(maxlen=720)
        self.lock = Lock()

    def add(self, result):
        with self.lock:
            self.entries.append(result)
            if self.path:
                try:
                    with self.path.open("a", encoding="utf-8") as file:
                        file.write(json.dumps(result, ensure_ascii=False) + "\n")
                except OSError as exc:
                    LOGGER.error("History append failed: %s", exc)

    def read(self):
        with self.lock:
            return list(self.entries)


def serve(drivers, history, port):
    stop = Event()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            path = urlsplit(self.path).path
            if path not in ("/status", "/history"):
                self.send_error(404)
                return
            entries = history.read()
            if path == "/status":
                entries = [current_view(e) for e in {(e["site"], e["device"]): e for e in entries}.values()]
            body = json.dumps(entries, ensure_ascii=False).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    identities = [(d.site, d.device) for d in drivers]
    endpoints = [(d.host, d.port, d.unit) for d in drivers]
    if len(set(identities)) != len(identities) or len(set(endpoints)) != len(endpoints):
        raise ValueError("Duplicate device identity or endpoint")
    with ThreadingHTTPServer(("127.0.0.1", port), Handler) as server:
        threads = [Thread(target=poll, args=(d, monitor_keys(d), stop, history.add), daemon=True) for d in drivers]
        for worker in threads:
            worker.start()
        LOGGER.info("JSON API http://127.0.0.1:%s/status", server.server_port)
        try:
            server.serve_forever()
        finally:
            stop.set()
            for worker in threads:
                worker.join()


def print_screen(driver, result):
    if sys.stdout.isatty():
        print("\033[2J\033[H", end="")
    print(f"THERMIA  {driver.site}/{driver.device}  {result['time']}")
    print("Modbus online" if result["online"] else f"Modbus unavailable: {result['error'] or 'no usable values'}")
    for row in driver.profile["registers"]:
        if row["key"] in monitor_keys(driver):
            point = result["registers"].get(row["key"])
            value = f"{point['value']:g} {row['unit']}" if point and point["value"] is not None else "—"
            print(f"{row['label']:<38} {value}")
    sys.stdout.flush()


def export_csv(driver, result, stream):
    writer = csv.writer(stream)
    writer.writerow(["time", "site", "device", "kind", "status", "key", "fc", "address",
                     "count", "raw", "value", "unit", "exception", "error"])
    prefix = [result["time"], result["site"], result["device"]]
    writer.writerow(prefix + ["snapshot", "online" if result["online"] else "offline",
                              "", "", "", "", "", "", "", "", result["error"]])
    for row in driver.profile["registers"]:
        data = result["registers"].get(row["key"])
        if data:
            writer.writerow(prefix + ["point", data.get("quality", "ok"), row["key"], row["fc"], row["address"],
                                      1, data["raw"], data["value"], row["unit"], "", ""])
    for request in result["requests"]:
        writer.writerow(prefix + ["request", "error" if "error" in request else "ok", "",
                                  request["fc"], request["address"], request["count"], "", "", "",
                                  request.get("exception"), request.get("error")])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="192.0.2.107")
    parser.add_argument("--port", type=int, default=502)
    parser.add_argument("--unit", type=int, default=1)
    parser.add_argument("--site", default="local")
    parser.add_argument("--device", default="mega-s")
    parser.add_argument("--profile", choices=MAPS, default="genesis-9-candidate")
    parser.add_argument("--log", type=Path)
    sub = parser.add_subparsers(dest="action", required=True)
    for action in ("discover", "scan", "status", "temperatures", "compressor", "alarms"):
        sub.add_parser(action)
    sub.add_parser("registers").add_argument("--openlvi", action="store_true")
    for action in ("export-json", "export-csv"):
        sub.add_parser(action).add_argument("output", type=Path)
    sub.add_parser("monitor").add_argument("--history", type=Path)
    api = sub.add_parser("serve")
    api.add_argument("--history", type=Path)
    api.add_argument("--devices", type=Path, help="JSON array of ThermiaDriver keyword arguments")
    api.add_argument("--api-port", type=int, default=8766)
    args = parser.parse_args()
    logging.basicConfig(filename=args.log, level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    try:
        driver = ThermiaDriver(args.host, args.port, args.unit, site=args.site, device=args.device, profile=args.profile)
        if args.action == "monitor":
            history = History(args.history)

            def display(result):
                history.add(result)
                print_screen(driver, result)

            poll(driver, monitor_keys(driver), Event(), display)
            return 0
        if args.action == "serve":
            drivers = [ThermiaDriver(**item) for item in json.loads(args.devices.read_text())] if args.devices else [driver]
            if not drivers:
                raise ValueError("At least one device required")
            serve(drivers, History(args.history), args.api_port)
            return 0
        if args.action == "registers":
            profile = driver.profile
            if args.openlvi:
                profile = {"registers": [
                    {"key": r["key"], "name": r["label"], "address": r["address"] + 1,
                     "kind": "s16" if r["type"] == "int16" else "u16",
                     "area": "input" if r["fc"] == 4 else "holding",
                     "decimals": {1: 0, 10: 1, 100: 2}[r["scale"]],
                     "unit": r["unit"] or None, "writable": False}
                    for r in driver.profile["registers"] if r["monitor"] and r["fc"] in (3, 4)
                ]}
            print(json.dumps(profile, ensure_ascii=False, indent=2))
            return 0
        if args.action == "discover":
            result = endpoint(driver)
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return 0 if result["modbus"]["modbus_responded"] else 1
        keys = VIEWS.get(args.action)
        if args.action == "temperatures":
            keys = {r["key"] for r in driver.profile["registers"] if r["unit"] == "°C"}
        result = driver.snapshot(keys, isolate=args.action == "scan")
        if args.action == "export-csv":
            with args.output.open("w", encoding="utf-8", newline="") as stream:
                export_csv(driver, result, stream)
        elif args.action == "export-json":
            args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        else:
            print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0 if result["online"] else 1
    except KeyboardInterrupt:
        return 0
    except (OSError, ValueError, TypeError) as exc:
        LOGGER.error("%s", exc)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
