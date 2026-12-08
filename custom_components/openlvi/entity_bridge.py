"""Read-only aggregation of already installed HA integrations.

No external source is installed, controlled or polled directly by this adapter.
The operator maps actual sensor entity IDs and confirms their semantics.
"""
import json
import re
from math import isfinite
from datetime import datetime, timezone

TRANSPORT = "ha_entity_bridge"
EXTERNAL_MODELS = {
  "LG": (
    "Therma V (via HA)"
  ,),
  "Samsung": (
    "EHS MIM-B19N (via HA)"
  ,),
  "Stiebel Eltron": (
    "ISG (via HA)"
  ,),
  "Tecalor": (
    "ISG (via HA)"
  ,),
  "IDM": (
    "Navigator (via HA)"
  ,),
  "Panasonic": (
    "Aquarea (via HA)"
  ,),
  "Mitsubishi": (
    "Ecodan / Zubadan (via HA)"
  ,),
  "Daikin": (
    "Altherma (via HA)"
  ,),
  "Bosch": (
    "EMS-compatible equipment (via HA)"
  ,),
  "Buderus": (
    "EMS-compatible equipment (via HA)"
  ,),
  "Alpha Innotec": (
    "Luxtronik (via HA)"
  ,),
  "Novelan": (
    "Luxtronik (via HA)"
  ,),
  "Midea": (
    "Compatible Heatman profile (via HA)"
  ,),
  "Swegon": (
    "CASA (via HA)"
  ,),
  "Vallox": (
    "MyVallox (via HA)",
    "Legacy SE RS485 (via HA)"
  ,),
  "Systemair": (
    "SAVE (via HA)"
  ,),
  "Komfovent": (
    "C5 (via HA)",
    "C6 (via HA)"
  ,),
  "Zehnder": (
    "ComfoAir (via HA)"
  ,),
  "Helios": (
    "Legacy RS485 (via HA)"
  ,)
}
# canonical key -> (name, unit, allowed physical range)
POINTS = {
    "outdoor": ("Outdoor temperature", "°C", -80, 80),
    "l1_supply": ("Supply temperature", "°C", -30, 130),
    "l1_return": ("Return temperature", "°C", -30, 130),
    "l1_supply_target": ("Supply target", "°C", -30, 130),
    "brine_in": ("Brine inlet", "°C", -60, 100),
    "brine_out": ("Brine outlet", "°C", -60, 100),
    "dhw_top": ("Domestic hot water temperature", "°C", 0, 100),
    "compressor_rpm": ("Compressor speed", "rpm", 0, 30000),
    "compressor_frequency": ("Compressor frequency", "Hz", 0, 300),
    "thermal_kw": ("Measured thermal output", "kW", 0, 10000),
    "electrical_kw": ("Measured electrical input", "kW", 0, 10000),
    "supply_air": ("Supply air temperature", "°C", -60, 100),
    "extract_air": ("Extract air temperature", "°C", -60, 100),
    "supply_fan": ("Supply fan speed", "%", 0, 100),
    "extract_fan": ("Extract fan speed", "%", 0, 100),
    "co2": ("Carbon dioxide", "ppm", 0, 100000),
    "controller_alarm_active": ("Controller alarm active", None, 0, 1),
    "defrost_active": ("Defrost active", None, 0, 1),
}
ENTITY_RE = re.compile(r"(sensor|binary_sensor)\.[a-z0-9_]+")

def parse_mapping(raw):
    obj = json.loads(raw)
    if not isinstance(obj, dict) or not 1 <= len(obj) <= len(POINTS):
        raise ValueError("Provide a nonempty object mapping supported keys to HA entity IDs")
    for key, entity in obj.items():
        if key not in POINTS or not isinstance(entity, str) or not ENTITY_RE.fullmatch(entity):
            raise ValueError("Unsupported measurement key or entity ID")
        binary = key in ("controller_alarm_active", "defrost_active")
        if entity.startswith("binary_sensor.") and not binary:
            raise ValueError("Binary source may only supply binary states")
    if len(set(obj.values())) != len(obj):
        raise ValueError("Do not reuse one source entity for different physical measurements")
    return obj

def read_value(key, state, now, max_age):
    if state is None:
        return None
    stamp = getattr(state, "last_reported", None) or state.last_updated
    if stamp.tzinfo is None or not 0 <= (now - stamp).total_seconds() <= max_age:
        return None
    text = state.state
    if text in ("unavailable", "unknown", ""):
        return None
    _, unit, minimum, maximum = POINTS[key]
    source_unit = state.attributes.get("unit_of_measurement")
    if unit is None:
        if source_unit is not None or text not in ("on", "off", "0", "1"):
            return None
        return float(text in ("on", "1")), stamp
    try:
        value = float(text)
    except (TypeError, ValueError):
        return None
    if unit == "kW" and source_unit == "W":
        value /= 1000
    elif unit == "°C" and source_unit == "°F":
        value = (value - 32) * 5 / 9
    elif source_unit != unit:
        return None
    if not isfinite(value) or not minimum <= value <= maximum:
        return None
    return value, stamp

def snapshot(mapping, get_state, now, max_age):
    readings = {}
    for key, entity in mapping.items():
        result = read_value(key, get_state(entity), now, max_age)
        if result is not None:
            readings[key] = result
    values = {key: pair[0] for key, pair in readings.items()}
    for key, a, b in (
        ("brine_delta_t", "brine_in", "brine_out"),
        ("bridge_supply_delta_t", "l1_supply", "l1_return"),
        ("measured_cop", "thermal_kw", "electrical_kw"),
    ):
        if a not in readings or b not in readings:
            continue
        if abs((readings[a][1] - readings[b][1]).total_seconds()) > 30:
            continue
        if key == "measured_cop":
            if values[a] <= 0 or values[b] <= 0:
                continue
            values[key] = round(values[a] / values[b], 2)
        else:
            values[key] = round(values[a] - values[b], 2)
    # The existing core derives l1_delta_t without timestamp information.
    # Do not advertise a contemporaneous pair if the source timestamps differ.
    if "l1_supply" in readings and "l1_return" in readings and "bridge_supply_delta_t" not in values:
        values.pop("l1_return", None)
    return values

class EntityBridgeDriver:
    def __init__(self, hass, data):
        from .profiles import Register
        self.hass = hass
        self.data = {**data, "allow_writes": False}
        if data.get("model") not in EXTERNAL_MODELS.get(data.get("vendor"), ()):
            raise ValueError("Unknown upstream device profile")
        self.mapping = parse_mapping(data["profile_json"])
        self.max_age = int(data.get("source_max_age", 900))
        if not 60 <= self.max_age <= 3600:
            raise ValueError("Invalid source freshness limit")
        self.points = [Register(key, POINTS[key][0], 0, "s16", 2, POINTS[key][1])
                       for key in self.mapping]
        for key, a, b, name, unit in (
            ("brine_delta_t", "brine_in", "brine_out", "Brine delta T", "K"),
            ("bridge_supply_delta_t", "l1_supply", "l1_return", "Supply delta T", "K"),
            ("measured_cop", "thermal_kw", "electrical_kw", "Measured COP", None),
        ):
            if a in self.mapping and b in self.mapping:
                self.points.append(Register(key, name, 0, "s16", 2, unit))

    async def async_connect(self):
        from homeassistant.helpers import entity_registry as er
        registry = er.async_get(self.hass)
        for entity in self.mapping.values():
            item = registry.async_get(entity)
            if item is not None and item.platform == "openlvi":
                raise ValueError("Do not map OpenLVI output back into OpenLVI")

    async def async_read(self):
        # Check the registry again in case a source was replaced after setup.
        await self.async_connect()
        return snapshot(self.mapping, self.hass.states.get,
                        datetime.now(timezone.utc), self.max_age)

    async def async_close(self):
        return

    async def async_write(self, point, value):
        raise ValueError("External HA entity bridge is read-only")
