"""Read-only EMMY COM probe and register monitor for NIBE F1355."""
import argparse
import array
from datetime import datetime
import fcntl
import json
from pathlib import Path
import re
import signal
import subprocess
import termios
import time

import serial

PORT = "/dev/cu.usbmodem0123456789AF1"
CRLF = b"\r\n"
REGISTERS = (40004, 40015, 40016, 40071, 40152, 43005, 43009, 45001)
SETTINGS = (47007, 47011)
COMMANDS = (
    (b"RV", rb"[0-9]+, *[0-9]+, *[0-9]+"),
    (b"b", rb"[0-9]+, *version: *[^,\r\n]+, *[^,\r\n]+"),
)


def interrupted(signum, frame):
    raise InterruptedError(f"Signal {signum}")


def run(log, registers, device):
    def record(event, data=b"", **details):
        entry = dict(time=datetime.now().astimezone().isoformat(timespec="milliseconds"),
                     event=event, ascii=data.decode("ascii", "backslashreplace"),
                     hex=data.hex(" ").upper(), **details)
        print(json.dumps(entry), file=log, flush=True)

    def send(data):
        record("TX_ATTEMPT", data)
        count = port.write(data)
        record("TX", data[:count])
        if count != len(data):
            raise OSError("Incomplete serial write")

    def exchange(command, pattern):
        started = time.monotonic()
        send(command + CRLF)
        deadline = started + 3
        first_byte_ms = None
        reply = bytearray()
        try:
            while time.monotonic() < deadline and len(reply) < 256:
                chunk = port.read(1)
                if chunk and first_byte_ms is None:
                    first_byte_ms = round((time.monotonic() - started) * 1000, 3)
                reply.extend(chunk)
                if reply.endswith(CRLF):
                    break
        finally:
            record("RX", bytes(reply), command=command.decode("ascii"),
                   first_byte_ms=first_byte_ms,
                   elapsed_ms=round((time.monotonic() - started) * 1000, 3))
        if not reply.endswith(CRLF):
            raise ValueError(f"{command!r}: missing or incomplete CRLF reply")
        if not re.fullmatch(pattern, reply[:-2]):
            raise ValueError(f"{command!r}: unexpected reply")
        return reply[:-2].decode("ascii")

    port = serial.Serial(baudrate=115200, timeout=0.05, write_timeout=1,
                         exclusive=True)
    port.port = device
    try:
        devices = [str(path) for path in (Path(device), Path(device.replace("/cu.", "/tty.")))
                   if path.exists()]
        if not devices:
            raise OSError(f"Missing serial port {device}")
        holders = subprocess.run(["/usr/sbin/lsof", "-nP", *devices],
                                 capture_output=True, text=True, timeout=5)
        if holders.returncode != 1 or holders.stderr:
            raise OSError(f"Port in use or lsof failed: {holders.stdout}{holders.stderr}")
        port.open()
        fcntl.ioctl(port.fileno(), termios.TIOCEXCL)
        port.dtr = True
        port.rts = True
        record("ARMED")
        time.sleep(0.2)
        version, identity = (exchange(command, pattern) for command, pattern in COMMANDS)
        if identity.rsplit(",", 1)[-1].strip() != "F1355-28":
            raise ValueError(f"Unexpected model: {identity}")
        values = {}
        for start in range(0, len(registers), 9):
            batch = registers[start:start + 9]
            command = "RI " + " ".join(map(str, batch))
            pattern = (
                rb" *-?[0-9]+" + rb"(?: +-?[0-9]+)" * (len(batch) - 1) + rb" *"
            )
            reply = exchange(command.encode("ascii"), pattern)
            values.update(zip(map(str, batch), map(int, reply.split())))
        return dict(time=datetime.now().astimezone().isoformat(timespec="milliseconds"),
                    version=version, identity=identity, values=values)
    except BaseException as exc:
        record("ERROR", error=str(exc), type=type(exc).__name__)
        raise
    finally:
        if port.is_open:
            # Defer ordinary interrupts during the final control-line transition.
            signals = (signal.SIGINT, signal.SIGTERM, signal.SIGHUP)
            previous_handlers = {sig: signal.signal(sig, signal.SIG_IGN) for sig in signals}
            try:
                port.rts = False
                send(CRLF)
                deadline = time.monotonic() + 1
                pending = array.array("i", [0])
                while True:
                    fcntl.ioctl(port.fileno(), termios.TIOCOUTQ, pending, True)
                    if pending[0] == 0:
                        break
                    if time.monotonic() >= deadline:
                        raise TimeoutError("Disarm output did not drain")
                    time.sleep(0.01)
                time.sleep(0.1)
                record("DISARM_SENT")
            except Exception as exc:
                record("DISARM_UNCONFIRMED", error=str(exc))
                raise
            finally:
                try:
                    port.close()
                    record("CLOSED")
                finally:
                    for sig, handler in previous_handlers.items():
                        signal.signal(sig, handler)


def compare(before_path, after_path):
    before, after = (json.loads(path.read_text()) for path in (before_path, after_path))
    for key in ("version", "identity"):
        if before[key] != after[key]:
            raise ValueError(f"Snapshots differ in {key}")
    if before["values"].keys() != after["values"].keys():
        raise ValueError("Snapshots have different registers")
    if datetime.fromisoformat(before["time"]) >= datetime.fromisoformat(after["time"]):
        raise ValueError("AFTER must be later than BEFORE")
    return {"before": before["time"], "after": after["time"],
            "registers": {reg: {"before_raw": old, "after_raw": after["values"][reg],
                                "delta_raw": after["values"][reg] - old}
                          for reg, old in before["values"].items()}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", default=PORT)
    parser.add_argument("--output-dir", type=Path, default=Path(__file__).resolve().parent)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--watch", type=int, metavar="SAMPLES")
    modes.add_argument("--snapshot", choices=("BEFORE", "AFTER"))
    modes.add_argument("--compare", type=Path, nargs=2, metavar=("BEFORE", "AFTER"))
    parser.add_argument("--interval", type=float, default=5)
    args = parser.parse_args()
    if args.watch is not None and (args.watch < 1 or not 1 <= args.interval < float("inf")):
        parser.error("--watch requires a positive sample count and an interval of at least one second")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    if args.compare:
        result = compare(*args.compare)
        path = args.output_dir / f"EMMY_DIFF_{stamp}.json"
        with path.open("x", encoding="utf-8") as output:
            json.dump(result, output, indent=2)
        print(path)
        return
    for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(sig, interrupted)
    registers = REGISTERS + SETTINGS if args.snapshot else REGISTERS
    log_path = args.output_dir / f"EMMY_TX_RX_{stamp}.jsonl"
    print(log_path, flush=True)
    with log_path.open("x", encoding="utf-8") as log:
        for index in range(args.watch or 1):
            if index:
                time.sleep(args.interval)
            result = run(log, registers, args.port)
            print(json.dumps(result), flush=True)
    if args.snapshot:
        path = args.output_dir / f"EMMY_{args.snapshot}_{stamp}.json"
        with path.open("x", encoding="utf-8") as output:
            json.dump(result, output, indent=2)
        print(path)


if __name__ == "__main__":
    main()
