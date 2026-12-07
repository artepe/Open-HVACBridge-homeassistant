"""Loopback-only Modbus TCP simulator for the Thermia diagnostics CLI."""
import argparse
import socketserver
import struct

from thermia_flight_recorder import inventory
from thermia_readonly import read_exact


class Simulator(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self, port, map_version, inverter_alarm):
        self.registers = {(row["fc"], row["address"]): 0 for row in inventory(map_version)}
        major, _, minor = map_version.partition(".")
        for first in (57, 311):
            for offset, value in enumerate((int(major), int(minor or 0), 0)):
                self.registers[4, first + offset] = value
        self.registers.update({(4, 5): 1800, (4, 7): 6800, (4, 319): 38,
                               (2, 75): int(inverter_alarm)})
        super().__init__(("127.0.0.1", port), Handler)

    def reply(self, function, address, count):
        if function not in (1, 2, 3, 4):
            return bytes((function | 128, 1))
        if not 1 <= count <= (2000 if function <= 2 else 125):
            return bytes((function | 128, 3))
        try:
            values = [self.registers[function, offset] for offset in range(address, address + count)]
        except KeyError:
            return bytes((function | 128, 2))
        if function <= 2:
            data = bytearray((count + 7) // 8)
            for offset, value in enumerate(values):
                data[offset // 8] |= (value & 1) << (offset % 8)
        else:
            data = struct.pack(f">{count}H", *values)
        return bytes((function, len(data))) + data


class Handler(socketserver.BaseRequestHandler):
    def handle(self):
        self.request.settimeout(4)
        try:
            while True:
                tid, protocol, length, unit = struct.unpack(">HHHB", read_exact(self.request, 7))
                if protocol or length != 6:
                    return
                fc, address, count = struct.unpack(">BHH", read_exact(self.request, length - 1))
                pdu = self.server.reply(fc, address, count)
                self.request.sendall(struct.pack(">HHHB", tid, 0, len(pdu) + 1, unit) + pdu)
        except OSError:
            return


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=15020)
    parser.add_argument("--map-version", choices=("10", "12", "14", "17.1"), default="12")
    parser.add_argument("--inverter-alarm", action="store_true")
    args = parser.parse_args()
    with Simulator(args.port, args.map_version, args.inverter_alarm) as server:
        print(f"Modbus simulator on 127.0.0.1:{server.server_address[1]}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
