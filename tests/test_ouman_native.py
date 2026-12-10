"""Regression cases for native Ouman framing, transport, and profile."""
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "custom_components" / "openlvi"))
from ouman_native.health import HealthWindow
from ouman_native.profile import EH201V, controller_time, identity, profile_values, sensor_faults
from ouman_native.protocol import ProtocolError, Rejected, checksum, read_request, read_response
from ouman_native.serial_client import Client, ScanInterrupted
from ouman_native.write_research import MODEL, compare_panel_captures

FIXTURE = Path(__file__).with_name("fixtures") / "ouman_eh201v" / "frames.json"
FRAMES = {
    (row["id"], row["status_byte"]): bytes.fromhex(row["rx"])
    for row in json.loads(FIXTURE.read_text())["frames"]
}


class Port:
    """Serial methods needed by the test exchange."""
    def __init__(self, response):
        self.queue = bytearray()
        self.response = response
        self.closed = False
        self.writes = []

    @property
    def in_waiting(self):
        return min(3, len(self.queue))

    def read(self, size):
        data = bytes(self.queue[:size])
        del self.queue[:size]
        return data

    def write(self, request):
        self.writes.append(request)
        self.queue.extend(self.response(request))
        return len(request)

    def close(self):
        self.closed = True


class NativeTests(unittest.TestCase):
    def test_request_and_checksum(self):
        self.assertEqual(read_request(24), bytes.fromhex("02 81 02 00 18 9B"))
        self.assertEqual(read_request(255), bytes.fromhex("02 81 02 00 FF 82"))
        self.assertEqual(checksum(bytes.fromhex("06 04 00 18 86 5A")), 2)
        for value in (True, -1, 256, "1"):
            with self.assertRaises(ValueError):
                read_request(value)

    def test_identity_and_unsupported_controller(self):
        payload = read_response(FRAMES[1, 6], 1)
        device = identity(payload)
        self.assertEqual(device.public(), {"model": "EH-201/V", "firmware": "1.28",
                                           "build_date": "Oct 15 07"})
        self.assertEqual(device.serial_number, 0)
        with self.assertRaisesRegex(ProtocolError, "Unsupported"):
            identity(payload[:4] + b"201L" + payload[8:])

    def test_decoded_physical_measurements(self):
        blocks = {idx: read_response(FRAMES[idx, 6], idx) for idx in EH201V.addresses}
        points = profile_values(EH201V, blocks)
        self.assertEqual(points["dhw_valve_position"]["value"], 30)
        self.assertEqual(points["status_word"]["value"], 0xFE03)
        self.assertEqual(points["dhw_supply"]["quality"], "sensor_fault_marker")
        self.assertEqual(points["dhw_return"]["quality"], "zero_ambiguous")
        self.assertTrue(points["digital_input_1"]["value"])
        self.assertFalse(points["relay_1"]["value"])
        self.assertIs(sensor_faults(EH201V, points)["dhw_return_fault"], None)
        self.assertTrue(sensor_faults(EH201V, points)["dhw_supply_fault"])
        good = profile_values(EH201V, {24: bytes.fromhex("15 7C"), 25: bytes.fromhex("FF 9C")})
        self.assertEqual(good["dhw_supply"]["value"], 55)
        self.assertEqual(good["dhw_return"]["value"], -1)
        self.assertIs(good["relay_1"]["value"], None)

    def test_status_variants_and_rejections(self):
        for addr, code in ((0, 5), (58, 1)):
            with self.assertRaises(Rejected):
                read_response(FRAMES[addr, code], addr)
        self.assertEqual(read_response(FRAMES[24, 2], 24, alternate_status=2),
                         read_response(FRAMES[24, 6], 24))
        for status in (2, 0x2E):
            with self.assertRaisesRegex(ProtocolError, "status"):
                read_response(FRAMES[24, status], 24)
        with self.assertRaisesRegex(ProtocolError, "status"):
            read_response(FRAMES[24, 0x2E], 24, alternate_status=2)

    def test_bad_checksum_address_truncation_and_empty(self):
        frame = FRAMES[24, 6]
        for invalid, match in (
            (frame[:-1] + b"\x00", "checksum"),
            (frame[:5], "length"),
            (bytes.fromhex("02 06 02 00 18 20"), "no data"),
        ):
            with self.assertRaisesRegex(ProtocolError, match):
                read_response(invalid, 24)
        with self.assertRaisesRegex(ProtocolError, "ID differs"):
            read_response(frame, 25)

    def test_clock(self):
        self.assertEqual(controller_time(bytes.fromhex("07 E8 02 1D 17 3B 3A")),
                         "2024-02-29T23:59:58")
        with self.assertRaises(ProtocolError):
            controller_time(bytes.fromhex("07 E8 02 1E 17 3B 3A"))

    def test_transport_handles_echo_fragments_and_updates_stats(self):
        client = Client(trace=lambda *args: seen.append(args))
        seen = []
        port = Port(lambda request: request + FRAMES[24, 2])
        with patch.object(client, "open", return_value=port), patch(
                "ouman_native.serial_client.sleep"):
            client._next_request = 0
            self.assertEqual(client.read(24), bytes.fromhex("86 5A"))
        self.assertEqual(client.stats["alternate_status"], 1)
        self.assertEqual(client.stats["accepted"], 1)
        self.assertEqual(client.stats["unexpected_rx_bytes"], 6)
        self.assertEqual(sum(len(x[2]) for x in seen if x[1] == "RX"), 14)
        self.assertEqual(port.writes, [read_request(24)])

    def test_transport_timeout_then_recovers(self):
        client = Client(timeout=0.005)
        first = Port(lambda _: b"")
        next_port = Port(lambda _: FRAMES[1, 6])

        def opened(port):
            client.port = port
            client._next_request = 0
            return port

        with patch.object(client, "open", side_effect=lambda: opened(first)):
            with self.assertRaises(TimeoutError):
                client.snapshot()
        self.assertTrue(first.closed)
        self.assertEqual(client.stats["timeouts"], 1)
        client.timeout = 0.2
        with patch.object(client, "open", side_effect=lambda: opened(next_port)):
            self.assertEqual(client.identify().firmware, "1.28")
        client.close()
        self.assertTrue(next_port.closed)

    def test_sweep_stops_after_three_unexpected_responses(self):
        client = Client()
        client.profile = EH201V
        with patch.object(client, "identify"), patch.object(
                client, "read", side_effect=[b"ref", Rejected(), ProtocolError(),
                                             TimeoutError(), ProtocolError()]):
            with self.assertRaises(ScanInterrupted) as result:
                client.sweep()
        self.assertEqual([row["status"] for row in result.exception.records],
                         ["rejected", "error", "error", "error"])

    def test_health_does_not_count_across_missing_measurements(self):
        health = HealthWindow()
        def sample(temperature, position):
            health.add({"points": {"dhw_supply": {"value": temperature},
                                   "dhw_valve_position": {"value": position}}})
        sample(None, 29)
        health.gap()
        sample(None, 32)
        self.assertEqual(health.report(), {})
        sample(50.0, 38)
        sample(51.0, 34)
        sample(52.0, 30)
        report = health.report()
        self.assertEqual(report["dhw_temperature"]["mean_c"], 51)
        self.assertEqual(report["reported_valve_position"]["changes"], 3)
        self.assertEqual(report["reported_valve_position"]["direction_reversals"], 1)

class WriteResearchTests(unittest.TestCase):
    def setUp(self):
        capture = json.loads((ROOT / "research" / "ouman-eh201v" /
                              "ouman_eh201v_device_backup.json").read_text())
        self.original = bytes.fromhex(capture["settings_blocks"]["16"])
        self.changed = self.original[:1] + (510).to_bytes(2, "big") + self.original[3:]

    def capture(self, block, device=None, errors=None):
        return {"device": MODEL.copy() if device is None else device,
                "settings_blocks": {"16": block.hex()},
                "errors": {} if errors is None else errors}

    def compare(self, a, b, c):
        return compare_panel_captures(a, b, c, 500, 510)

    def test_candidate_offline_frame_preserves_other_bytes(self):
        result = self.compare(self.capture(self.original), self.capture(self.changed),
                              self.capture(self.original))
        frame = bytes.fromhex(result["candidate_frame_offline"])
        self.assertEqual(frame[:5], bytes.fromhex("02 82 21 00 10"))
        self.assertEqual(frame[5:-1], self.changed)
        self.assertEqual(frame[-1], checksum(frame[1:-1]))
        self.assertEqual(len(frame), 37)
        self.assertFalse(result["transmit_allowed"])
        self.assertFalse(result["hardware_write_verified"])
        self.assertEqual(bytes.fromhex(result["restoration_frame_offline"])[5:-1], self.original)

    def test_rejects_unrestored_baseline_and_unrelated_mutation(self):
        with self.assertRaisesRegex(ValueError, "not restored"):
            self.compare(self.capture(self.original), self.capture(self.changed),
                         self.capture(self.changed))
        unrelated = self.changed[:-1] + bytes((self.changed[-1] ^ 1,))
        with self.assertRaisesRegex(ValueError, "outside"):
            self.compare(self.capture(self.original), self.capture(unrelated),
                         self.capture(self.original))

    def test_rejects_wrong_model_errors_length_and_range(self):
        a, b = self.capture(self.original), self.capture(self.changed)
        for invalid in (self.capture(self.original, device=MODEL | {"firmware": "1.29"}),
                        self.capture(self.original, errors={"16": "timeout"}),
                        self.capture(self.original[:-1])):
            with self.assertRaises(ValueError):
                self.compare(invalid, b, a)
        for target in (True, 520, 510.0):
            with self.assertRaises(ValueError):
                compare_panel_captures(a, b, a, 500, target)

    def test_rejects_no_change(self):
        a = self.capture(self.original)
        with self.assertRaises(ValueError):
            self.compare(a, a, a)


if __name__ == "__main__":
    unittest.main()
