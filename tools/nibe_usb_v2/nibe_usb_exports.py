"""Decode NIBE USB memory exports without a serial or hardware interface."""
from datetime import datetime
import re


def decode_settings(data):
    lines = data.decode("ascii").splitlines()
    if not lines:
        raise ValueError("Missing SET header")
    header = re.fullmatch(r"\[(NIBS|NIBD);([0-9]{8})\]", lines[0])
    if not header:
        raise ValueError("Unrecognised SET header")
    date = datetime.strptime(header[2], "%Y%m%d").date().isoformat()
    rows = []
    for line_number, line in enumerate(lines[1:], 2):
        fields = line.split()
        if (len(fields) < 2 or not re.fullmatch(r"[0-9]{5}", fields[0])
                or any(not re.fullmatch(r"-?[0-9]+", value) for value in fields[1:])):
            raise ValueError(f"Unrecognised settings row {line_number}")
        rows.append({"line": line_number, "id": int(fields[0]),
                     "fields": [int(value) for value in fields[1:]]})
    return {"signature": header[1], "date": date, "rows": rows}


def decode_measurements(data):
    lines = data.decode("ascii").splitlines()
    if len(lines) < 2:
        raise ValueError("Missing LOG headers")
    divisors, names = [line.split("\t") for line in lines[:2]]
    if (len(divisors) != len(names) or divisors[:2] != ["Divisors", ""]
            or names[:2] != ["Date", "Time"]):
        raise ValueError("Invalid Divisors or Date/Time header")
    channels = []
    for index, (name, factor) in enumerate(zip(names[2:], divisors[2:]), 2):
        match = re.fullmatch(r"(.+)\(([0-9]{5})\)", name)
        if not match or not factor.isdigit() or int(factor) == 0:
            raise ValueError(f"Invalid channel column {index + 1}")
        channels.append({"column": index + 1, "id": int(match[2]),
                         "name": match[1], "divisor": int(factor)})
    rows, rejected = [], []
    for line_number, line in enumerate(lines[2:], 3):
        fields = line.split("\t")
        try:
            if len(fields) != len(names):
                raise ValueError(f"{len(fields)} fields, expected {len(names)}")
            time = datetime.strptime(" ".join(fields[:2]), "%Y-%m-%d %H:%M:%S")
            raw = [int(value) for value in fields[2:]]
        except ValueError as error:
            rejected.append({"line": line_number, "reason": str(error)})
            continue
        rows.append({"time": time.isoformat(), "raw": raw,
                     "scaled": [value / channel["divisor"]
                                for value, channel in zip(raw, channels)]})
    return {"channels": channels, "rows": rows, "rejected": rejected}
