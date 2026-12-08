"""Receive-only MBAP monitor and one-shot reads based on the 524dfe2 field tool."""
from collections import deque
import secrets
import socket
import struct
import time

from connection_tools import log_error


class ReplyError(ConnectionError):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


class FramingError(ConnectionError):
    code = "MODBUS_MBAP_INVALID"
    def __init__(self, data):
        super().__init__('Virheellinen tai keskeneräinen MBAP-kehys')
        self.data = data


class Frames:
    def __init__(self):
        self.buffer = bytearray()

    def feed(self, chunk):
        self.buffer.extend(chunk)
        while len(self.buffer) >= 6:
            tid, protocol, length = struct.unpack_from('>HHH', self.buffer)
            if protocol != 0 or not 2 <= length <= 254:
                raise FramingError(bytes(self.buffer[:260]))
            size = 6 + length
            if len(self.buffer) < size:
                return
            raw = bytes(self.buffer[:size])
            del self.buffer[:size]
            yield tid, raw[6], raw[7:], raw


def frame_event(emit, direction, frame, match, **fields):
    tid, unit, pdu, raw = frame
    emit('frame', direction=direction, tid=tid, unit=unit, fc=pdu[0],
         raw=raw.hex(), match=match, **fields)


def receive(sock, stop, emit):
    frames = Frames()
    sock.settimeout(0.5)
    last = time.monotonic()
    idle = False
    while not stop.is_set():
        try:
            data = sock.recv(4096)
        except socket.timeout:
            if not idle and time.monotonic() - last >= 5:
                emit('idle')
                idle = True
            continue
        if not data:
            if frames.buffer:
                raise FramingError(bytes(frames.buffer))
            raise ReplyError('TCP_EOF', 'Vastapää sulki TCP-yhteyden')
        if idle:
            emit('traffic_resumed')
            idle = False
        last = time.monotonic()
        for frame in frames.feed(data):
            frame_event(emit, 'rx', frame, 'unpaired', provenance='unknown')


class OneRead:
    """One outstanding request on a fresh socket."""

    def __init__(self, sock, unit, stop, emit):
        self.sock, self.unit, self.stop, self.emit = sock, unit, stop, emit
        self.tid = secrets.randbelow(65535) + 1

    def request(self, pdu):
        fc, address, count = struct.unpack('>BHH', pdu)
        if fc not in (1, 2, 3, 4) or not 1 <= self.unit <= 247 or not 1 <= count <= 16 or address + count > 65536:
            raise ValueError('Virheellinen Modbus-lukupyyntö')
        if self.stop.is_set():
            raise ConnectionError('Luku pysäytettiin')
        raw = struct.pack('>HHHB', self.tid, 0, len(pdu) + 1, self.unit) + pdu
        self.sock.settimeout(0.5)
        self.sock.sendall(raw)
        frame_event(self.emit, 'tx', (self.tid, self.unit, pdu, raw), 'request',
                    provenance='wire', address=address, count=count)
        frames = Frames()
        deadline = time.monotonic() + 3
        while not self.stop.is_set() and (remaining := deadline - time.monotonic()) > 0:
            self.sock.settimeout(min(0.5, remaining))
            try:
                chunk = self.sock.recv(4096)
            except socket.timeout:
                continue
            if not chunk:
                if frames.buffer:
                    raise FramingError(bytes(frames.buffer))
                raise ReplyError('TCP_EOF', 'TCP-yhteys sulkeutui ennen vastausta')
            received = list(frames.feed(chunk))
            if not received:
                continue
            # Any visible foreign traffic makes this sample ambiguous.
            single = len(received) == 1 and not frames.buffer
            for frame in received:
                tid, unit, reply, _ = frame
                matched = single and (tid, unit) == (self.tid, self.unit) and reply[0] in (fc, fc | 0x80)
                frame_event(self.emit, 'rx', frame, 'matched_header' if matched else 'foreign',
                            provenance='wire' if matched else 'unknown', request_tid=self.tid)
            if matched:
                return reply
            raise ReplyError('MODBUS_REPLY_MISMATCH',
                             f'Odotettiin TID {self.tid}, Unit ID {self.unit}, FC{fc:02d}. '
                             f'Saatiin {[(t, u, p[0]) for t, u, p, _ in received]} (TID, Unit ID, FC).')
        if frames.buffer:
            raise FramingError(bytes(frames.buffer))
        raise ReplyError('MODBUS_RESPONSE_TIMEOUT', 'Modbus-vastausta ei saatu 3 sekunnissa')


def monitor(c, stop, emit, read_words, *, single_read=False, delays=(3, 10, 30)):
    for attempt in range(1 if single_read else len(delays) + 1):
        if stop.is_set():
            return
        emit('connecting', attempt=attempt + 1)
        stage = 'tcp_connect'
        try:
            with socket.create_connection((c['host'], c['port']), timeout=2) as sock:
                emit('connected', peer=sock.getpeername()[0])
                if stop.is_set():
                    return
                stage = 'modbus_read' if single_read else 'tcp_receive'
                if single_read:
                    reader = OneRead(sock, c['unit'], stop, emit)
                    values = read_words(reader, c['fc'], c['address'], c['count'])
                    if not stop.is_set():
                        emit('read', provenance='matched_wire', tid=reader.tid, unit=c['unit'], fc=c['fc'],
                             address=c['address'], values=values)
                    return
                receive(sock, stop, emit)
                return
        except (OSError, ValueError) as error:
            failure = log_error(error, stage, c['host'], c['port'])
            if isinstance(error, FramingError):
                emit('invalid_frame', raw=error.data.hex(), provenance='unknown')
        if stop.is_set():
            return
        if single_read or attempt == len(delays):
            emit('error', **failure)
            return
        delay = delays[attempt]
        emit('reconnecting', delay=delay, **failure)
        if stop.wait(delay):
            return


class SessionView:
    def __init__(self):
        self.frames = deque(maxlen=150)
        self.status = 'connecting'
        self.message = ''
        self.code = None
        self.stage = None
        self.peer = None
        self.last_frame = None
        self.delay = None
        self.rows = []

    def update(self, record):
        event = record['event']
        if event in ('frame', 'invalid_frame'):
            self.frames.append(record)
            self.last_frame = record['time']
        else:
            self.status = event
            self.message = record.get('message', '')
            self.code = record.get('code')
            self.stage = record.get('stage')
            self.delay = record.get('delay')
            if event == 'connected':
                self.peer = record['peer']

    def snapshot(self):
        return dict(status=self.status, message=self.message, peer=self.peer, delay=self.delay,
                    code=self.code, stage=self.stage, last_frame=self.last_frame, frames=list(self.frames))
