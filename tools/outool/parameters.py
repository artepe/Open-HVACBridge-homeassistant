"""Offline, single-value XDR encoder. No socket or transport."""
import math
import struct
from .rpc import opaque, words

UNSIGNED = {2: 8, 3: 16, 4: 32, 29: 32}
SIGNED = {5: 8, 6: 16, 7: 32}


def encode(dtype, value):
    if dtype == 1 and type(value) is bool:
        return words(int(value))
    if dtype in UNSIGNED and type(value) is int and 0 <= value < 2 ** UNSIGNED[dtype]:
        return words(value)
    if dtype in SIGNED and type(value) is int:
        limit = 2 ** (SIGNED[dtype] - 1)
        if -limit <= value < limit:
            return struct.pack("!i", value)
    if dtype in (8, 9) and type(value) in (float, int) and math.isfinite(value):
        return struct.pack("!f" if dtype == 8 else "!d", value)
    if dtype == 10 and isinstance(value, str) and "\0" not in value:
        raw = value.encode("ascii")
        return opaque(raw) + words(len(raw) + 1)
    raise ValueError("value incompatible with wire type")


def draft(obj, prop, index, dtype, before, after):
    def payload(value):
        # Same field order and priority as the earlier lab's rpc_write_test.py.
        prefix = words(obj, prop, index, 0, 16, 0, 0, 1, dtype)
        return (prefix + encode(dtype, value) + words(0)).hex()
    return dict(status="EXPERIMENTAL", offline=True, before=before, after=after,
                candidate=payload(after), inverse=payload(before))
