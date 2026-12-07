"""Pure helpers for bounded, contiguous Modbus reads and measurement quality."""
from dataclasses import dataclass
from datetime import datetime, timezone
from math import isfinite

@dataclass(frozen=True)
class ReadBlock:
    area: str
    address: int  # existing profile convention: 1-based
    count: int
    points: tuple

def read_blocks(points, max_words=32):
    """Never cross register areas or unmapped gaps, or split multiword points."""
    if not 2 <= max_words <= 125:
        raise ValueError("invalid block limit")
    blocks = []
    for p in sorted(points, key=lambda x: (x.area, x.address, x.key)):
        if p.area not in ("holding", "input") or p.address < 1 or p.address+p.count-1 > 65536 or not 1 <= p.count <= max_words:
            raise ValueError("invalid point range")
        last = blocks[-1] if blocks else None
        end = p.address+p.count
        if last and last.area == p.area and p.address <= last.address+last.count and max(last.address+last.count,end)-last.address <= max_words:
            blocks[-1] = ReadBlock(last.area,last.address,max(last.address+last.count,end)-last.address,last.points+(p,))
        else:
            blocks.append(ReadBlock(p.area,p.address,p.count,(p,)))
    return blocks

def valid_measurement(value):
    return isinstance(value,(int,float)) and not isinstance(value,bool) and isfinite(value)

def mark_quality(previous, status, now=None):
    """Metadata only: never substitute last-good data for a failed measurement."""
    now = now or datetime.now(timezone.utc).isoformat()
    return {"quality":status,"last_attempt":now,
            "last_success":now if status=="ok" else (previous or {}).get("last_success")}
