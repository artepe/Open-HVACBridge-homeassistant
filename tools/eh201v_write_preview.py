#!/usr/bin/env python3
"""Offline EH-201/V panel capture comparison. Never sends serial data."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components" / "openlvi"))
from ouman_native.write_research import compare_panel_captures


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("before", "changed", "restored"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--original-tenths", type=int, required=True)
    parser.add_argument("--target-tenths", type=int, required=True)
    args = parser.parse_args()
    try:
        captures = [json.loads(p.read_text(encoding="utf-8"))
                    for p in (args.before, args.changed, args.restored)]
        result = compare_panel_captures(*captures, args.original_tenths, args.target_tenths)
    except (OSError, ValueError) as error:
        parser.exit(1, f"Comparison refused: {error}\n")
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
