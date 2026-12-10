#!/usr/bin/env python3
"""Read-only Ouman EH-201/V service commands."""
from __future__ import annotations

import argparse
from contextlib import ExitStack
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent / "custom_components" / "openlvi"))
from ouman_native.profile import controller_time
from ouman_native.serial_client import (
    Client, IO_ERRORS, ScanInterrupted, port_candidates, resolve_port,
)


def dump(value, output=None):
    rendered = json.dumps(value, ensure_ascii=False, indent=2)
    if output is None:
        print(rendered)
    else:
        with output.open("x", encoding="utf-8") as file:
            print(rendered, file=file)
        print(output, file=sys.stderr)


def alarms(snapshot):
    return {"sensor_faults": snapshot["sensor_faults"],
            "status_word": snapshot["points"]["status_word"]["value"],
            "controller_alarms": None, "controller_alarm_history": None}


def command(args, client):
    if args.action == "detect":
        candidates = [p.device for p in port_candidates()]
        result = {"ftdi_candidates": candidates}
        try:
            result["selected_port"] = resolve_port(args.port)
            result["device"] = client.identify().public()
        except IO_ERRORS as error:
            result["error"] = str(error)
        dump(result, args.output)
        return int("error" in result)
    if args.action == "info":
        result = client.identify().public()
        try:
            result["controller_local_time"] = controller_time(client.read(2))
        except IO_ERRORS as error:
            result["clock_error"] = str(error)
        dump(result, args.output)
    elif args.action == "read":
        client.identify()
        if args.ids:
            result = {}
            for address in dict.fromkeys(args.ids):
                try:
                    result[address] = {"payload": client.read(address).hex(" ").upper()}
                except IO_ERRORS as error:
                    result[address] = {"error": str(error)}
        else:
            result = client.snapshot()
        dump(result, args.output)
    elif args.action == "scan":
        try:
            records = client.sweep(args.start, args.end)
        except ScanInterrupted as error:
            dump({"complete": False, "reason": str(error), "records": error.records,
                  "diagnostics": client.diagnostics()}, args.output)
            return 2
        dump({"complete": True, "records": records, "diagnostics": client.diagnostics()}, args.output)
    elif args.action == "live":
        for sample in live(client, args.interval, args.samples):
            print(json.dumps(sample, ensure_ascii=False), flush=True)
    elif args.action == "alarms":
        dump(alarms(client.snapshot()), args.output)
    elif args.action == "backup":
        result = client.backup()
        dump(result, args.output)
        return int(bool(result["errors"]))
    elif args.action == "diagnostics":
        if args.passive:
            count = client.passive(args.passive)
            dump({"passive_bytes": count, **client.diagnostics()}, args.output)
        else:
            snapshot = client.snapshot()
            dump({**client.diagnostics(), **snapshot}, args.output)
    return 0


def live(client, interval, samples):
    count = 0
    retry = 1.0
    while not samples or count < samples:
        stamp = datetime.now(timezone.utc).isoformat()
        try:
            snapshot = client.snapshot()
        except IO_ERRORS as error:
            yield {"time": stamp, "available": False, "error": str(error), **client.diagnostics()}
            if samples:
                count += 1
            if not samples or count < samples:
                time.sleep(retry)
            retry = min(30.0, retry * 2)
        else:
            yield {"time": stamp, "available": True, **snapshot, "serial_stats": dict(client.stats)}
            count += 1
            retry = 1.0
            if not samples or count < samples:
                time.sleep(interval)


def parse_id(value):
    address = int(value, 16 if value.lower().startswith("0x") else 10)
    if not 0 <= address <= 255:
        raise argparse.ArgumentTypeError("Use an ID in 0..255")
    return address


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", default="auto", help="Local port or auto (one FT232R adapter)")
    parser.add_argument("--log", type=Path, help="Append timestamped serial HEX to this local file")
    parser.add_argument("--output", type=Path, help="Write JSON to a new file")
    sub = parser.add_subparsers(dest="action", required=True)
    for name in ("detect", "info", "alarms", "backup"):
        sub.add_parser(name)
    read = sub.add_parser("read")
    read.add_argument("ids", type=parse_id, nargs="*")
    scan = sub.add_parser("scan")
    scan.add_argument("--start", type=parse_id, default=0)
    scan.add_argument("--end", type=parse_id, default=255)
    live_parser = sub.add_parser("live")
    live_parser.add_argument("--interval", type=float, default=5)
    live_parser.add_argument("--samples", type=int, default=0, help="0 runs until interrupted")
    diagnostic = sub.add_parser("diagnostics")
    diagnostic.add_argument("--passive", type=int, metavar="SECONDS")
    args = parser.parse_args()
    if args.action == "live" and not (2 <= args.interval <= 300 and args.samples >= 0):
        parser.error("Use a live interval of 2–300 seconds and a nonnegative sample count")
    if args.action == "live" and args.output:
        parser.error("Live sends snapshots to stdout")
    if args.action == "diagnostics" and args.passive is not None and not 1 <= args.passive <= 600:
        parser.error("Use a passive duration of 1–600 seconds")
    try:
        with ExitStack() as stack:
            trace = None
            if args.log:
                log = stack.enter_context(args.log.open("a", encoding="utf-8", buffering=1))

                def trace(timestamp, direction, data, address):
                    print(timestamp, direction, data.hex(" ").upper(),
                          f"id={address}" if address is not None else "", file=log)

            client = stack.enter_context(Client(args.port, trace=trace))
            return command(args, client)
    except KeyboardInterrupt:
        return 130
    except (OSError, ValueError) as error:
        print(str(error), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
