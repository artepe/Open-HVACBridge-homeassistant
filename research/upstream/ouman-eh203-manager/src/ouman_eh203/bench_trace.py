"""Read-only LCD experiment checkpoint capture (EH-203 2.15)."""
import argparse
from pathlib import Path

from .backup import acquire, load, verify_file
from .registry import QUICK_IDS
from .restore import IDS, block_identity
from .transport import open_serial


def differences(before, after):
    """Return all changed accepted payload offsets, never frame header/timing noise."""
    for snapshot in (before, after):
        verify_file(snapshot)
        if {int(k) for k,v in snapshot['records'].items()
                if v['status'] == 'accepted'} != set(QUICK_IDS):
            raise ValueError('Complete accepted-ID capture required')
    if block_identity(before) != block_identity(after):
        raise ValueError('Different controller')
    result = {}
    for pid in QUICK_IDS:
        a, b = (bytes.fromhex(s['records'][str(pid)]['data']) for s in (before,after))
        if len(a) != len(b):
            raise ValueError(f'ID {pid}: length changed')
        changes = [(i,x,y) for i,(x,y) in enumerate(zip(a,b)) if x != y]
        if changes:
            result[pid] = changes
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--previous', type=Path)
    args = parser.parse_args()
    previous = load(args.previous) if args.previous else None
    if previous is not None:
        verify_file(previous)
    with open_serial(args.port) as ser:
        snapshot = acquire(ser, args.output, 0.05, quick=True, progress=lambda *_: None)
    verify_file(snapshot)
    print(f'Verified read-only checkpoint: {args.output}')
    if previous is not None:
        changes = differences(previous, snapshot)
        for pid, offsets in changes.items():
            label = 'settings/restore' if pid in IDS else 'outside restore scope'
            print(f'ID {pid} ({label}): ' + ', '.join(
                f'{i}: {a:02X}->{b:02X}' for i,a,b in offsets))
        if not changes:
            print('No payload changes')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
