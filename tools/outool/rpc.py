"""Read-only Ouflex v1. Wire framing and property layout from rpc_write_test.py."""
import ipaddress
import math
import secrets
import socket
import struct
import time

DEVICE, PLATFORM, PMAP = 0x20000004, 0x2000000B, 100000
LIMIT = 4 * 1024 * 1024


def words(*values):
    return struct.pack(f"!{len(values)}I", *values)


def opaque(data):
    return words(len(data)) + data + bytes(-len(data) % 4)


class XDR:
    def __init__(self, data):
        self.data = data
        self.pos = 0

    def take(self, n):
        i = self.pos
        if n < 0 or i + n > len(self.data):
            raise ValueError("truncated XDR")
        self.pos += n
        return self.data[i:self.pos]

    def uint(self):
        return int.from_bytes(self.take(4), "big")

    def blob(self):
        n = self.uint()
        value = self.take(n)
        self.take(-n % 4)
        return value

    def done(self):
        if self.pos != len(self.data):
            raise ValueError("unexpected extra fields")


def reply(data, xid):
    r = XDR(data)
    if r.take(12) != words(xid, 1, 0):
        raise ValueError("mismatched transaction or RPC rejection")
    r.uint()
    r.blob()
    status = r.uint()
    if status:
        raise ValueError(f"RPC error {status}")
    return data[r.pos:]


def record(sock, deadline):
    def exact(n):
        buf = bytearray()
        while len(buf) < n:
            left = deadline - time.monotonic()
            if left <= 0:
                raise TimeoutError("RPC deadline")
            sock.settimeout(left)
            chunk = sock.recv(n - len(buf))
            if not chunk:
                raise EOFError("short RPC record")
            buf.extend(chunk)
        return buf

    result = bytearray()
    for _ in range(4096):
        marker = int.from_bytes(exact(4), "big")
        n = marker & 0x7fffffff
        if n > LIMIT - len(result):
            raise ValueError("oversized RPC reply")
        result.extend(exact(n))
        if marker >> 31:
            return bytes(result)
    raise ValueError("fragment limit")


def directory(data, path):
    r = XDR(data)
    entries = []
    while True:
        kind, name = r.uint(), r.blob().decode("latin1")
        field, more = r.uint(), r.uint()
        if more not in (0, 1):
            raise ValueError("invalid list marker")
        entries.append(dict(kind=kind, name=name, field=field))
        if not more:
            break
    r.done()
    if entries[0]["kind"] != 0 or entries[0]["name"] != path:
        raise ValueError("directory header mismatch")
    return [e for e in entries[1:] if e["name"] not in (".", "..")]


def file_data(data, path):
    r = XDR(data)
    name, tag = r.blob(), r.uint()
    if tag not in (0, 1, 2):
        raise ValueError("unknown file union")
    if tag:
        r.blob()
    for _ in range(3):
        r.blob()
    content = r.blob()
    r.done()
    if not content or name != path.encode("ascii"):
        raise ValueError("missing, empty or mismatched file")
    return content


def property_value(data):
    r = XDR(data)
    if r.take(8) != words(1, 1):
        raise LookupError("property unavailable")
    dtype = r.uint()
    if dtype == 10:
        if len(data) == 12:
            return dtype, ""
        raw, actual = r.blob(), r.uint()
        if actual > len(raw) + 1:
            raise ValueError("bad string length")
        raw = raw[:actual].rstrip(b"\0")
        try:
            value = raw.decode("utf8")
        except UnicodeDecodeError:
            value = raw.decode("latin1")
    elif dtype == 8:
        value, = struct.unpack("!f", r.take(4))
        if not math.isfinite(value):
            raise ValueError("non-finite reading")
    elif dtype in (3, 4, 29):
        value = r.uint()
    else:
        raise ValueError(f"unsupported type {dtype}")
    if r.uint():
        raise ValueError("compound property")
    r.done()
    return dtype, value


class Client:
    def __init__(self, host, source=None, timeout=6, trace=None):
        self.host = str(ipaddress.IPv4Address(host))
        self.source = (str(ipaddress.IPv4Address(source)), 0) if source else None
        self.timeout, self.trace, self.ports = timeout, trace, {}

    def _call(self, program, proc, body):
        if (program, proc) not in {(PMAP, 3), (PLATFORM, 4), (DEVICE, 9), (DEVICE, 5)}:
            raise ValueError("not a supported read")
        if program != PMAP and program not in self.ports:
            self.port(program)
        port = 111 if program == PMAP else self.ports[program]
        xid = secrets.randbits(32)
        version = 2 if program == PMAP else 1
        tx = words(xid, 0, 2, program, version, proc, 0, 0, 0, 0) + body
        deadline = time.monotonic() + self.timeout
        with socket.create_connection((self.host, port), self.timeout, self.source) as s:
            s.sendall(words(0x80000000 | len(tx)) + tx)
            rx = record(s, deadline)
        if self.trace:
            self.trace(port, tx, rx)
        return reply(rx, xid)

    def port(self, program):
        if program not in (DEVICE, PLATFORM):
            raise ValueError("unsupported service")
        data = self._call(PMAP, 3, words(program, 1, socket.IPPROTO_TCP, 0))
        port, = struct.unpack("!I", data)
        if not 0 < port <= 65535:
            raise ValueError("service unavailable")
        self.ports[program] = port
        return port

    def discover(self):
        return {"device": self.port(DEVICE), "platform": self.port(PLATFORM)}

    def read(self, obj, prop, index=0xffffffff):
        return property_value(self._call(PLATFORM, 4, words(obj, prop, index, 0, 0)))

    def _path(self, proc, path):
        if not path.startswith("/") or any(p in (".", "..") for p in path.split("/")) or "\0" in path:
            raise ValueError("expected absolute device path")
        return self._call(DEVICE, proc, opaque(path.encode("ascii")))

    def listdir(self, path):
        return directory(self._path(9, path), path)

    def download(self, path):
        return file_data(self._path(5, path), path)
