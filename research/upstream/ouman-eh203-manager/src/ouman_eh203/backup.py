#!/usr/bin/env python3
"""Read-only EH-203 firmware 2.15 raw backup and independently classified comparison.

No wire opcode other than canonical 0x81 is constructed by this program.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from decimal import Decimal
import hashlib
import json
import os
from pathlib import Path
import tempfile
import sys
import time

SCHEMA = 'ouman.eh203.backup.v1'
SERIAL = {'baudrate': 4800, 'bytesize': 8, 'parity': 'N', 'stopbits': 1}
# Only independently LCD-confirmed persistent fields, never live or identity bytes.
# name, ID, zero-based data offset, width, signed, multiplier, unit
from .registry import FIELDS, QUICK_IDS
from .protocol import request, classify
from .transport import read_exact

def utc():
    return datetime.now(timezone.utc).isoformat()


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode('utf-8')


def digest(obj):
    return hashlib.sha256(canonical(obj)).hexdigest()


def atomic_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix='.' + path.name + '.', dir=path.parent)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            json.dump(value, f, indent=2, ensure_ascii=False)
            f.write('\n')
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
        # Windows does not support POSIX directory descriptors via os.open.
        # The temporary file is flushed before same-directory replacement on
        # both platforms; directory-entry durability is only guaranteed to
        # the extent supported by the OS/filesystem.
        if sys.platform != 'win32':
            dirfd = os.open(path.parent, os.O_RDONLY)
            try:
                os.fsync(dirfd)
            finally:
                os.close(dirfd)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def exchange(ser, pid):
    tx = request(pid)
    ser.reset_input_buffer()
    started = time.monotonic()
    count = ser.write(tx)
    if count != len(tx):
        raise OSError('Short serial write of read request')
    ser.flush()
    head = read_exact(ser, 3)
    rx = head
    if len(head) == 3 and head[0] == 2:
        rx += read_exact(ser, head[2] + 1)
    status, payload, error = classify(rx, pid)
    return {'id': pid, 'tx': tx.hex(' ').upper(), 'rx': rx.hex(' ').upper(),
            'status': status, 'data': payload.hex(' ').upper() if payload is not None else None,
            'error': error, 'response_ms': round((time.monotonic() - started) * 1000, 2),
            'captured_at': utc()}


OBSERVED_PROFILE = 'eh203-observed-v1'


def observed_expectations(layout, identity):
    """Validate a cached discovery layout, not a firmware write permission."""
    if (not isinstance(layout, dict) or not layout or
            any(type(k) is not int or not 0 <= k <= 255 or
                type(v) is not int or not 1 <= v <= 253 for k,v in layout.items()) or
            layout.get(1,0) < 9 or not isinstance(identity,bytes) or
            len(identity)!=9 or identity[4:7]!=b'203'):
        raise ValueError('Invalid observed read profile')
    return layout, identity


def observed_record_matches(rec, pid, layout, identity):
    if rec['status'] != 'accepted':
        return False
    raw = bytes.fromhex(rec['data'])
    return len(raw)==layout[pid] and (pid!=1 or raw[:9]==identity)


def observed_profile(snapshot):
    """Reuse a full discovery or a previously validated observed capture."""
    verify_file(snapshot, structural_only=True)
    records = snapshot['records']
    if (set(records) != {str(i) for i in range(256)} and
            snapshot.get('profile') != OBSERVED_PROFILE):
        raise ValueError('Full discovery capture required for observed profile')
    layout = {int(k):len(bytes.fromhex(r['data'])) for k,r in records.items()
              if r['status']=='accepted'}
    identity = bytes.fromhex(records['1']['data'])[:9]
    return observed_expectations(layout, identity)


def acquire(ser, destination, delay, start=0, end=255, quick=False, *, progress=None, cancelled=None, settings_profile=False, observed=None):
    """Persist every response immediately, keeping partial failures for forensics."""
    if not 0 <= start <= end <= 255:
        raise ValueError('Invalid ID range')
    if settings_profile and (quick or (start,end)!=(0,255)):
        raise ValueError('Automatic settings profile requires the default ID range')
    if observed is not None:
        if quick or settings_profile or (start,end)!=(0,255):
            raise ValueError('Observed profile cannot be combined with other capture modes')
        layout, identity = observed_expectations(*observed)
    if Path(destination).exists():
        raise FileExistsError(f'Capture target already exists: {destination}')
    output = {'schema': SCHEMA, 'created_at': utc(), 'finished_at': None,
              'device': {'model': 'EH-203', 'expected_firmware': '2.15', 'serial_port': getattr(ser, 'port', None),
                         'wire': SERIAL}, 'range': [start, end], 'complete': False, 'records': {}}
    ids = list(range(start, end + 1))
    if quick:
        ids = QUICK_IDS
        output['profile'] = 'eh203-2.15-bench-v1'
    if observed is not None:
        ids = [1] + sorted(pid for pid in layout if pid != 1)
        output.update(profile=OBSERVED_PROFILE,
                      observed_layout={str(pid):size for pid,size in layout.items()},
                      observed_identity=identity.hex())
    if settings_profile:
        # Read identity once; reuse that response in the persisted capture.
        ids = [1]
    atomic_json(destination, output)
    try:
        for pid in ids:
            if cancelled is not None and cancelled():
                break
            try:
                rec = exchange(ser, pid)
            except (OSError, ValueError) as exc:
                rec = {'id': pid, 'tx': request(pid).hex(' ').upper(), 'rx': '', 'status': 'invalid',
                       'data': None, 'error': str(exc), 'captured_at': utc()}
                output['records'][str(pid)] = rec
                atomic_json(destination, output)
                raise
            output['records'][str(pid)] = rec
            if settings_profile and pid == 1:
                raw = bytes.fromhex(rec['data']) if rec['status']=='accepted' else b''
                if len(raw)==31 and raw[4:7]==b'203' and raw[8]==215:
                    ids.extend(i for i in QUICK_IDS if i!=1)
                    output['profile']='eh203-2.15-bench-v1'
                else:
                    # Unverified write firmware needs full discovery evidence.
                    ids.extend(i for i in range(256) if i!=1)
            atomic_json(destination, output)
            if observed is not None and not observed_record_matches(rec,pid,layout,identity):
                raise ValueError(f'ID {pid}: observed read profile changed or read failed; run full discovery')
            if progress is None:
                print(f'ID {pid:3}: {rec["status"]}', flush=True)
            else:
                progress(len(output['records']), len(ids))
            if delay and pid != end:
                time.sleep(delay)
    finally:
        ident = output['records'].get('1', {})
        if ident.get('status') == 'accepted':
            try:
                output['device']['actual_firmware'] = firmware_version(output)
            except ValueError:
                pass
        output['finished_at'] = utc()
        output['complete'] = ((not settings_profile or len(ids)>1) and len(output['records']) == len(ids) and all(
            record['status'] in ('accepted', 'rejected') for record in output['records'].values()))
        if observed is not None:
            output['complete'] = output['complete'] and all(
                observed_record_matches(rec,int(k),layout,identity)
                for k,rec in output['records'].items())
        output['records_sha256'] = digest(output['records'])
        atomic_json(destination, output)
    return output


# Observed identical accepted-ID lengths on 2.15 and 2.16 full captures.
READ_LENGTHS = {1: 31, 2: 7, 3: 7, 4: 31, 5: 31, 6: 31, 7: 31, 8: 31, 9: 31, 10: 31, 11: 31, 12: 31, 13: 31, 14: 31, 15: 31, 16: 31, 17: 31, 18: 2, 19: 2, 20: 2, 21: 2, 22: 2, 23: 2, 24: 2, 25: 2, 26: 2, 27: 2, 28: 2, 29: 2, 30: 2, 31: 2, 32: 2, 33: 2, 34: 2, 35: 6, 36: 13, 37: 6, 38: 13, 39: 6, 40: 1, 41: 2, 42: 2, 43: 2, 44: 31, 45: 2, 46: 29, 47: 31, 49: 1, 50: 1, 51: 1, 52: 1, 53: 2, 54: 2, 55: 1, 56: 2, 57: 2, 58: 4, 59: 4, 60: 13, 61: 13, 62: 31, 63: 13, 64: 13, 65: 31, 66: 31, 95: 31, 96: 1, 97: 1, 98: 182, 99: 182, 100: 31, 101: 31}


# Two complete 1.43 field captures agree on this legacy layout.
# Any firmware with the same full capture structure is a candidate.
LEGACY_READ_LENGTHS = {pid: (2 if pid in (58, 59) else size)
                       for pid, size in READ_LENGTHS.items() if not 60 <= pid <= 66}


def inspection_profile(snapshot):
    """Classify a structurally verified capture for inspection, never for writes."""
    verify_file(snapshot, structural_only=True)
    lengths = {int(k): len(bytes.fromhex(v['data'])) for k, v in snapshot['records'].items()
               if v['status'] == 'accepted'}
    if lengths == READ_LENGTHS:
        return 'modern'
    if lengths == LEGACY_READ_LENGTHS:
        return 'legacy'
    return 'raw'


def inspection_fields(snapshot):
    """Only decode recognized layouts; legacy values are explicitly provisional."""
    profile = inspection_profile(snapshot)
    if profile == 'modern':
        return _decode_fields(snapshot, FIELDS)
    if profile == 'legacy':
        fields = _decode_fields(snapshot, [f for f in FIELDS if f[1] in (12, 13, 14, 16, 44, 47)])
        for field in fields.values():
            field['confidence'] = 'layout_candidate'
        return fields
    return {}


def firmware_warning(firmware, fi=False):
    if firmware == '2.15':
        return ''
    return (f'Firmware {firmware}: tätä versiota ei ole kattavasti testattu; toiminta voi olla epävakaata.' if fi else
            f'Firmware {firmware}: this version has not been fully tested; operation may be unstable.')


def firmware_version(snapshot):
    raw = bytes.fromhex(snapshot['records']['1']['data'])
    if len(raw) < 9 or raw[4:7] != b'203':
        raise ValueError('Not an EH-203 identity')
    return f'{raw[8]//100}.{raw[8]%100:02d}'


def verify_read_profile(snapshot, *, allow_unknown_firmware=False):
    """Read-only interpretation; does not authorize restore or simulation."""
    verify_file(snapshot, structural_only=True)
    firmware = firmware_version(snapshot)
    if firmware != '2.15' and allow_unknown_firmware and set(snapshot['records'])!={str(i) for i in range(256)}:
        raise ValueError('Full discovery capture required for unverified firmware')
    lengths = {int(k): len(bytes.fromhex(v['data'])) for k,v in snapshot['records'].items()
               if v['status']=='accepted'}
    if lengths != READ_LENGTHS:
        raise ValueError('Read profile ID/length mismatch; inspect raw capture')
    return True


def verify_file(obj, require_full=True, *, structural_only=False):
    if obj.get('schema') != SCHEMA:
        raise ValueError('Unknown schema')
    a, b = obj['range']
    if require_full and [a, b] != [0, 255]:
        raise ValueError('Not a complete 0..255 capture')
    records = obj['records']
    observed = obj.get('profile') == OBSERVED_PROFILE
    if observed:
        if [a,b] != [0,255]:
            raise ValueError('Invalid observed profile range')
        try:
            raw_layout = obj['observed_layout']
            layout, identity = observed_expectations(
                {int(k):v for k,v in raw_layout.items()},
                bytes.fromhex(obj['observed_identity']))
            if set(raw_layout) != {str(i) for i in layout}:
                raise ValueError('Invalid observed layout keys')
        except (KeyError, TypeError, AttributeError, ValueError) as exc:
            raise ValueError('Invalid observed read profile metadata') from exc
        ids = sorted(layout)
    else:
        ids = QUICK_IDS if obj.get('profile') == 'eh203-2.15-bench-v1' else list(range(a,b+1))
    if set(records) != {str(x) for x in ids}:
        raise ValueError('Missing or extra IDs')
    if obj.get('records_sha256') != digest(records):
        raise ValueError('SHA256 mismatch (raw record data modified)')
    if not obj.get('complete'):
        raise ValueError('Capture incomplete')
    for pid in ids:
        rec = records[str(pid)]
        if rec['id'] != pid or bytes.fromhex(rec['tx']) != request(pid):
            raise ValueError(f'ID {pid}: request mismatch')
        state, data, error = classify(bytes.fromhex(rec['rx']), pid)
        if state != rec['status'] or error is not None or rec['data'] != (
                data.hex(' ').upper() if data is not None else None):
            raise ValueError(f'ID {pid}: response mismatch')
        if observed and not observed_record_matches(rec,pid,layout,identity):
            raise ValueError(f'ID {pid}: observed profile mismatch')
    if require_full and not structural_only and {int(k) for k,v in records.items() if v['status']=='accepted'} != set(QUICK_IDS):
        raise ValueError('Quick profile mismatch; run full capture')
    ident = records['1']
    if require_full:
        if ident['status'] != 'accepted':
            raise ValueError('ID 1 identity unavailable')
        raw = bytes.fromhex(ident['data'])
        if len(raw) < 9 or raw[4:7] != b'203' or (not structural_only and raw[8] != 215):
            raise ValueError('Not confirmed EH-203 firmware 2.15')
    return True


def known_fields(snapshot, *, read_only_profile=False, allow_unknown_firmware=False):
    if read_only_profile:
        verify_read_profile(snapshot, allow_unknown_firmware=allow_unknown_firmware)
    else:
        verify_file(snapshot)
    out = _decode_fields(snapshot, FIELDS)
    return {'schema': 'ouman.eh203.known-settings.v1', 'source_records_sha256': snapshot['records_sha256'],
            'model': 'EH-203', 'firmware': firmware_version(snapshot), 'read_only': True, 'fields': out,
            'note': 'Selective documented observations only; not a complete portable configuration.'}


def _decode_fields(snapshot, fields):
    out = {}
    for name, pid, offset, width, signed, factor, unit in fields:
        r = snapshot['records'][str(pid)]
        if r['status'] != 'accepted':
            raise ValueError(f'Missing known field {name}')
        data = bytes.fromhex(r['data'])
        if len(data) < offset+width:
            raise ValueError(f'Truncated known field {name}')
        raw = int.from_bytes(data[offset:offset+width], 'big', signed=signed)
        val = Decimal(raw)*Decimal(factor)
        out[name] = {'value': str(val), 'raw': raw, 'unit': unit, 'id': pid,
                     'data_offset': offset, 'width': width, 'signed': signed,
                     'confidence': 'layout_candidate' if firmware_version(snapshot) != '2.15' else 'lcd_confirmed', 'write_authorized': False}
    return out


def compare(first, second, *, read_only_profile=False, inspection=False):
    """Compare captures; opt into cross-controller read-only layout assessment.

    Strict mode remains available for same-controller bench evidence.
    Comparison never authorizes writes or proves complete configuration equality.
    """
    for snap in (first, second):
        if inspection:
            inspection_profile(snap)
        elif read_only_profile:
            verify_read_profile(snap)
        else:
            verify_file(snap)
    a, b = bytes.fromhex(first['records']['1']['data']), bytes.fromhex(second['records']['1']['data'])
    if not (read_only_profile or inspection) and a[:9] != b[:9]:
        raise ValueError('Controller identity/firmware changed; no comparison')
    if inspection:
        f1, f2 = (inspection_fields(snap) for snap in (first, second))
    else:
        f1, f2 = (known_fields(snap, read_only_profile=read_only_profile)['fields']
                  for snap in (first, second))
    comparable = set(f1) & set(f2) if inspection else set(f1) | set(f2)
    field_changes = {name: {'before': f1.get(name, {}).get('value'), 'after': f2.get(name, {}).get('value')}
                     for name in sorted(comparable)
                     if f1.get(name, {}).get('raw') != f2.get(name, {}).get('raw')}
    raw_changes = []
    raw_diffs = {}
    live_ids = {2, 3, 15, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 33, 34, 36, 38, 41, 46, 49, 50, 51, 54, 56, 58, 59, 60, 61}
    for pid in sorted(map(int, set(first['records']) & set(second['records']))):
        r1, r2 = first['records'][str(pid)], second['records'][str(pid)]
        if (r1['status'], r1['data']) != (r2['status'], r2['data']):
            raw_changes.append(pid)
            if r1['status'] == r2['status'] == 'accepted':
                x, y = bytes.fromhex(r1['data']), bytes.fromhex(r2['data'])
                offsets = [i for i in range(max(len(x), len(y))) if x[i:i+1] != y[i:i+1]]
            else:
                offsets = None
            raw_diffs[str(pid)] = {'before_status': r1['status'], 'after_status': r2['status'],
                                   'changed_data_offsets': offsets,
                                   'category': 'timestamp_candidate' if offsets and set(offsets) <= {2: set(range(7)), 3: set(range(7)), 36: set(range(6,13)), 38: set(range(6,13)), 46: {21,22}}.get(pid, set()) else 'unknown_or_configuration_review_required'}
    if field_changes:
        status = 'settings_changed'
    elif raw_changes:
        status = 'known_settings_match_raw_differs'
    else:
        status = 'exact_payload_match'
    return {'schema': 'ouman.eh203.comparison.v1', 'created_at': utc(), 'status': status,
            'same_device': a[:4] == b[:4], 'same_firmware': a[8] == b[8],
             'first_firmware': firmware_version(first), 'second_firmware': firmware_version(second),
             'compared_ids': len(set(first['records']) & set(second['records'])), 'known_fields_compared': len(comparable), 'known_field_changes': field_changes,
            'raw_payload_changed_ids': raw_changes, 'raw_payload_differences': raw_diffs,
            'raw_payload_exact_match': not raw_changes,
            'warning': ('Known-field equality does not prove complete settings preservation. '
                        'Unknown and unexported configuration may change; inspect raw diffs before reset.'),
            'first_records_sha256': first['records_sha256'],
            'second_records_sha256': second['records_sha256']}


def load(path):
    with open(path, encoding='utf-8') as file:
        return json.load(file)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='action', required=True)
    cap = sub.add_parser('capture', help='Read all 256 IDs and save durable raw evidence')
    cap.add_argument('--quick', action='store_true', help='Use bench firmware 2.15 profile; full capture required for discovery')
    cap.add_argument('--port', default='/dev/ttyUSB0')
    cap.add_argument('--output', type=Path, required=True)
    cap.add_argument('--delay', type=float, default=0.25)
    export = sub.add_parser('export', help='Export confirmed known settings from a verified capture')
    export.add_argument('capture', type=Path)
    export.add_argument('--output', type=Path, required=True)
    check = sub.add_parser('verify', help='Validate a complete capture offline')
    check.add_argument('capture', type=Path)
    diff = sub.add_parser('compare', help='Compare captures with a supported read-only layout')
    diff.add_argument('--same-device', action='store_true', help='Require identical 2.15 controller identity for bench evidence')
    diff.add_argument('first', type=Path)
    diff.add_argument('second', type=Path)
    diff.add_argument('--output', type=Path, required=True)
    args = p.parse_args(argv)
    try:
        if args.action in ('capture', 'export', 'compare') and args.output.exists():
            raise FileExistsError(f'Output already exists: {args.output}')
        if args.action == 'capture':
            if args.delay < 0:
                raise ValueError('Delay cannot be negative')
            import serial
            with serial.Serial(args.port, 4800, timeout=1.5, write_timeout=1.5,
                               exclusive=True, rtscts=False, dsrdtr=False, xonxoff=False) as ser:
                result = acquire(ser, args.output, args.delay, quick=args.quick)
            if not result['complete']:
                raise ValueError('Incomplete acquisition; preserved partial evidence')
            profile = inspection_profile(result)
            print('Complete raw capture verified:', args.output, '| interpretation:', profile)
        elif args.action == 'verify':
            profile = inspection_profile(load(args.capture))
            print('Capture structurally verified; not yet a complete settings backup | interpretation:', profile)
        elif args.action == 'export':
            snapshot = load(args.capture)
            fields = inspection_fields(snapshot)
            atomic_json(args.output, {'schema': 'ouman.eh203.known-settings.v1',
                'source_records_sha256': snapshot['records_sha256'], 'model': 'EH-203',
                'firmware': firmware_version(snapshot), 'read_only': True, 'fields': fields,
                'note': 'Selective observations only; check the LCD. Not a complete portable configuration.'})
            print('Selective read-only settings export:', args.output)
        else:
            report = compare(load(args.first), load(args.second), inspection=not args.same_device)
            atomic_json(args.output, report)
            print('Comparison:', report['status'], '| changed raw IDs:', report['raw_payload_changed_ids'])
            if report['known_field_changes']:
                return 2
        return 0
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
        print('ERROR:', exc)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
