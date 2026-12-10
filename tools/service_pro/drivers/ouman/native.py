"""Service Pro adapter for the shared native serial implementation."""
from pathlib import Path
import sys

# In the app bundle this is staged alongside the existing OpenLVI engine.
SERVICE_ROOT = Path(__file__).resolve().parents[2]
package_parent = SERVICE_ROOT / "custom_components" / "openlvi"
if not package_parent.is_dir():
    package_parent = SERVICE_ROOT.parents[1] / "custom_components" / "openlvi"
sys.path.insert(0, str(package_parent))

from ouman_native.health import HealthWindow
from ouman_native.profile import EH201V, TREND
from ouman_native.serial_client import Client, IO_ERRORS, resolve_port


LABELS = {
    "dhw_supply": "Käyttöveden menolämpötila",
    "dhw_return": "Käyttöveden kiertolämpötila",
    "measurement_9": "Mittaus 9",
    "measurement_10": "Mittaus 10",
    "measurement_11": "Mittaus 11",
    "status_word": "Tilasana",
    "digital_input_1": "Digitaalitulo 1",
    "digital_input_2": "Digitaalitulo 2",
    "relay_1": "Rele 1",
    "relay_2": "Rele 2",
    "dhw_valve_position": "LV-venttiilin asentotieto",
}


def rows_from(snapshot):
    rows = []
    for field in EH201V.fields:
        point = snapshot["points"][field.key]
        value = point["value"]
        rows.append(dict(key=field.key, label=LABELS[field.key],
                         address=f"{field.address}/0x{field.mask:X}" if field.mask else str(field.address),
                         unit=field.unit or "", value=int(value) if field.mask and value is not None else value,
                         raw=point["raw"], quality=point["quality"]))
    for key, value in snapshot["sensor_faults"].items():
        rows.append(dict(key=f"alarm_{key}", label=f"{LABELS[key[:-6]]} · anturin vikamerkki",
                         address="", unit="", value=int(value) if value is not None else None,
                         raw=None, quality="sensor_fault_marker" if value else
                         "verified_route" if value is False else "unavailable"))
    return rows
