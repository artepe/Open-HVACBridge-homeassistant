import csv
import io
import json
import os
import socket
import struct
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
from urllib.request import Request, urlopen

from waveshare_monitor import FramingError, Frames, monitor

os.environ['OPENHVAC_DATA'] = tempfile.mkdtemp(prefix='openhvac-waveshare-test-')
import service


def frame(tid, unit, pdu):
    return struct.pack('>HHHB', tid, 0, len(pdu) + 1, unit) + pdu


class MonitorTests(unittest.TestCase):
    def wire(self, peer, *, fc=3, read=True, delays=()):
        with socket.create_server(('127.0.0.1', 0)) as listener:
            listener.settimeout(4)
            config = dict(host='127.0.0.1', port=listener.getsockname()[1],
                          unit=1, fc=fc, address=100, count=2)
            events = []

            def serve():
                conn, _ = listener.accept()
                with conn:
                    conn.settimeout(4)
                    peer(conn)

            with ThreadPoolExecutor() as pool:
                server = pool.submit(serve)
                monitor(config, threading.Event(),
                        lambda event, **fields: events.append((event, fields)),
                        service.read_words, single_read=read, delays=delays)
                server.result()
            return events

    def test_fragmented_and_coalesced_mbap(self):
        a = frame(3, 1, b'\x04\x02\x00\x02')
        b = frame(4, 1, b'\x02\x01\x01')
        decoder = Frames()
        self.assertEqual(list(decoder.feed(a[:4])), [])
        self.assertEqual([x[-1] for x in decoder.feed(a[4:] + b)], [a, b])
        with self.assertRaises(FramingError):
            list(decoder.feed(bytes.fromhex('0001000100020104')))

    def test_passive_sends_no_data_or_values(self):
        def peer(conn):
            conn.sendall(frame(93, 1, b'\x04\x02\x00\x02'))
            conn.shutdown(socket.SHUT_WR)
            self.assertEqual(conn.recv(1), b'')

        events = self.wire(peer, read=False)
        self.assertEqual([e for e, _ in events], ['connecting','connected','frame','error'])
        self.assertEqual(events[2][1]['provenance'], 'unknown')
        self.assertEqual(events[2][1]['match'], 'unpaired')

    def test_all_read_functions_and_pairing(self):
        for fc in (1, 2, 3, 4):
            with self.subTest(fc=fc):
                def peer(conn):
                    raw = conn.makefile('rb').read(12)
                    tid, proto, length, unit, func, address, count = struct.unpack('>HHHBBHH', raw)
                    self.assertEqual((proto, length, unit, func, address, count), (0, 6, 1, fc, 100, 2))
                    payload = b'\x01\x02' if fc <= 2 else b'\x04\x00\x01\x00\x02'
                    reply = frame(tid, unit, bytes([fc]) + payload)
                    conn.sendall(reply[:3])
                    conn.sendall(reply[3:])
                    self.assertEqual(conn.recv(1), b'')
                events = self.wire(peer, fc=fc)
                self.assertEqual([e for e, _ in events], ['connecting','connected','frame','frame','read'])
                self.assertEqual(events[2][1]['tid'], events[4][1]['tid'])
                self.assertEqual(events[4][1]['values'], [0, 1] if fc <= 2 else [1, 2])

    def test_foreign_tid_unit_fc_and_wrong_size_never_publish(self):
        for change in ('tid','unit','fc','size','coalesced'):
            with self.subTest(change=change):
                def peer(conn):
                    raw = conn.makefile('rb').read(12)
                    tid = int.from_bytes(raw[:2], 'big')
                    pdu = b'\x03\x04\x00\x01\x00\x02'
                    response = frame(tid ^ 1 if change=='tid' else tid, 2 if change=='unit' else 1,
                                     b'\x04'+pdu[1:] if change=='fc' else b'\x03\x02\x00\x01' if change=='size' else pdu)
                    if change=='coalesced':
                        response += frame(tid ^ 1, 1, pdu)
                    conn.sendall(response)
                    self.assertEqual(conn.recv(1), b'')
                events = self.wire(peer)
                self.assertEqual(events[-1][0], 'error')
                self.assertNotIn('read', [e for e, _ in events])

    def test_passive_retries_have_a_limit_and_single_read_does_not_retry(self):
        cfg = service.config(dict(mode='waveshare', host='192.0.2.1', authorized=True))
        for read in (False, True):
            with self.subTest(read=read), patch('waveshare_monitor.socket.create_connection', side_effect=TimeoutError) as dial:
                events=[]
                monitor(cfg, threading.Event(), lambda e, **f: events.append(e),
                        service.read_words, single_read=read, delays=(0, 0))
                self.assertEqual(dial.call_count, 1 if read else 3)
                self.assertEqual(events.count('reconnecting'), 0 if read else 2)

    def test_api_logs_exports_and_blocks_write(self):
        with socket.create_server(('127.0.0.1', 0)) as listener, service.LocalServer(('127.0.0.1', 0), service.Handler) as http:
            listener.settimeout(3)
            url = f'http://127.0.0.1:{http.server_port}'
            headers = {'X-OpenHVAC-Token':service.TOKEN, 'Origin':url, 'Content-Type':'application/json'}

            def call(path, body=None):
                req = Request(url+path, data=None if body is None else json.dumps(body).encode(), headers=headers)
                with urlopen(req, timeout=3) as response:
                    return response.read()

            def peer():
                conn, _ = listener.accept()
                with conn:
                    conn.settimeout(3)
                    raw = conn.makefile('rb').read(12)
                    conn.sendall(raw[:2] + bytes.fromhex('00000005010402002a'))
                    self.assertEqual(conn.recv(1), b'')

            thread = threading.Thread(target=http.serve_forever)
            thread.start()
            engine = service.Engine()
            try:
                with patch.object(service, 'E', engine), ThreadPoolExecutor() as pool:
                    server = pool.submit(peer)
                    self.assertIn(b'Modbus', call('/api/waveshare/read', dict(
                        mode='waveshare', host='127.0.0.1', port=listener.getsockname()[1], authorized=True)))
                    server.result()
                    engine.thread.join(3)
                    state = json.loads(call('/api/state'))
                    self.assertEqual((state['status'], state['rows'][0]['value']), ('complete', 42))
                    records = json.loads(call('/api/waveshare.json'))
                    self.assertEqual([r['event'] for r in records], ['connecting','connected','frame','frame','read','complete'])
                    self.assertEqual(records[2]['tid'], records[4]['tid'])
                    rows = list(csv.DictReader(io.StringIO(call('/api/waveshare.csv').decode('utf-8-sig'))))
                    self.assertEqual(rows[4]['values'], '[42]')
                    with self.assertRaisesRegex(ValueError, 'Voimassa|voimassa|kirjoitustukea|F1355-28'):
                        engine.preview({})
            finally:
                http.shutdown()
                thread.join(3)
