#!/usr/bin/env python3
"""Offline advisory diagnostics for Ouman live JSONL records."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components" / "openlvi"))
from ouman_native.diagnostic_rules import analyze


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="Local JSONL file from ouman201.py live")
    args = parser.parse_args()
    try:
        with args.input.open(encoding="utf-8") as file:
            result = analyze(json.loads(line) for line in file if line.strip())
        print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))
        return 0
    except (OSError, ValueError, TypeError, KeyError, AttributeError) as error:
        print(f"Invalid input: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
