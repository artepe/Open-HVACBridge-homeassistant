"""Canonical endpoints for duplicate checks in the config flow."""
import os

def connection_key(data):
    kind = data.get("transport")
    if kind in ("usb", "nibe_emmy_usb", "modbus_rtu", "mbus_serial", "samsung_ehs_rtu"):
        port = data.get("port")
        return ("serial", os.path.realpath(port)) if isinstance(port, str) and port else None
    if kind in ("modbus_tcp", "thermia_genesis_tcp"):
        return ("tcp", str(data.get("host", "")).strip().lower(),
                int(data.get("port", 502)), int(data.get("unit_id", 1)))
    return None
