"""Synthetic CRLF console for test and demonstration."""
from nibe_usb_driver import CRLF, REGISTER_IDS


class Simulator:
    def __init__(self):
        self.calls = []
        self.values = dict(zip(REGISTER_IDS, (42, 44, -15, 320, 271, -2870, 340, 0, 37, 0)))

    def exchange(self, line):
        self.calls.append(line)
        if line == b"b\r\n":
            return b"1, version: 9445, F1355-28\r\n"
        if line == b"RV\r\n":
            return b"9445, 25, 0\r\n"
        if line == b"RT 1\r\n":
            return b"42;320;271;-32768;-32767;" + b"0;" * 23 + CRLF
        if line.startswith(b"RI ") and line.endswith(CRLF):
            ids = [int(token) for token in line[3:-2].split()]
            return (" ".join(str(self.values[n]) for n in ids) + " ").encode() + CRLF
        raise AssertionError("Unexpected synthetic request")
