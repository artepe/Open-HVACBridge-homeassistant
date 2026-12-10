"""Validation and offline inspection of external reference-only Ouman profiles.

These catalog entries do not identify an on-wire model or enable runtime polling.
"""
from __future__ import annotations

import json
from pathlib import Path


def load_catalog(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if data.get("schema_version") != 1 or not isinstance(data.get("profiles"), list):
        raise ValueError("Unsupported catalog schema")
    models = {}
    count = 0
    for profile in data["profiles"]:
        name = profile.get("source_profile")
        if not isinstance(name, str) or not name or name in models:
            raise ValueError("Missing or duplicate reference model")
        if profile.get("runtime_enabled") is not False or profile.get("validation") != "external_reference_only":
            raise ValueError("Reference catalog must remain offline-only")
        points = profile.get("points")
        if not isinstance(points, list) or not points:
            raise ValueError("Missing reference points")
        ids, keys = set(), set()
        for point in points:
            address, key = point.get("id"), point.get("key")
            if type(address) is not int or not 0 <= address <= 255 or address in ids:
                raise ValueError("Invalid or duplicate reference ID")
            if not isinstance(key, str) or not key or key in keys:
                raise ValueError("Invalid or duplicate point key")
            ids.add(address)
            keys.add(key)
            datatype = point.get("type")
            expected = {"int16": (100, "°C"), "uint16": (1, None)}.get(datatype)
            if (expected is None or (point.get("divisor"), point.get("unit")) != expected
                    or point.get("writable") is not False):
                raise ValueError("Unexpected point format or writable field")
        count += len(points)
        models[name] = profile
    if data.get("profile_count") != len(models) or data.get("point_count") != count:
        raise ValueError("Reference catalog counts do not match")
    return models


def inspect_payload(models, model, address, payload, *, byteorder):
    """Decode a manually supplied two-byte payload under a chosen assumption.

    The result is a reference interpretation, never a verified measurement.
    """
    if byteorder not in ("big", "little"):
        raise ValueError("Explicit byte order required")
    if type(address) is not int:
        raise ValueError("Address must be an integer")
    if model not in models:
        raise ValueError("Unknown reference model")
    point = next((p for p in models[model]["points"] if p["id"] == address), None)
    if point is None:
        raise ValueError("ID is not in this reference profile")
    if not isinstance(payload, bytes) or len(payload) != 2:
        raise ValueError("Expected exactly two payload bytes, not a serial frame")
    unsigned = int.from_bytes(payload, byteorder)
    # Zero and 0x865A are ambiguous across untested controllers.
    if point["unit"] == "°C" and unsigned in (0, 0x865A):
        value = None
    else:
        raw = int.from_bytes(payload, byteorder, signed=point["type"] == "int16")
        value = raw / point["divisor"] if point["divisor"] != 1 else raw
    return {"reference_model": model, "point": point["key"], "id": address,
            "value": value, "unit": point["unit"], "raw": payload.hex(" "),
            "byteorder_assumption": byteorder, "quality": "external_reference_only",
            "runtime_enabled": False, "writable": False}
