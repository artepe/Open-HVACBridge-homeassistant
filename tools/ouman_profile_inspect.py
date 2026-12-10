#!/usr/bin/env python3
"""Inspect source-attributed Ouman reference profiles without a connected device."""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "custom_components" / "openlvi"))
from ouman_native.reference_profiles import load_catalog, inspect_payload


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, default=ROOT / "research/upstream-hvac/ouman_legacy_candidate_points.json")
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("list")
    show = sub.add_parser("show")
    show.add_argument("model")
    decode = sub.add_parser("decode")
    decode.add_argument("model")
    decode.add_argument("id", type=lambda x: int(x, 0))
    decode.add_argument("payload")
    decode.add_argument("--byteorder", choices=("big", "little"), required=True)
    args = parser.parse_args()
    try:
        models = load_catalog(args.catalog)
        if args.action == "list":
            result = [{"model": key, "points": len(p["points"]), "runtime_enabled": False}
                      for key, p in models.items()]
        elif args.action == "show":
            if args.model not in models:
                raise ValueError("Unknown reference model")
            result = models[args.model]
        else:
            result = inspect_payload(models, args.model, args.id,
                                     bytes.fromhex(args.payload), byteorder=args.byteorder)
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0
    except (OSError, ValueError, TypeError, KeyError, AttributeError) as error:
        print(str(error), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
