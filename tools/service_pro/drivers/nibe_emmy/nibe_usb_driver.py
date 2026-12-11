"""Read-only EMMY COM research client. Physical mode is identity-only."""
import argparse
import array
import fcntl
import json
import re
import signal
import subprocess
import sys
import termios
import time

CRLF = b"\r\n"
REGISTER_IDS = (40004, 40015, 40016, 40071, 40152, 43005, 43009, 43091, 43136, 45001)
IDENTITY = re.compile(rb"([0-9]{1,3}), version:[ ]*([0-9]+[A-Za-z0-9.-]*),[ ]*(F[A-Za-z0-9 .-]{1,35})")
VERSION = re.compile(rb"([0-9]+),[ ]*([0-9]+),[ ]*([0-9]+)")
INTEGER = rb"-?[0-9]{1,10}"
MAX_REPLY = 512


class ProtocolError(RuntimeError):
    pass


class Console:
    def __init__(self, exchange):
        self._exchange = exchange
        self._failed = False

    def _read(self, line, pattern):
        if self._failed:
            raise ProtocolError("Session stopped after a failed exchange")
        if len(line) > 61:
            raise ValueError("Command exceeds the documented console limit")
        try:
            frame = self._exchange(line + CRLF)
            if not isinstance(frame, bytes) or len(frame) > MAX_REPLY or not frame.endswith(CRLF):
                raise ProtocolError("Expected one bounded CRLF-terminated reply")
            result = re.fullmatch(pattern, frame[:-2])
            if not result:
                raise ProtocolError("Unexpected reply format")
            return result
        except BaseException:
            self._failed = True
            raise

    def identity(self):
        brand, firmware, product = self._read(b"b", IDENTITY).groups()
        return dict(brand=int(brand), firmware=firmware.decode(),
                    product=product.decode().strip())

    def version(self):
        return tuple(map(int, self._read(b"RV", VERSION).groups()))

    def temperatures(self):
        result = self._read(b"RT 1", rb"(" + INTEGER + rb"(?:;" + INTEGER + rb"){27});?")
        values = list(map(int, result[1].split(b";")))
        if any(not -32768 <= n <= 32767 for n in values):
            self._failed = True
            raise ProtocolError("Temperature outside signed 16-bit range")
        return [None if n in (-32768, -32767) else n / 10 for n in values]

    def registers(self, ids):
        ids = tuple(ids)
        if (not 1 <= len(ids) <= 9 or len(set(ids)) != len(ids)
                or any(type(n) is not int or n not in REGISTER_IDS for n in ids)):
            raise ValueError("Use 1–9 distinct reviewed F1355 register IDs")
        line = b"RI " + b" ".join(str(n).encode("ascii") for n in ids)
        pattern = rb"(" + INTEGER + (rb" +" + INTEGER) * (len(ids) - 1) + rb") *"
        values = map(int, self._read(line, pattern)[1].split())
        return dict(zip(ids, values))


def hardware_identity():
    """Execute one identity request after the operator has authorized hardware mode."""
    from serial import Serial
    from serial.tools.list_ports import comports

    if sys.platform != "darwin":
        raise RuntimeError("Physical identity mode is currently macOS-only")
    matches = [p.device for p in comports()
               if (p.vid, p.pid, p.product) == (0x03EB, 0x6119, "NIBE EMMY COM")
               and p.device.startswith("/dev/cu.usbmodem")]
    if len(matches) != 1:
        raise RuntimeError("Expected exactly one matching macOS EMMY COM TTY")
    port = matches[0]
    check = subprocess.run(["lsof", "-t", port, port.replace("/cu.", "/tty.")],
                           capture_output=True, check=False)
    if check.returncode not in (0, 1) or check.stdout or check.stderr:
        raise RuntimeError("Could not establish that the TTY is free")
    connection = Serial(baudrate=115200, timeout=0.1, write_timeout=1, exclusive=True)
    connection.rts = False
    connection.dtr = False
    connection.port = port
    return identity_session(connection)


def set_rts(connection, enabled):
    connection.rts = enabled
    flags = array.array("i", [0])
    fcntl.ioctl(connection.fileno(), termios.TIOCMGET, flags, True)
    if bool(flags[0] & termios.TIOCM_RTS) != enabled:
        raise ProtocolError("TTY did not report the requested RTS state")


def identity_session(connection, rts=set_rts):
    """Single-command session. No retries, reconnects or USB reset."""
    sent = False

    def exchange(payload):
        nonlocal sent
        if sent or payload != b"b\r\n":
            raise ValueError("Physical transport accepts exactly one identity request")
        sent = True
        if connection.write(payload) != len(payload):
            raise ProtocolError("Incomplete identity write")
        deadline = time.monotonic() + 3
        reply = bytearray()
        while time.monotonic() < deadline and len(reply) < MAX_REPLY:
            reply.extend(connection.read(1))
            if reply.endswith(CRLF):
                return bytes(reply)
        raise ProtocolError("Identity response timed out or exceeded the size limit")

    try:
        connection.open()
        try:
            # Opening the TTY can itself briefly raise modem control lines.
            fcntl.ioctl(connection.fileno(), termios.TIOCEXCL)
            connection.dtr = True
            rts(connection, True)
            time.sleep(0.2)
            return Console(exchange).identity()
        finally:
            try:
                rts(connection, False)
                if connection.write(CRLF) != len(CRLF):
                    raise ProtocolError("Incomplete disarm write")
                deadline = time.monotonic() + 1
                while connection.out_waiting:
                    if time.monotonic() >= deadline:
                        raise ProtocolError("Disarm output did not drain")
                    time.sleep(0.01)
                time.sleep(0.1)
            except Exception as error:
                raise ProtocolError("Disarm unverified. Keep USB connected and avoid host reset.") from error
    finally:
        if connection.is_open:
            connection.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hardware-identity", action="store_true",
                        help="authorized, one-shot macOS b request and documented disarm")
    args = parser.parse_args()
    if args.hardware_identity:
        def stop(signum, frame):
            raise KeyboardInterrupt
        signal.signal(signal.SIGTERM, stop)
        identity = hardware_identity()
        print(json.dumps({"source": "hardware_identity", "identity": identity,
                          "f1355_9445": identity["firmware"] == "9445"
                          and identity["product"] == "F1355-28"}, indent=2))
    else:
        from nibe_usb_simulator import Simulator
        console = Console(Simulator().exchange)
        print(json.dumps({"source": "simulator", "identity": console.identity(),
                          "version": console.version()}, indent=2))


if __name__ == "__main__":
    main()
