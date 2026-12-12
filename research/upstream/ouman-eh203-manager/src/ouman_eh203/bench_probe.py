"""Exact experimental parameter probes. Isolated EH-203 2.15 only."""
import argparse
from pathlib import Path
from uuid import uuid4

from .backup import acquire
from .bench_parameter import PROBE_TRANSITIONS, preview, execute_bench
from .transport import open_serial


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', required=True)
    parser.add_argument('--field', choices=tuple(PROBE_TRANSITIONS), required=True)
    parser.add_argument('--output-dir', type=Path, required=True)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    prefix = args.output_dir / (args.field + '-' + uuid4().hex)
    current = Path(str(prefix) + '-current.json')
    safety = Path(str(prefix) + '-safety.json')
    journal = Path(str(prefix) + '-journal.json')
    try:
        with open_serial(args.port) as ser:
            snapshot = acquire(ser, current, 0.05, quick=True, progress=lambda *_: None)
        approved = preview(snapshot, args.field, PROBE_TRANSITIONS[args.field][1])
        print(f'Identity: {approved.identity.hex()} | ID {approved.pid}')
        print(f'{approved.key}: {approved.old} -> {approved.value}')
        print(f'Current capture: {current}')
        print('Experimental write. Isolated EH-203 2.15 only, all loads disconnected.')
        confirmation = input('Confirm by typing BENCH: ')
        if confirmation != 'BENCH':
            print('Cancelled; no writes.')
            return 1
        execute_bench(args.port, snapshot, approved, safety, journal, confirmation=confirmation)
        print(f'Readback verified; LCD and power-cycle verification still required: {journal}')
        return 0
    except (ValueError, OSError, EOFError) as exc:
        print(f'Stopped: {exc}; inspect evidence, do not retry blindly.')
        print(f'Current: {current} | Safety: {safety} | Journal: {journal}')
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
