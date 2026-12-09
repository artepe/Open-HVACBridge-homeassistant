"""Experimental, read-only heat-pump profiles for the existing OpenLVI domain.

NIBE field evidence: F1355-28 9445R7, RI and identity traces, 2026-12-08.
Thermia: Genesis 12 register index in PR #39, exact observed firmware pair.
No generic memory access, controller writes or alarm reset.
"""
import re

NIBE_MODEL = "F1355-28"
THERMIA_MODEL = "Genesis 12 (Mega)"
NIBE_VERSION = "9445R7"
THERMIA_VERSION = "12.1.10 / 12.1.5"
NIBE_TRANSPORT = "nibe_emmy_usb"
THERMIA_TRANSPORT = "thermia_genesis_tcp"
NEW_TRANSPORTS = (NIBE_TRANSPORT, THERMIA_TRANSPORT)

# key, name, wire address, divisor, unit
NIBE_POINTS = (
    ("outdoor", "Outdoor temperature", 40004, 10, "°C"),
    ("brine_in", "Brine inlet", 40015, 10, "°C"),
    ("brine_out", "Brine outlet", 40016, 10, "°C"),
    ("l1_supply", "External supply BT25", 40071, 10, "°C"),
    ("l1_return", "External return BT71", 40152, 10, "°C"),
    ("degree_minutes", "Degree minutes", 43005, 10, "°min"),
    ("l1_supply_target", "Calculated supply target", 43009, 10, "°C"),
    ("alarm_code", "Controller alarm/status code", 45001, 1, None),
    ("s1_curve", "S1 heating curve (read only)", 47007, 1, None),
)
# Zero-based FC04 addresses. No return register inferred from v14.
THERMIA_POINTS = (
    ("compressor_rpm", "Compressor speed", 5, 1, "rpm"),
    ("discharge", "Discharge temperature", 7, 100, "°C"),
    ("condenser_in", "Condenser inlet", 8, 100, "°C"),
    ("condenser_out", "Condenser outlet", 9, 100, "°C"),
    ("brine_in", "Brine inlet", 10, 100, "°C"),
    ("brine_out", "Brine outlet", 11, 100, "°C"),
    ("l1_supply", "System supply", 12, 100, "°C"),
    ("outdoor", "Outdoor temperature", 13, 100, "°C"),
    ("dhw_top", "DHW top", 15, 100, "°C"),
    ("dhw_bottom", "DHW bottom", 16, 100, "°C"),
    ("l1_supply_target", "Calculated supply target", 18, 100, "°C"),
    ("condenser_pump", "Condenser pump speed", 39, 100, "%"),
    ("brine_pump", "Brine pump speed", 44, 100, "%"),
)
THERMIA_ALARMS = (("alarm_a", "Class A alarm", 0), ("alarm_b", "Class B alarm", 1),
                   ("alarm_c", "Class C alarm", 2))

def nibe_decode(reply):
    """Exact response cardinality; no invented zero values."""
    if not isinstance(reply, bytes) or len(reply) > 256 or not re.fullmatch(
        rb"-?[0-9]{1,10}(?: +-?[0-9]{1,10}){8} *\r\n", reply
    ):
        raise ValueError("Invalid NIBE RI response")
    result = {}
    for (key, _, _, scale, unit), raw in zip(NIBE_POINTS, map(int, reply.split())):
        if unit == "°C" or key == "degree_minutes":
            if raw in (-32768, -32767, 32768, 32769, 65535) or not -32766 <= raw <= 32767:
                continue
        elif not 0 <= raw <= 65535:
            continue
        result[key] = raw / scale
    return result

def thermia_decode(row, raw):
    key, _, _, scale, unit = row
    if type(raw) is not int or not 0 <= raw <= 65535:
        return None
    if unit == "°C":
        signed = raw - 65536 if raw >= 32768 else raw
        value = signed / scale
        # Conservative plausibility bounds, not claimed manufacturer sentinels.
        if not -80 <= value <= 180 or (key.startswith("dhw_") and not 0 <= value <= 100):
            return None
    else:
        value = raw / scale
        if unit == "%" and not 0 <= value <= 100:
            return None
        if key == "compressor_rpm" and raw == 65535:
            return None
    return value

def heatpump_metrics(values):
    result = {}
    for key, a, b in (
        ("brine_delta_t", "brine_in", "brine_out"),
        ("condenser_delta_t", "condenser_out", "condenser_in"),
    ):
        if a in values and b in values:
            result[key] = round(values[a] - values[b], 2)
    if all(key in values for key in ("alarm_a", "alarm_b", "alarm_c")):
        result["controller_alarm_active"] = any(values[key] for key in ("alarm_a", "alarm_b", "alarm_c"))
    return result
