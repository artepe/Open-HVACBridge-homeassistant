"""EH-201/V 1.28 write research: offline only; never opens a serial port.

The candidate 0x82 frame is based on the documented EH-200-series research.
A matching panel capture is evidence, not permission to transmit.
"""
from __future__ import annotations

from .protocol import checksum

MODEL = {"model": "EH-201/V", "firmware": "1.28", "build_date": "Oct 15 07"}
ADDRESS = 16
SIZE = 31
OFFSET = 1
WRITE = 0x82


def _block(capture):
    if not isinstance(capture, dict) or capture.get("device") != MODEL:
        raise ValueError("Exact EH-201/V 1.28 identity required")
    if capture.get("errors") != {}:
        raise ValueError("Capture must have no read errors")
    blocks = capture.get("settings_blocks")
    if not isinstance(blocks, dict) or not isinstance(blocks.get("16"), str):
        raise ValueError("Missing ID 16 capture")
    block = bytes.fromhex(blocks["16"])
    if len(block) != SIZE:
        raise ValueError("Unexpected ID 16 payload length")
    return block


def _candidate_frame(block):
    if not isinstance(block, bytes) or len(block) != SIZE:
        raise ValueError("Expected complete 31-byte block")
    body = bytes((WRITE, SIZE + 2, 0, ADDRESS)) + block
    return bytes((2,)) + body + bytes((checksum(body),))


def compare_panel_captures(before, changed, restored, original_tenths, target_tenths):
    """Compare three read-only backups after a manual isolated-bench panel test.

    The 0.1 degree interpretation and offset 1 remain research until reviewed.
    Temperatures here are integer tenths of a degree; only a one-step,
    one-degree difference around the observed 50 C candidate is accepted.
    This is not a permissible operating range for installed DHW equipment.
    """
    if (type(original_tenths) is not int or type(target_tenths) is not int
            or {original_tenths, target_tenths} != {500, 510}):
        raise ValueError("Offline research supports only the 50/51 C comparison")
    a, b, c = map(_block, (before, changed, restored))
    if c != a:
        raise ValueError("Original complete block was not restored")
    if int.from_bytes(a[OFFSET:OFFSET+2], "big") != original_tenths:
        raise ValueError("Original panel value does not match candidate field")
    expected = a[:OFFSET] + target_tenths.to_bytes(2, "big") + a[OFFSET+2:]
    if b != expected:
        raise ValueError("Changed capture differs outside the candidate field or value")
    return {
        "status": "research_panel_comparison",
        "hardware_write_verified": False,
        "transmit_allowed": False,
        "model": MODEL.copy(),
        "address": ADDRESS,
        "offset": OFFSET,
        "original_tenths_c": original_tenths,
        "target_tenths_c": target_tenths,
        "changed_offsets": [i for i in range(SIZE) if a[i] != b[i]],
        "original_block": a.hex(" ").upper(),
        "candidate_block": b.hex(" ").upper(),
        "candidate_frame_offline": _candidate_frame(b).hex(" ").upper(),
        "restoration_frame_offline": _candidate_frame(a).hex(" ").upper(),
    }
