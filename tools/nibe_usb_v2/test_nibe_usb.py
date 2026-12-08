import io
from contextlib import redirect_stderr
from http.server import HTTPServer
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import urlopen

from nibe_usb_driver import Console, ProtocolError, identity_session
from nibe_usb_live import decode, handler_for, register_map, snapshot
from nibe_usb_simulator import Simulator


class FakeSerial:
    def __init__(self, reply):
        self.events = []
        self.is_open = False
        self.dtr = False
        self.rts = False
        self.reply = io.BytesIO(reply)
        self.out_waiting = 0

    def open(self):
        self.events.append("open")
        self.is_open = True

    def fileno(self):
        return 42

    def write(self, payload):
        self.events.append((self.rts, payload))
        return len(payload)

    def read(self, size):
        return self.reply.read(size)

    def close(self):
        self.events.append("close")
        self.is_open = False


def fake_rts(port, value):
    port.rts = value
    port.events.append(("rts", value))


class DriverTests(unittest.TestCase):
    def test_simulated_exchange(self):
        device = Simulator()
        client = Console(device.exchange)
        self.assertEqual(client.identity()["product"], "F1355-28")
        self.assertEqual(client.version(), (9445, 25, 0))
        values = client.temperatures()
        self.assertEqual(len(values), 28)
        self.assertEqual(values[:5], [4.2, 32, 27.1, None, None])
        self.assertEqual(client.registers([40004, 40016]), {40004: 42, 40016: -15})
        self.assertEqual(device.calls, [b"b\r\n", b"RV\r\n", b"RT 1\r\n",
                                        b"RI 40004 40016\r\n"])

    def test_reject_bad_requests_and_quarantine_bad_reply(self):
        calls = []

        def exchange(line):
            calls.append(line)
            return b"42 43\r\n"

        client = Console(exchange)
        for ids in ([1], ["40004\r\nWI 40004 0"], [40004, 40004], [True]):
            with self.assertRaises(ValueError):
                client.registers(ids)
        self.assertEqual(calls, [])
        with self.assertRaises(ProtocolError):
            client.registers([40004])
        with self.assertRaises(ProtocolError):
            client.identity()
        self.assertEqual(calls, [b"RI 40004\r\n"])

    def test_invalid_framing(self):
        for frame in (b"9445, 25, 0\n", b"9445, 25, 0\r\n\r\n", b"0"*512+b"\r\n"):
            with self.subTest(frame=frame[:32]), self.assertRaises(ProtocolError):
                Console(lambda _: frame).version()

    @patch("nibe_usb_driver.fcntl.ioctl")
    @patch("nibe_usb_driver.time.sleep")
    def test_hardware_sequence_and_cleanup_on_bad_reply(self, sleep, ioctl):
        for reply in (b"1, version: 9445, F1355-28\r\n", b"malformed\r\n"):
            with self.subTest(reply=reply):
                port = FakeSerial(reply)
                if reply.startswith(b"1"):
                    self.assertEqual(identity_session(port, fake_rts)["firmware"], "9445")
                else:
                    with self.assertRaises(ProtocolError):
                        identity_session(port, fake_rts)
                self.assertEqual(port.events, [
                    "open", ("rts", True), (True, b"b\r\n"),
                    ("rts", False), (False, b"\r\n"), "close",
                ])

    @patch("nibe_usb_driver.fcntl.ioctl")
    @patch("nibe_usb_driver.time.sleep")
    def test_disarm_failure_has_no_retry(self, sleep, ioctl):
        port = FakeSerial(b"1, version: 9445, F1355-28\r\n")

        def failed_disarm(serial, value):
            if not value:
                raise OSError("no RTS")
            fake_rts(serial, value)

        with self.assertRaisesRegex(ProtocolError, "Disarm unverified"):
            identity_session(port, failed_disarm)
        self.assertEqual(port.events, ["open", ("rts", True), (True, b"b\r\n"), "close"])


class ScadaTests(unittest.TestCase):
    def test_scale_and_signed_range(self):
        meta = dict(unit="°C", size="s16", factor="10", title="Temperature")
        self.assertEqual(decode(-21, meta)["value"], -2.1)
        self.assertIsNone(decode(-32768, meta)["value"])
        with self.assertRaises(ValueError):
            decode(32768, meta)

    def test_api_uses_simulator_and_rejects_post(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "map.csv"
            sim = Simulator()
            path.write_text("id,title,size,factor,unit\n" + "".join(
                f"{n},test,s16,10,°C\n" for n in sim.values), encoding="utf-8")
            client = Console(sim.exchange)
            data = snapshot(client, client.identity(), register_map(path))
        with HTTPServer(("127.0.0.1", 0), handler_for({"latest": data})) as server:
            t = threading.Thread(target=server.serve_forever)
            t.start()
            try:
                url = f"http://127.0.0.1:{server.server_port}/api/v1/snapshot"
                with redirect_stderr(io.StringIO()):
                    with urlopen(url, timeout=2) as reply:
                        body = json.load(reply)
                    with self.assertRaises(HTTPError) as error:
                        urlopen(url, data=b"command", timeout=2)
                self.assertEqual(error.exception.code, 501)
                self.assertEqual(body["source"], "simulator")
                self.assertEqual(body["values"]["40004"]["value"], 4.2)
            finally:
                server.shutdown()
                t.join()


if __name__ == "__main__":
    unittest.main()
