#!/usr/bin/env python3
"""Experimental Genesis 12 curve-point writer; dry-run by default.

Only FC06 or FC16 (one holding register) may change a single curve point.
No raw register writes, alarm reset, mode switching, or protection changes.
"""
import argparse
import datetime
from decimal import Decimal
import json
import socket
import struct
import sys
import time

def word(value):
    d = Decimal(str(value)) * 100
    if not d.is_finite() or d != d.to_integral_value() or not 0 <= d <= 8000:
        raise ValueError("temperature must be 0..80 C with at most two decimals")
    return int(d)

def signed(v):
    return v - 65536 if v >= 32768 else v

def recv_exact(sock, n, deadline):
    result = bytearray()
    while len(result) < n:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("Modbus reply deadline exceeded")
        sock.settimeout(remaining)
        chunk = sock.recv(n - len(result))
        if not chunk:
            raise ConnectionError("connection closed")
        result.extend(chunk)
    return bytes(result)

class Client:
    def __init__(self, sock, unit=1):
        if not 1 <= unit <= 247:
            raise ValueError("unit must be 1..247")
        self.sock, self.unit, self.tid = sock, unit, 0

    def request(self, pdu):
        self.tid = (self.tid + 1) % 65536
        self.sock.settimeout(4)
        self.sock.sendall(struct.pack(">HHHB", self.tid, 0, len(pdu)+1,
                                      self.unit) + pdu)
        deadline = time.monotonic() + 4
        tid, proto, size, unit = struct.unpack(">HHHB", recv_exact(self.sock,7,deadline))
        if (tid, proto, unit) != (self.tid, 0, self.unit) or not 3 <= size <= 254:
            raise ConnectionError("invalid MBAP header")
        response = recv_exact(self.sock, size-1,deadline)
        if response[0] == pdu[0] | 128:
            if len(response) != 2:
                raise ConnectionError("malformed Modbus exception")
            raise RuntimeError("Modbus exception: " + response.hex())
        if response[0] != pdu[0]:
            raise ConnectionError("unexpected function")
        return response

    def read(self, fc, address, count):
        if fc not in (3,4):
            raise ValueError("only FC03/04 reads supported")
        result = self.request(struct.pack(">BHH", fc,address,count))
        if len(result) != 2+count*2 or result[1] != count*2:
            raise ConnectionError("bad read response")
        return list(struct.unpack(">"+"H"*count,result[2:]))

    def write_curve_point(self, address, value, method):
        if not 6 <= address <= 12 or not 0 <= value <= 8000:
            raise ValueError("outside curve-point allowlist")
        if method == 6:
            pdu = struct.pack(">BHH",6,address,value)
            expected = pdu
        elif method == 16:
            pdu = struct.pack(">BHHBH",16,address,1,2,value)
            expected = struct.pack(">BHH",16,address,1)
        else:
            raise ValueError("unsupported write method")
        if self.request(pdu) != expected:
            raise ConnectionError("write acknowledgement mismatch")

def plan(curve, point, expected, target, low, high):
    if len(curve) != 7 or not 1 <= point <= 7:
        raise ValueError("invalid curve or point")
    if any(not 0 <= v <= 8000 for v in curve):
        raise ValueError("unexpected existing curve value")
    if not low <= target <= high or low > high:
        raise ValueError("outside operator-approved limits")
    if curve[point-1] != expected:
        raise ValueError("expected old value does not match live value")
    if abs(target-expected) > 100:
        raise ValueError("maximum step is 1 C")
    new = list(curve)
    new[point-1] = target
    if any(a>b for a,b in zip(new,new[1:])):
        raise ValueError("curve must be nondecreasing from warm to cold")
    return new

def execute(c, a, audit):
    version = c.read(4,57,3)
    control = c.read(4,311,3)
    # Restrict experimental writes to the exact field-observed read firmware.
    # This is not evidence that writes have been physically tested.
    if version != [12, 1, 10] or control != [12, 1, 5]:
        raise ValueError("unsupported firmware pair for experimental writer")
    xs = [signed(v) for v in c.read(4,20,7)]
    if not all(x>y for x,y in zip(xs,xs[1:])):
        raise ValueError("unexpected outdoor coordinate order")
    limits = c.read(3,3,2)  # maximum then minimum; Genesis 12 p.16
    maximum, minimum = limits
    if not 0 <= minimum <= maximum <= 8000:
        raise ValueError("invalid controller curve limits")
    site_min, site_max = word(a.site_min), word(a.site_max)
    new = plan(curve := c.read(3,6,7),a.point,word(a.expect),word(a.value),
               max(site_min,minimum),min(site_max,maximum))
    event = dict(firmware=version,control=control,host=a.host,
                 address=5+a.point,outdoor_c=xs[a.point-1]/100,
                 before_raw=curve, proposed_raw=new, method=a.method,
                 controller_limits_raw=limits, operator_limits_raw=[site_min,site_max])
    audit("plan",event)
    print(json.dumps(event,indent=2))
    if not a.apply or curve==new:
        print("No write sent (preview or unchanged value).")
        return
    if input("Type APPLY to confirm this single change: ") != "APPLY":
        audit("cancelled",event)
        return
    if (c.read(3,6,7) != curve or c.read(3,3,2) != limits
            or c.read(4,20,7) != [x & 65535 for x in xs]
            or c.read(4,57,3) != version or c.read(4,311,3) != control):
        raise ValueError("controller state changed during approval; no write sent")
    audit("write_attempt",event)
    try:
        c.write_curve_point(5+a.point,new[a.point-1],a.method)
        time.sleep(0.5)
        verified = c.read(3,6,7)
        if verified != new:
            raise RuntimeError("readback differs from planned curve")
    except (Exception, KeyboardInterrupt) as exc:
        audit("outcome_uncertain",dict(event,error=str(exc)))
        raise RuntimeError("Stop: write outcome uncertain; inspect display and read back. No retry or automatic rollback.") from exc
    audit("verified",dict(event,actual_raw=verified))
    print("Verified by FC03. Confirm on local display.")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("host")
    p.add_argument("--port",type=int,default=502)
    p.add_argument("--unit",type=int,default=1,help="BMS Modbus unit ID (1..247)")
    p.add_argument("--point",type=int,choices=range(1,8),required=True)
    for name in ("expect","value","site-min","site-max"):
        p.add_argument("--"+name,required=True)
    p.add_argument("--method",type=int,choices=(6,16),default=6)
    p.add_argument("--apply",action="store_true")
    p.add_argument("--audit",required=True,help="local JSONL path; do not commit")
    a=p.parse_args()
    if not 1 <= a.unit <= 247 or not 1 <= a.port <= 65535:
        p.error("invalid Modbus port or unit ID")
    def audit(status,data):
        with open(a.audit,"a",encoding="utf-8") as f:
            f.write(json.dumps(dict(time=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                                    status=status,**data))+"\n")
            f.flush()
            import os
            os.fsync(f.fileno())
    try:
        with socket.create_connection((a.host,a.port),timeout=4) as sock:
            execute(Client(sock,a.unit),a,audit)
    except (Exception,KeyboardInterrupt) as exc:
        print("Stopped:",exc,file=sys.stderr)
        return 1
    return 0

if __name__=="__main__":
    sys.exit(main())
