"""Simulate Modbus frames over a local socket pair without network access."""
import socket
import struct
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from thermia_analysis import analyze
from thermia_flight_recorder import CATALOG, Reader, database, detect_map, report, samples, save, scan_points
from thermia_readonly import read, read_exact


class DiagnosticsTest(unittest.TestCase):
    def frame(self, fc, address, count, response, receive):
        client, server = socket.socketpair()
        with client, server:
            client.settimeout(1)
            server.settimeout(1)
            requests = []

            def serve():
                request = read_exact(server, 12)
                requests.append(request)
                tid, _, _, unit = struct.unpack(">HHHB", request[:7])
                server.sendall(struct.pack(">HHHB", tid, 0, len(response) + 1, unit))
                server.sendall(response)

            worker = threading.Thread(target=serve)
            worker.start()
            try:
                result = receive(client)
            finally:
                worker.join()
            self.assertEqual(len(requests), 1)
            self.assertEqual(requests[0][7:], struct.pack(">BHH", fc, address, count))
            return result

    def test_allowed_functions(self):
        for fc in range(1, 5):
            pdu = bytes([fc, 1, 1]) if fc <= 2 else bytes([fc, 2, 0, 1])
            with self.subTest(fc=fc):
                self.assertEqual([1], self.frame(fc, 14, 1, pdu,
                                                lambda client: read(client, 1, 65, fc, 14)))

    def test_write_never_reaches_socket(self):
        for fc in (0, 5, 6, 15, 16, 22, 23, 43):
            with self.subTest(fc=fc), self.assertRaises(ValueError):
                read(None, 1, 1, fc, 0)

    def test_little_word_first_energy(self):
        point = next(point for point in CATALOG if point[2] == "meter_energy")

        def receive(client):
            reader = Reader("unused", 502, 1)
            with patch("thermia_flight_recorder.socket.create_connection", return_value=client):
                return reader.sample(point)

        row = self.frame(4, 83, 2, bytes([4, 4, 0, 5, 0, 1]), receive)
        self.assertEqual(row["raw"], "0005:0001")
        self.assertEqual(row["value"], 6554.1)

    def test_illegal_address_preserves_missing_data(self):
        def receive(client):
            reader = Reader("unused", 502, 1)
            reader.sock = client
            return reader.sample((2, 75, "inverter_communication_alarm", 1, False, ""))

        row = self.frame(2, 75, 1, bytes([130, 2]), receive)
        self.assertEqual(row["quality"], "exception 2")
        self.assertIsNone(row["value"])

    def test_firmware_map_detection(self):
        reader = Reader("unused", 502, 1)
        for major, minor, expected in ((12, 1, "12"), (17, 1, "17.1"), (13, 0, None)):
            rows = [{"quality": "response_received", "value": v} for v in (major, minor)]
            with self.subTest(major=major, minor=minor), patch.object(reader, "sample", side_effect=rows):
                if expected is None:
                    with self.assertRaises(ValueError):
                        detect_map(reader)
                else:
                    self.assertEqual(detect_map(reader), expected)

    def test_index_counts(self):
        for version, count in (("10", 412), ("12", 445), ("14", 455), ("17.1", 484)):
            points = list(scan_points(version))
            self.assertEqual(len({p[:2] for p in points}), count)

    def test_separate_event_types_and_export_window(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            db = database(path / "data.sqlite")
            try:
                def store(stamp, value, quality):
                    save(db, {"time": stamp, "fc": 2, "address": 75,
                              "name": "inverter_communication_alarm", "raw": None,
                              "value": value, "unit": "", "quality": quality, "latency_ms": 1})
                store(199, 0, "response_received")
                store(200, 0, "response_received")
                store(2000, 1, "response_received")
                store(2100, 1, "response_received")
                store(2200, None, "transport_error")
                store(2201, None, "transport_error")
                store(2900, 0, "response_received")
                store(2901, 0, "response_received")
                event_names = [r["name"] for r in db.execute("SELECT * FROM events ORDER BY id")]
                self.assertEqual(event_names, ["inverter_communication_alarm", "transport_error"])
                self.assertEqual([r["time"] for r in samples(db, 1)], [200, 2000, 2100, 2200, 2201, 2900])
                report(db, 1, path / "event.html")
                self.assertIn("LVIS Turku Tiimi", (path / "event.html").read_text())
            finally:
                db.close()

    def test_missing_data_does_not_make_health_look_perfect(self):
        self.assertIsNone(analyze([])["alarm_score_percent"])
        row = {"name": "inverter_communication_alarm", "value": 1, "quality": "response_received"}
        result = analyze([row])
        self.assertEqual(result["alarm_score_percent"], 0)
        self.assertEqual(result["alarm_coverage"]["available"], 1)


if __name__ == "__main__":
    unittest.main()
