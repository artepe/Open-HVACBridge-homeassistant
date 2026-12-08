"""Offline OpenHVAC service reports from an EMMY snapshot and register database."""
import argparse
import html
import json
from pathlib import Path

from nibe_usb_live import decode


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def snapshot(path):
    record = load(path)
    values = record["values"]
    if not isinstance(values, dict) or any(
        not key.isascii() or not key.isdigit() or type(value) is not int
        for key, value in values.items()
    ):
        raise ValueError("Expected a mapping of register IDs to raw integers")
    return record


def compare(before, after):
    for key in ("identity", "version"):
        if not before.get(key) or before.get(key) != after.get(key):
            raise ValueError("Snapshots must have matching model and firmware evidence")
    old, new = before["values"], after["values"]
    return {key: {"before": old.get(key), "after": new.get(key)}
            for key in sorted(old.keys() | new.keys(), key=int)
            if old.get(key) != new.get(key)}


def report(database, sample):
    rows = []
    for entry in database["registers"]:
        address = str(entry["address"])
        raw = sample["values"].get(address)
        factor = entry["scale_divisor"]
        confirmed = entry["usb_read_status"] == "observed_nonzero"
        scaled = None
        if raw is not None and factor and confirmed:
            metadata = {"size": entry["data_type"], "factor": factor,
                        "unit": entry["unit"], "title": entry["name"]}
            try:
                scaled = decode(raw, metadata)["value"]
            except ValueError:
                # A wire value outside the catalogue type stays available as raw evidence.
                pass
        rows.append({**entry, "raw": raw, "scaled": scaled})
    return {"source": "historical_capture", "identity": sample.get("identity"),
            "version": sample.get("version"), "time": sample.get("time"), "registers": rows}


def alarm_observations(path):
    observations = []
    with Path(path).open(encoding="utf-8") as lines:
        for line in lines:
            sample = json.loads(line)
            value = sample["values"].get("45001")
            if value is not None:
                if type(value) is not int:
                    raise ValueError("Alarm observation must be an integer")
                observations.append({"time": sample["time"], "raw": value})
    return {"source": "historical_register_45001", "observations": observations}


def dashboard(data):
    columns = ("address", "name", "raw", "scaled", "unit", "usb_read_status")
    def cell(value):
        return html.escape(str(value)) if value is not None else ""
    rows = "\n".join(
        "<tr>" + "".join(f"<td>{cell(row[key])}</td>" for key in columns) + "</tr>"
        for row in data["registers"]
    )
    header = "".join(f"<th>{cell(key)}</th>" for key in columns)
    return f"""<!doctype html>
<html lang="en"><meta charset="utf-8"><title>OpenHVAC Service Tool</title>
<style>
body{{font:1rem system-ui;max-width:76rem;margin:2rem auto;padding:0 1rem}}
table{{width:100%;border-collapse:collapse}} th,td{{text-align:left;padding:.45rem}}
thead{{position:sticky;top:0;background:white}} tbody tr:nth-child(odd){{background:#edf4f5}}
input{{font:inherit;margin:0 0 1rem;padding:.4rem}}
</style>
<h1>OpenHVAC Service Tool</h1>
<p>Historical capture · {cell(data["identity"])} · {cell(data["time"])}</p>
<label>Filter registers <input type="search" id="search"></label>
<table><thead><tr>{header}</tr></thead><tbody>{rows}</tbody></table>
<script>
document.getElementById("search").addEventListener("input", (event) => {{
  const term = event.target.value.toLowerCase();
  for (const row of document.querySelectorAll("tbody tr")) {{
    row.hidden = !row.textContent.toLowerCase().includes(term);
  }}
}});
</script></html>"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    view = commands.add_parser("report")
    view.add_argument("database")
    view.add_argument("snapshot")
    view.add_argument("--html", type=Path)
    diff = commands.add_parser("compare")
    diff.add_argument("before")
    diff.add_argument("after")
    alarms = commands.add_parser("alarm-observations")
    alarms.add_argument("samples_jsonl")
    args = parser.parse_args()
    if args.command == "compare":
        result = compare(snapshot(args.before), snapshot(args.after))
    elif args.command == "alarm-observations":
        result = alarm_observations(args.samples_jsonl)
    else:
        result = report(load(args.database), snapshot(args.snapshot))
        if args.html:
            with args.html.open("x", encoding="utf-8") as output:
                output.write(dashboard(result))
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
