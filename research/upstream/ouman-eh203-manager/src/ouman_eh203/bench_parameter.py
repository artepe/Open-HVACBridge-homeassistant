"""Single-field physical bench edits; never a production write interface."""
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
import time

from .backup import (acquire, verify_file, verify_read_profile, load, atomic_json, utc,
                     inspection_profile, READ_LENGTHS, OBSERVED_PROFILE)
from .metadata import PARAMETERS
from .registry import FIELDS, QUICK_IDS
from .validation import BOUNDS, BENCH_FIELDS, block, apply_shift_mirror, propose
from .restore import IDS, authorize, block_identity
from .protocol import request, write_frame, decode
from .transport import exchange, open_serial
from .transaction import write_and_observe

KEYS = ('l1_room_setpoint', 'l1_supply_max', 'dhw_setpoint')
# Exact experimental transitions; only selected pump transitions are reused by adaptive restore.
PROBE_TRANSITIONS = {'l1_deviation_alarm': (25, 27), 'dhw_high_alarm': (65, 70),
                     'r1_config': (0, 5), 'pump_summer_threshold': (19, 25),
                     'l1_summer_valve_close': (1, 0), 'l2_summer_valve_close': (1, 0)}
MAP = {f[0]: f[1:] for f in FIELDS if f[0] in KEYS or f[0] in PROBE_TRANSITIONS}


def _validate_probe_dependencies(key,state,old,value):
    data = state[MAP[key][0]]
    if (old, value) != PROBE_TRANSITIONS[key]:
        raise ValueError('Outside exact experimental transition')
    if key == 'dhw_high_alarm' and (data[3:5] != bytes(2) or data[5] != 0):
        raise ValueError('DHW boost or high-byte dependency outside probe')
    if key == 'r1_config' and (state[44][9] != 0 or state[44][8] != 19
            or state[12][22] != 1 or state[14][18] != 0):
        raise ValueError('Pump selection outside observed initial configuration')
    if key in ('pump_summer_threshold','l1_summer_valve_close') and (
            state[44][9] != 0 or state[44][10] != 5 or state[14][18] != 0):
        raise ValueError('Pump mode dependency outside probe')
    if key == 'l1_summer_valve_close' and state[44][8] != 25:
        raise ValueError('Summer threshold outside observed configuration')
    if key == 'l2_summer_valve_close' and (
            state[44][8:11] != bytes([25,0,5]) or state[12][22] != 0
            or state[17][7] != 0x0c):
        raise ValueError('L2 probe requires observed pump configuration and unassigned L2 supply')

def exact_probe_proposal(state,key,value):
    """Pure proposal shared by isolated single-field probes and adaptive restore.

    Exact transition only; callers still authorize the controller and verify
    the complete observed state before and after the write.
    """
    if key not in PROBE_TRANSITIONS:
        raise ValueError('Not an exact experimental transition')
    pid, offset, width, signed, factor, _ = MAP[key]
    factor = Decimal(factor)
    value = Decimal(str(value))
    data = state[pid]
    old = Decimal(int.from_bytes(data[offset:offset+width], 'big', signed=signed))*factor
    _validate_probe_dependencies(key,state,old,value)
    raw = value/factor
    limits = PARAMETERS[key]['manual_range'] or sorted(PROBE_TRANSITIONS[key])
    low, high = sorted(PROBE_TRANSITIONS[key])
    if not limits[0] <= value <= limits[1] or not low <= raw <= high or raw != raw.to_integral_value():
        raise ValueError('Outside documented/bench range or resolution')
    expected=dict(state)
    expected[pid]=data[:offset]+int(raw).to_bytes(width,'big',signed=signed)+data[offset+width:]
    if pid == 12 and expected[pid][3] > expected[pid][4]:
        raise ValueError('Supply maximum below minimum')
    return pid,expected


@dataclass(frozen=True)
class Preview:
    key: str
    value: Decimal
    old: Decimal
    identity: bytes
    pid: int
    before: tuple
    after: tuple
    identity_length: int


def _state(snapshot, *, experimental_firmware=False):
    if experimental_firmware:
        verify_read_profile(snapshot, allow_unknown_firmware=True)
    else:
        verify_file(snapshot)
    # A verified firmware-specific profile covers every known readable ID.
    # Full discovery captures remain valid, but are not required for editing.
    records = snapshot['records']
    if {int(k) for k, v in records.items() if v['status'] == 'accepted'} != set(QUICK_IDS):
        raise ValueError('Complete accepted-ID backup required')
    identity = block_identity(snapshot)
    if not experimental_firmware:
        authorize(identity, identity)
    return identity, {i: block(snapshot, i) for i in IDS}


def preview(snapshot, key, value):
    if key not in MAP:
        raise ValueError('Parameter not authorized for physical bench editing')
    identity, state = _state(snapshot)
    pid, offset, width, signed, factor, _ = MAP[key]
    factor = Decimal(factor)
    value = Decimal(str(value))
    if not value.is_finite():
        raise ValueError('Non-finite value')
    manual_range = PARAMETERS[key]['manual_range']
    # Unpublished ranges for exact probes are not generalized from one sample.
    if manual_range is None and key in PROBE_TRANSITIONS:
        manual_range = sorted(PROBE_TRANSITIONS[key])
    low, high = manual_range
    raw = value / factor
    data = state[pid]
    old = Decimal(int.from_bytes(data[offset:offset+width], 'big', signed=signed)) * factor
    if key in PROBE_TRANSITIONS:
        _validate_probe_dependencies(key,state,old,value)
        bench_low, bench_high = sorted(PROBE_TRANSITIONS[key])
    else:
        bench_low, bench_high = BOUNDS[key]
    if not low <= value <= high or not bench_low <= raw <= bench_high or raw != raw.to_integral_value():
        raise ValueError('Outside documented/bench range or resolution')
    after = data[:offset] + int(raw).to_bytes(width, 'big', signed=signed) + data[offset+width:]
    if pid == 12 and after[3] > after[4]:
        raise ValueError('Supply maximum below minimum')
    expected = dict(state)
    expected[pid] = after
    return Preview(key, value, old, identity, pid, tuple(state.items()),
                   tuple(expected.items()), len(bytes.fromhex(snapshot['records']['1']['data'])))


def _read(ser, approved):
    identity = decode(exchange(ser, request(1)), 1, approved.identity_length)[:9]
    if identity != approved.identity:
        raise ValueError('Target identity changed')
    return {i: decode(exchange(ser, request(i)), i, len(data))
            for i, data in approved.before}


def _apply(ser, approved, safety_path, journal_path, *, settle, progress=None):
    """One transaction on an exclusively held transport; no automatic retry."""
    if Path(safety_path).resolve() == Path(journal_path).resolve():
        raise ValueError('Distinct safety and journal paths required')
    if Path(safety_path).exists() or Path(journal_path).exists():
        raise FileExistsError('Evidence paths must be new')
    before, after = dict(approved.before), dict(approved.after)
    if _read(ser, approved) != before:
        raise ValueError('Stale preview')
    if before == after:
        return False
    acquire(ser, safety_path, 0.25, quick=True, progress=progress or (lambda *_: None))
    safety = load(safety_path)
    if preview(safety, approved.key, approved.value) != approved:
        raise ValueError('Target changed during safety backup')
    if _read(ser, approved) != before:
        raise ValueError('Target changed after safety backup')
    tx = write_frame(approved.pid, after[approved.pid])
    journal = dict(schema='ouman.eh203.bench-parameter.v1', created_at=utc(),
                   key=approved.key, old=str(approved.old), value=str(approved.value),
                   target_identity=approved.identity.hex(), id=approved.pid,
                   safety=str(safety_path), safety_sha256=safety['records_sha256'], safety_profile=safety['profile'],
                   before={str(i): b.hex() for i, b in before.items()},
                   expected={str(i): b.hex() for i, b in after.items()},
                   tx=tx.hex(), status='write_outcome_unknown', persistence_verified=False)
    observed = write_and_observe(journal, send=lambda tx: exchange(ser, tx),
        acknowledge=lambda rx: decode(rx, approved.pid, 0), settle=settle,
        read=lambda: _read(ser, approved), save=lambda: atomic_json(journal_path, journal))
    if observed != after:
        raise ValueError('Unexpected readback; inspect journal, do not retry')
    journal.update(status='verified', verification='readback_only')
    atomic_json(journal_path, journal)
    return True


def execute_bench(port, snapshot, approved, safety_path, journal_path, *,
                  confirmation, progress=None):
    if confirmation != 'BENCH':
        raise ValueError('Isolated controller confirmation BENCH required')
    if preview(snapshot, approved.key, approved.value) != approved:
        raise ValueError('Modified preview')
    with open_serial(port) as ser:
        return _apply(ser, approved, safety_path, journal_path,
                      settle=lambda: time.sleep(5), progress=progress)


# The draft path keeps the same isolated-bench authorization as single edits.
# L1 minimum is an additional candidate already mapped by the restore validator;
# its physical acceptance remains pending.
DRAFT_KEYS = (
    'l1_room_setpoint', 'l1_room_gain', 'l1_supply_min', 'l1_supply_max',
    'l1_night_reduction', 'l1_parallel_shift', 'l1_autumn_drying',
    'l2_supply_min', 'l2_supply_max', 'l2_night_reduction',
    'l2_parallel_shift', 'l2_autumn_drying',
    'dhw_setpoint',
)
DRAFT_MAP = {f[0]: f[1:] for f in FIELDS if f[0] in DRAFT_KEYS}

# Existing restore candidates with a documented range. Relay/pump and
# other coupled configuration are not generalized to arbitrary values.
EXTRA_SCALAR_KEYS = tuple(key for pid in (12,13,16,14)
    for key in BENCH_FIELDS[pid] if key not in DRAFT_KEYS
    and PARAMETERS[key]['manual_range'] is not None)
EXACT_EDITOR_KEYS = ('r1_config','pump_summer_threshold','l1_summer_valve_close',
                     'l2_summer_valve_close','l1_deviation_alarm','dhw_high_alarm')
EDITOR_KEYS = DRAFT_KEYS + EXTRA_SCALAR_KEYS + EXACT_EDITOR_KEYS
FIELD_MAP = {f[0]: f[1:] for f in FIELDS}


def editor_limits(key):
    """Display-unit limits, not an authorization for a transition."""
    if key in EXACT_EDITOR_KEYS:
        return tuple(Decimal(v) for v in PROBE_TRANSITIONS[key])
    if key in EDITOR_KEYS:
        factor=Decimal(FIELD_MAP[key][-2])
        lo,hi=PARAMETERS[key]['manual_range']
        blo,bhi=BOUNDS[key]
        return max(Decimal(str(lo)),Decimal(blo)*factor), min(Decimal(str(hi)),Decimal(bhi)*factor)
    return None


@dataclass(frozen=True)
class Draft:
    identity: bytes
    identity_length: int
    before: tuple
    after: tuple
    changes: tuple  # (key, old, new), Decimal values
    steps: tuple    # (pid, before state, expected state)
    expanded: bool = False
    experimental_firmware: bool = False
    curves: bool = False
    partial_layout: tuple = ()  # observed accepted IDs and lengths, never write authorization
    experimental_settings: bool = False


# First independent scalar candidates with existing modern physical evidence.
# Other fields (including mirror-dependent shifts) require separate analysis.
PARTIAL_KEYS = ('l1_room_setpoint', 'dhw_setpoint')


def firmware_version_for_quick(snapshot):
    from .backup import firmware_version
    return (snapshot.get('profile')=='eh203-2.15-bench-v1'
            and firmware_version(snapshot)=='2.15' and inspection_profile(snapshot)=='modern')


def _partial_state(snapshot, *, allow_modern_quick=False):
    verify_file(snapshot, structural_only=True)
    records = snapshot['records']
    if (set(records) != {str(i) for i in range(256)} and
            snapshot.get('profile') != OBSERVED_PROFILE and
            not (allow_modern_quick and firmware_version_for_quick(snapshot))):
        raise ValueError('Full discovery capture required for partial layout')
    if len(bytes.fromhex(records['1']['data'])) != READ_LENGTHS[1]:
        raise ValueError('Unsupported identity block length')
    layout = tuple(sorted((int(k), len(bytes.fromhex(r['data'])))
                          for k, r in records.items() if r['status'] == 'accepted'))
    # Observe all available existing persistent guard blocks, even when their
    # lengths differ. Never interpret or write an unrelated unknown block.
    state = {i: bytes.fromhex(records[str(i)]['data']) for i in IDS
             if str(i) in records and records[str(i)]['status'] == 'accepted'}
    return block_identity(snapshot), state, layout


def _partial_values(state):
    values = {}
    for key in PARTIAL_KEYS:
        pid, offset, width, signed, factor, _ = FIELD_MAP[key]
        data = state.get(pid, b'')
        if len(data) != READ_LENGTHS[pid]:
            continue
        raw = int.from_bytes(data[offset:offset+width], 'big', signed=signed)
        value = Decimal(raw)*Decimal(factor)
        lo, hi = editor_limits(key)
        if lo <= value <= hi:
            values[key] = value
    return values


def partial_parameter_values(snapshot):
    """Provisional values; compare with LCD before an isolated experiment."""
    _, state, _ = _partial_state(snapshot)
    return _partial_values(state)


def _partial_draft(snapshot, values):
    identity, state, layout = _partial_state(snapshot)
    available = _partial_values(state)
    if set(values) - set(available):
        raise ValueError('Read profile ID/length mismatch or unsupported partial-layout parameter')
    changes = []
    target = dict(state)
    for key in PARTIAL_KEYS:
        if key not in values:
            continue
        value = Decimal(str(values[key]))
        lo, hi = editor_limits(key)
        pid, offset, width, signed, factor, _ = FIELD_MAP[key]
        if not value.is_finite() or not lo <= value <= hi:
            raise ValueError('Outside documented/bench range: ' + key)
        raw = value / Decimal(factor)
        if raw != raw.to_integral_value():
            raise ValueError('Outside parameter resolution: ' + key)
        if value == available[key]:
            continue
        data = state[pid]
        target[pid] = data[:offset]+int(raw).to_bytes(width,'big',signed=signed)+data[offset+width:]
        changes.append((key, available[key], value))
    if len(changes) > 1:
        raise ValueError('Unverified layout: change only one parameter at a time')
    steps = ()
    if changes:
        pid = FIELD_MAP[changes[0][0]][0]
        steps = ((pid, tuple(state.items()), tuple(target.items())),)
    return Draft(identity, READ_LENGTHS[1], tuple(state.items()), tuple(target.items()),
                 tuple(changes), steps, expanded=True, experimental_firmware=True,
                 partial_layout=layout)


def draft_preview(snapshot, values, *, expanded=False, experimental_firmware=False, curves=False, experimental_settings=False):
    """Validate the combined final state and group changes by wire block."""
    if curves:
        if not expanded or experimental_settings:
            raise ValueError('Curve editor requires expanded curve draft')
        from .curve_parameters import plan
        return plan(snapshot,values,experimental_firmware=experimental_firmware)
    if experimental_settings:
        if not expanded:
            raise ValueError('Experimental scalar editor required')
        from .experimental_parameters import plan
        return plan(snapshot, values)
    if experimental_firmware and not expanded:
        raise ValueError('Experimental firmware requires expanded editor')
    if experimental_firmware and expanded and inspection_profile(snapshot) != 'modern':
        return _partial_draft(snapshot, values)
    identity, state = _state(snapshot, experimental_firmware=experimental_firmware)
    permitted = EDITOR_KEYS if expanded else DRAFT_KEYS
    if set(values) - set(permitted):
        raise ValueError('Parameter not authorized for physical bench editing')
    target = dict(state)
    changes = []
    scalar_keys = DRAFT_KEYS + EXTRA_SCALAR_KEYS if expanded else DRAFT_KEYS
    for key in scalar_keys:
        if key not in values:
            continue
        pid, offset, width, signed, factor, _ = FIELD_MAP[key]
        if key not in BENCH_FIELDS[pid]:
            raise ValueError('Field not permitted by restore validator: ' + key)
        factor = Decimal(factor)
        value = Decimal(str(values[key]))
        if not value.is_finite():
            raise ValueError('Non-finite value: ' + key)
        old = Decimal(int.from_bytes(state[pid][offset:offset+width], 'big', signed=signed))*factor
        if old == value:
            continue
        lo, hi = PARAMETERS[key]['manual_range']
        raw = value / factor
        bench_lo, bench_hi = BOUNDS[key]
        if not lo <= value <= hi or not bench_lo <= raw <= bench_hi or raw != raw.to_integral_value():
            raise ValueError('Outside documented/bench range or resolution: ' + key)
        data = target[pid]
        target[pid] = data[:offset]+int(raw).to_bytes(width,'big',signed=signed)+data[offset+width:]
        changes.append((key, old, value))
    for pid, circuit in ((12, 'L1'), (14, 'L2')):
        if target[pid] != state[pid] and target[pid][3] > target[pid][4]:
            raise ValueError(circuit + ': Supply minimum exceeds maximum')
        apply_shift_mirror(pid, state, target)
    current = dict(state)
    steps = []
    for pid in (12, 13, 16, 14):
        if current[pid] != target[pid]:
            expected = dict(current)
            expected[pid] = target[pid]
            apply_shift_mirror(pid, current, expected)
            if expanded and any(k in EXTRA_SCALAR_KEYS and FIELD_MAP[k][0]==pid for k,_,_ in changes):
                # Apply the same restore validation to newly exposed scalar
                # fields; do not authorize a different payload as a side effect.
                candidate={'records':{str(i):{'data':b.hex()} for i,b in expected.items()}}
                if propose(candidate,pid,current)!=expected:
                    raise ValueError('Restore validation does not permit the requested block')
            steps.append((pid, tuple(current.items()), tuple(expected.items())))
            current = expected
    if expanded:
        for key in EXACT_EDITOR_KEYS:
            if key not in values:
                continue
            pid,offset,width,signed,factor,_=FIELD_MAP[key]
            old=Decimal(int.from_bytes(current[pid][offset:offset+width],'big',signed=signed))*Decimal(factor)
            value=Decimal(str(values[key]))
            if not value.is_finite():
                raise ValueError('Non-finite value: '+key)
            if value==old:
                continue
            try:
                pid,expected=exact_probe_proposal(current,key,value)
            except ValueError as exc:
                raise ValueError(key+': '+str(exc)) from exc
            changes.append((key,old,value))
            steps.append((pid,tuple(current.items()),tuple(expected.items())))
            current=expected
        target=current
    if experimental_firmware and (len(changes)>1 or len(steps)>1):
        raise ValueError('Unverified firmware: change only one parameter at a time')
    return Draft(identity, len(bytes.fromhex(snapshot['records']['1']['data'])),
                 tuple(state.items()), tuple(target.items()), tuple(changes), tuple(steps), expanded, experimental_firmware, curves)


CURVE_KEYS = tuple(k for k in FIELD_MAP if '_curve_' in k and not k.endswith('_type'))


def curve_draft_preview(snapshot, pid, points, *, experimental_firmware=False):
    from .curve_parameters import active_curve,point_values
    original=active_curve(snapshot,pid)
    values=point_values(original,pid,points)
    return draft_preview(snapshot,values,expanded=True,curves=True,experimental_firmware=experimental_firmware)


def expanded_draft_preview(snapshot,values,*,experimental_firmware=False,experimental_settings=False):
    return draft_preview(snapshot,values,expanded=True,experimental_firmware=experimental_firmware,
                         experimental_settings=experimental_settings)


# Release policy is narrower than the protocol write candidate set.
# These scalar paths have recorded isolated physical readback evidence.
# Site suitability and operation under connected loads are not certified.
ROUTINE_KEYS = frozenset(('l1_room_setpoint','dhw_setpoint',
                          'l1_parallel_shift','l2_parallel_shift'))


def draft_write_policy(approved):
    """Classify the *whole* proposed transaction, never just the selected row."""
    keys={key for key,_,_ in approved.changes}
    if approved.experimental_settings:
        return 'experimental_settings'
    if approved.experimental_firmware:
        return 'experimental_firmware'
    if approved.curves:
        from .curve_parameters import production_curve
        return 'routine' if production_curve(approved) else 'isolated'
    if approved.expanded and keys and keys <= ROUTINE_KEYS:
        return 'routine'
    return 'isolated'


def _apply_draft(ser, approved, safety_path, journal_path, *, settle, progress=None, phase=None, capture_delay=None, confirmation=None):
    notify = phase or (lambda *_: None)
    notify('check', 0)
    if Path(safety_path).resolve() == Path(journal_path).resolve():
        raise ValueError('Distinct safety and journal paths required')
    if Path(safety_path).exists() or Path(journal_path).exists():
        raise FileExistsError('Evidence paths must be new')
    if _read(ser, approved) != dict(approved.before):
        raise ValueError('Stale preview')
    if not approved.steps:
        return None
    notify('backup', 0)
    # The shared scalar editor already discovered the accepted IDs. Re-read
    # those fresh on the same identity; never reuse old parameter values.
    capture_options = ({'observed': (dict(approved.partial_layout),approved.identity)}
                       if approved.experimental_settings or (approved.curves and approved.partial_layout) else
                       {'quick': not approved.experimental_firmware})
    acquire(ser, safety_path, 0.25 if capture_delay is None else capture_delay,
            progress=progress or (lambda *_: None), **capture_options)
    notify('check', 0)
    safety = load(safety_path)
    values = {key: new for key, _, new in approved.changes}
    if draft_preview(safety, values, expanded=approved.expanded, experimental_firmware=approved.experimental_firmware, curves=approved.curves, experimental_settings=approved.experimental_settings) != approved or _read(ser, approved) != dict(approved.before):
        raise ValueError('Target changed during safety backup')
    entries = [dict(id=pid, status='not_started', tx=write_frame(pid, dict(after)[pid]).hex(),
                    before={str(i): b.hex() for i,b in before},
                    expected={str(i): b.hex() for i,b in after})
               for pid,before,after in approved.steps]
    journal = dict(schema='ouman.eh203.bench-draft.v1', created_at=utc(),
                   target_identity=approved.identity.hex(), safety=str(safety_path),
                   safety_sha256=safety['records_sha256'], safety_profile=safety.get('profile','full-discovery'),
                   experimental_firmware=approved.experimental_firmware,
                   experimental_settings=approved.experimental_settings,
                   write_policy=draft_write_policy(approved), confirmation=confirmation,
                   changes=[dict(key=k, old=str(o), new=str(n)) for k,o,n in approved.changes],
                   entries=entries, status='running', persistence_verified=False)
    def save():
        atomic_json(journal_path, journal)
    save()
    final_expected=dict(approved.after)
    not_applied=False
    try:
        for entry, (pid, before, after) in zip(entries, approved.steps):
            notify('check_step', pid)
            if _read(ser, approved) != dict(before):
                raise ValueError('Stale plan before next write')
            entry['status'] = 'write_outcome_unknown'
            def send(tx):
                notify('write', pid)
                return exchange(ser, tx)
            def wait():
                notify('settle', pid)
                settle()
            def readback():
                notify('readback', pid)
                return _read(ser, approved)
            observed = write_and_observe(entry, send=send,
                acknowledge=lambda rx: decode(rx,pid,0), settle=wait,
                read=readback, save=save)
            if observed != dict(after):
                if approved.expanded and len(approved.steps)==1 and observed==dict(before):
                    # No retry or additional write after an acknowledged no-op.
                    # Preserve observed state and report the unsuccessful request.
                    entry['status']='not_applied'
                    not_applied=True
                    final_expected=observed
                    save()
                    notify('not_applied',pid)
                    break
                raise ValueError('Unexpected readback; inspect journal, do not retry')
            entry['status'] = 'verified'
            save()
            notify('verified', pid)
        notify('final_check', 0)
        if _read(ser, approved) != final_expected:
            raise ValueError('Final state mismatch')
        # Fresh observed capture for display; not a synthetic or modified backup.
        post_path = Path(str(journal_path) + '.after.json')
        notify('final_capture', 0)
        result = acquire(ser, post_path, 0.05 if capture_delay is None else capture_delay,
                         progress=progress or (lambda *_: None), **capture_options)
        if approved.partial_layout:
            _, final_state, layout = _partial_state(result)
            if layout != approved.partial_layout:
                raise ValueError('Final capture layout changed; inspect journal, do not retry')
        else:
            _, final_state = _state(result, experimental_firmware=approved.experimental_firmware)
        if block_identity(result) != approved.identity or final_state != final_expected:
            raise ValueError('Final capture mismatch')
        journal.update(status='not_applied' if not_applied else 'complete', verification='readback_only',
                       after_capture=str(post_path), after_sha256=result['records_sha256'])
        save()
        return result
    except Exception as exc:
        journal.update(status='interrupted', error=str(exc))
        save()
        raise


def execute_draft(port, snapshot, approved, safety_path, journal_path, *,
                  confirmation, progress=None, phase=None, mode=None):
    if mode is not None:
        from .connection_policy import authorize_desktop_write
        authorize_desktop_write(mode, approved, confirmation)
    policy=draft_write_policy(approved)
    if approved.experimental_settings:
        from .connection_policy import SERIAL_MODES
        if mode not in SERIAL_MODES:
            raise ValueError('Mapped settings require explicit physical controller mode')
    allowed={'BENCH EXPERIMENTAL'} if policy in ('experimental_firmware','experimental_settings') else {'BENCH'}
    if policy=='routine' or (approved.experimental_settings and mode=='serial'):
        allowed.add('APPLY')
    if confirmation not in allowed:
        raise ValueError('Controller confirmation required: '+ ' or '.join(sorted(allowed)))
    if draft_preview(snapshot, {k: n for k, _, n in approved.changes}, expanded=approved.expanded, experimental_firmware=approved.experimental_firmware, curves=approved.curves, experimental_settings=approved.experimental_settings) != approved:
        raise ValueError('Modified preview')
    with open_serial(port) as ser:
        return _apply_draft(ser, approved, safety_path, journal_path,
                            settle=lambda: time.sleep(5), progress=progress, phase=phase, confirmation=confirmation)
