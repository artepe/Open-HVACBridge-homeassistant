"""Validated restore engine with explicit isolated bench entry point."""
from .backup import verify_file, verify_read_profile, atomic_json, observed_profile
from pathlib import Path
import json
import os
import time
from .protocol import request, write_frame, decode
from .transport import exchange
from .simulator import SimulatedSerial
from .validation import propose, block, BENCH_FIELDS
from .registry import FIELDS
from decimal import Decimal
from .schedules import semantic_key, equivalent_readback
from .transaction import write_and_observe
from .connection_policy import PRODUCTION, TEST_DEVICE
from .experimental_parameters import MAP, available_values, plan_state, validate_production_values

IDS=(4,5,6,7,8,9,12,13,14,16,17,43,44,47,65,66)
ORDER=(65,66,12,13,16,43,44,14,47,4,6,8)

# A matching structural profile alone does not establish write behavior.
# Firmware is evidence for warnings, never an identity-level allowlist.
PROFILE = 'eh203-layout-v1'


def compatibility(source_identity, target_identity):
    if len(source_identity)!=9 or len(target_identity)!=9:
        raise ValueError('Incomplete identity')
    if source_identity[4:7]!=b'203' or target_identity[4:7]!=b'203':
        raise ValueError('Unsupported model')
    return dict(device_mismatch=source_identity[:4]!=target_identity[:4],
                firmware_mismatch=source_identity[8]!=target_identity[8],
                source_firmware=source_identity[8],target_firmware=target_identity[8],
                compatible=True,  # model identity only; plan validates both full layouts
                experimental=(source_identity[8] != 215 or target_identity[8] != 215),
                profile=PROFILE)

def authorize(source_identity,target_identity,allow_device_mismatch=False,allow_firmware_mismatch=False):
    report=compatibility(source_identity,target_identity)
    if report['device_mismatch'] and not allow_device_mismatch:
        raise ValueError('Different controller: explicit device confirmation required')
    if report['experimental'] and not allow_firmware_mismatch:
        raise ValueError('Untested firmware: explicit experimental firmware confirmation required')
    return report

def verify_restore_capture(snapshot):
    verify_read_profile(snapshot)
    # Full discovery and integrity-checked observed captures are both usable.
    # A matching modern layout is still required; an arbitrary partial read
    # or legacy snapshot cannot enter the existing restore engine.
    observed_profile(snapshot)


def plan(source,current,*,allow_device_mismatch=False,allow_firmware_mismatch=False,adaptive=False,mode=None):
    for snap in (source,current):
        verify_restore_capture(snap)
    authorize(block_identity(source),block_identity(current),allow_device_mismatch,allow_firmware_mismatch)
    validate_restore_mode(mode,block_identity(source),block_identity(current))
    return build(source,{i:block(current,i) for i in IDS},adaptive=adaptive,mode=mode)


def validate_restore_mode(mode,source_identity,target_identity):
    if mode not in (None,PRODUCTION,TEST_DEVICE,'backup'):
        raise ValueError('Unknown restore mode')
    if mode==PRODUCTION and (target_identity[8]!=215 or source_identity[8] not in (215,216)):
        raise ValueError('Production restore requires target 2.15 and source 2.15 or 2.16')

def block_identity(s):
    return bytes.fromhex(s['records']['1']['data'])[:9]

def build(source,before,*,persist_curves=False,adaptive=False,skip_ids=(),mode=None):
    state=dict(before)
    steps=[]
    def add(pid,expected,force=False):
        nonlocal state
        if expected!=state or force:
            steps.append((pid,dict(state),dict(expected)))
            state=dict(expected)
    if state[65][0]==state[66][0]==1 and block(source,65)[0]==block(source,66)[0]==0:
        expected=dict(state)
        for i in (65,66):
            expected[i]=bytes(1)+state[i][1:]
        # Do not switch mode unless both desired curves can be planned.
        try:
            if adaptive:
                propose(source,66,propose(source,65,expected))
        except ValueError:
            pass
        else:
            add(65,expected)
            persist_curves=True
    for pid in ORDER:
        if pid in skip_ids:
            continue
        if mode is not None and pid in (12,13,14,16,44,47):
            # One group per block; a rejected group must not hide other
            # independent groups. Preserve all non-mapped bytes and mirrors.
            desired = available_values({i:block(source,i) for i in IDS})
            values = {key:value for key,value in desired.items() if MAP[key][0]==pid}
            try:
                changes, _, expected = plan_state(state,values)
                if mode==PRODUCTION:
                    validate_production_values(changes,expected)
                add(pid,expected)
            except ValueError:
                if not adaptive:
                    raise
            continue
        try:
            expected=propose(source,pid,state)
        except ValueError:
            if not adaptive:
                raise
            # Fall back to independent mapped fields only. Relay, pressure,
            # digital input, curves and schedules are coupled groups.
            if pid in (12,13,14,16):
                for candidate in _independent_proposals(source,pid,state):
                    try:
                        expected=propose(_field_source(source,state,pid,*candidate[1:]),pid,state)
                    except ValueError:
                        continue
                    add(pid,expected)
            continue
        if pid in (4,6,8):
            intermediate=dict(state)
            intermediate[pid]=expected[pid]
            add(pid,intermediate)
            add(pid+1,expected)
        else:
            add(pid,expected,force=persist_curves and pid in (65,66))
    if adaptive:
        # A coupled pump configuration is attempted only when every required
        # exact transition is valid. Other configurations remain manual.
        if mode is None:
            for pid,expected in _pump_proposals(source,state):
                add(pid,expected)
        return steps
    desired={i:block(source,i) for i in IDS}
    for name,i,offset,width,*_ in FIELDS:
        if state[i][offset:offset+width]!=desired[i][offset:offset+width]:
            raise ValueError('Unrestored known field: '+name)
    if semantic_key(state)!=semantic_key(desired) or state[43]!=desired[43]:
        raise ValueError('Unrestored schedule or digital dependency')
    # ID17 has no validated serial write step yet. A matching Dig3 mirror alone
    # cannot prove that the complete measurement routing is restored.
    remaining = [i for i, (a,b) in enumerate(zip(state[17], desired[17])) if a != b]
    if remaining:
        raise ValueError('Unrestored measurement routing offsets: ' + ', '.join(map(str, remaining)))
    return steps

def _pump_proposals(source,state):
    """Reuse the individually tested, isolated pump transitions as a group."""
    from .bench_parameter import exact_probe_proposal
    if block(source,44)[9:11]!=bytes((0,5)):
        return []
    if state[44][9]!=0 or state[44][10] not in (0,5):
        return []
    steps=[]
    current=dict(state)
    for key,pid,offset in (('r1_config',44,10),
                           ('pump_summer_threshold',44,8),
                           ('l1_summer_valve_close',12,22),
                           ('l2_summer_valve_close',14,18)):
        value=block(source,pid)[offset]
        if current[pid][offset]==value:
            continue
        try:
            actual_pid,expected=exact_probe_proposal(current,key,value)
        except ValueError:
            return []
        steps.append((actual_pid,expected))
        current=expected
    return steps


def _independent_proposals(source,pid,state):
    """Use a fresh observed baseline for each independent field candidate.

    The caller constructs each proposal from the latest planned state;
    coupled fields remain grouped.
    """
    for name,i,offset,width,*_ in FIELDS:
        if i!=pid or name not in BENCH_FIELDS.get(pid,()):
            continue
        # These fields require coupled final-state validation or a mirror.
        if name.endswith(('supply_min','supply_max','parallel_shift')):
            continue
        desired=block(source,pid)[offset:offset+width]
        if state[pid][offset:offset+width]==desired:
            continue
        yield name, offset, width, desired


def _field_source(source,state,pid,offset,width,desired):
    # Synthetic proposal only, never persisted or treated as a backup.
    records={str(i):{'data':b.hex()} for i,b in state.items()}
    old=state[pid]
    records[str(pid)]={'data':(old[:offset]+desired+old[offset+width:]).hex()}
    return {'records':records}


def restore_report(source,state):
    """Report only the observed known fields and separately scoped dependencies."""
    desired={i:block(source,i) for i in IDS}
    fields=[]
    for name,pid,offset,width,signed,factor,unit in FIELDS:
        def value(blocks):
            return str(Decimal(int.from_bytes(blocks[pid][offset:offset+width],
                       'big',signed=signed))*Decimal(factor))
        fields.append((name,value(state),value(desired),unit))
    unresolved=[]
    try:
        if semantic_key(state)!=semantic_key(desired):
            unresolved.append('schedules')
    except ValueError:
        unresolved.append('schedules')
    if state[43]!=desired[43]:
        unresolved.append('digital_inputs')
    if state[17]!=desired[17]:
        unresolved.append('measurement_routing')
    # Also disclose raw differences outside the known field report. Shared
    # schedule relocation alone is not a configuration difference.
    raw_differences=[i for i in IDS if state[i]!=desired[i]]
    remaining=sum(a!=b for _,a,b,_ in fields)
    return dict(fields=fields,remaining=remaining,unresolved=unresolved,
                raw_differences=raw_differences,
                complete=not remaining and not unresolved,
                excluded_ids=sorted(set(range(256))-set(IDS)))


def adaptive_plan(source,current,**kwargs):
    return plan(source,current,adaptive=True,**kwargs)


def _execute(sim,source,steps,log,*,target_identity=None,allow_device_mismatch=False,allow_firmware_mismatch=False,journal_path=None,settle=lambda:None, mode_wait=lambda:None, clock=time.monotonic, stable_seconds=0, mode_timeout=60, progress=None, adaptive=False, mode=None, safety_sha256=None):
    notify = progress or (lambda *_: None)
    total = len(steps)
    notify('check',0,total,0)
    verify_restore_capture(source)
    def read():
        return {i:decode(exchange(sim,request(i)),i,len(block(source,i))) for i in IDS}
    actual=decode(exchange(sim,request(1)),1,len(bytes.fromhex(source['records']['1']['data'])))[:9]
    if actual!=(target_identity if target_identity is not None else block_identity(source)):
        raise ValueError('Target differs from approved identity')
    authorization = authorize(block_identity(source),actual,allow_device_mismatch,allow_firmware_mismatch)
    validate_restore_mode(mode,block_identity(source),actual)
    if steps!=build(source,read(),adaptive=adaptive,mode=mode):
        raise ValueError('Stale or modified plan')
    journal=None
    if journal_path is not None:
        journal_path=Path(journal_path)
        journal=dict(schema='ouman.eh203.restore-journal.v1',source_sha256=source['records_sha256'],
                     target_identity=actual.hex(),source_identity=block_identity(source).hex(),
                     protocol_profile=PROFILE,experimental=authorization['experimental'],
                     status='running',persistence_verified=False,entries=[])
        if mode is not None:
            journal.update(connection_mode=mode,safety_sha256=safety_sha256)
        with journal_path.open('x') as f:
            json.dump(journal,f)
            f.flush()
            os.fsync(f.fileno())
        atomic_json(journal_path,journal)
    def save():
        if journal is not None:
            atomic_json(journal_path,journal)
    steps=[(p,dict(b),dict(e)) for p,b,e in steps]
    not_applied=set()
    for index,(pid,before,expected) in enumerate(steps):
        notify('check_step',index+1,total,pid)
        if decode(exchange(sim,request(1)),1,len(bytes.fromhex(source['records']['1']['data'])))[:9]!=actual:
            raise ValueError('Target identity changed')
        if read()!=before:
            raise ValueError('Stale plan')
        entry={'id':pid,'status':'write_outcome_unknown','tx':write_frame(pid,expected[pid]).hex()}
        log.append(entry)
        if journal is not None:
            journal['entries'].append(entry)
            entry['before']={str(k):v.hex() for k,v in before.items()}
            entry['expected']={str(k):v.hex() for k,v in expected.items()}
        def send(tx):
            notify('write',index+1,total,pid)
            return exchange(sim,tx)
        def wait():
            notify('settle',index+1,total,pid)
            settle()
        def readback():
            notify('readback',index+1,total,pid)
            return read()
        observed=write_and_observe(entry, send=send,
            acknowledge=lambda rx: decode(rx,pid,0), settle=wait, read=readback, save=save)
        if (adaptive and pid in (13,16,47) and observed==before and observed!=expected):
            # Valid ACK followed by an unchanged monitored state: do not retry
            # this block. Only resume if the remaining authorized payloads
            # are identical after re-planning from actual readback.
            not_applied.add(pid)
            entry['status']='not_applied'
            save()
            remaining=build(source,observed,adaptive=True,skip_ids=not_applied,mode=mode)
            approved=[(p,e[p]) for p,_,e in steps[index+1:] if p not in not_applied]
            if [(p,e[p]) for p,_,e in remaining]!=approved:
                raise ValueError('Unapplied write requires new authorization')
            entry['replanned_ids']=[p for p,_,_ in remaining]
            steps[index+1:]=remaining
            total=len(steps)
            save()
            notify('not_applied',index+1,total,pid)
            continue
        if pid==65 and before[65][0]==1 and expected[65][0]==0:
            # Validate every sample; only intermediate Y coordinates may drift.
            def validate(sample):
                allowed=dict(expected)
                for j in (65,66):
                    b=bytearray(allowed[j])
                    for k in (2,4):
                        if not b[k-1]>=sample[j][k]>=b[k+1]:
                            raise ValueError('Invalid interpolated curve')
                        b[k]=sample[j][k]
                    allowed[j]=bytes(b)
                if sample!=allowed:
                    raise ValueError('Unexpected mode transition')
            notify('stabilize',index+1,total,pid)
            started=stable_since=clock()
            entry['mode_samples']=[]
            while True:
                now=clock()
                entry['mode_samples'].append(dict(elapsed=now-started,
                    blocks={str(k):v.hex() for k,v in observed.items()}))
                entry['observed']={str(k):v.hex() for k,v in observed.items()}
                save()
                validate(observed)
                if now-started>=mode_timeout:
                    raise ValueError('Mode stabilization timeout')
                if now-stable_since>=stable_seconds:
                    break
                mode_wait()
                sample=read()
                if sample!=observed:
                    stable_since=clock()
                observed=sample
            remaining=build(source,observed,persist_curves=True,adaptive=adaptive,mode=mode)
            approved=[(p,e[p]) for p,_,e in steps[index+1:]]
            if [(p,e[p]) for p,_,e in remaining]!=approved:
                raise ValueError('Mode transition requires new write authorization')
            entry['replanned_ids']=[p for p,_,_ in remaining]
            steps[index+1:]=remaining
        elif observed!=expected:
            # Only accept a completed shared schedule pair, with no pending shared writes.
            if pid!=7 or any(p in (4,5,6,7) for p,_,_ in steps[index+1:]) or not equivalent_readback(observed,expected):
                raise ValueError('Unexpected readback')
            # Rebase remaining steps on the observed physical layout.
            for _,b,e in steps[index+1:]:
                for j in (4,5,6,7):
                    b[j]=e[j]=observed[j]
        entry['observed']={str(k):v.hex() for k,v in observed.items()}
        entry['status']='verified'
        save()
        notify('verified',index+1,total,pid)
    notify('final_check',total,total,0)
    if adaptive and decode(exchange(sim,request(1)),1,len(bytes.fromhex(source['records']['1']['data'])))[:9]!=actual:
        raise ValueError('Target identity changed before final readback')
    result=read()
    if adaptive:
        report=restore_report(source,result)
        report['not_applied_ids']=sorted(not_applied)
    elif build(source,result,mode=mode):
        raise ValueError('Final state still requires restore')
    if journal is not None:
        journal['status']='partial' if adaptive and not report['complete'] else 'complete'
        journal['verification']='readback_only'
        if adaptive:
            journal['result']=report
        save()
    notify('complete',total,total,0)
    return report if adaptive else result

def recovery_preview(sim,source,journal_path,*,allow_device_mismatch=False,allow_firmware_mismatch=False):
    """Read actual state, never replay a logged command. No writes."""
    if type(sim) is not SimulatedSerial:
        raise TypeError('Simulation only')
    verify_restore_capture(source)
    journal=json.loads(Path(journal_path).read_text())
    if journal.get('schema')!='ouman.eh203.restore-journal.v1' or journal.get('source_sha256')!=source['records_sha256']:
        raise ValueError('Journal/source mismatch')
    actual=decode(exchange(sim,request(1)),1,len(bytes.fromhex(source['records']['1']['data'])))[:9]
    if actual.hex()!=journal['target_identity']:
        raise ValueError('Recovery target mismatch')
    authorize(block_identity(source),actual,allow_device_mismatch,allow_firmware_mismatch)
    state={i:decode(exchange(sim,request(i)),i,len(block(source,i))) for i in IDS}
    # A partial schedule may be unsupported; fail closed rather than replay.
    return build(source,state)


def execute_simulated(sim,source,steps,log,**kwargs):
    if type(sim) is not SimulatedSerial:
        raise TypeError('Simulation only')
    return _execute(sim,source,steps,log,**kwargs)

def execute_bench(port,source,current,log,*,journal_path,confirmation,allow_device_mismatch=False,allow_firmware_mismatch=False,progress=None,adaptive=False,mode=None):
    """Physical restore; production policy is explicit, never inferred."""
    from .transport import open_serial
    import time
    if mode not in (None,PRODUCTION,TEST_DEVICE):
        raise ValueError('Physical restore requires a serial controller mode')
    required = 'APPLY' if mode==PRODUCTION else 'BENCH'
    if confirmation!=required or journal_path is None:
        raise ValueError('Restore confirmation and journal required: '+required)
    steps=plan(source,current,allow_device_mismatch=allow_device_mismatch,
               allow_firmware_mismatch=allow_firmware_mismatch,adaptive=adaptive,mode=mode)
    with open_serial(port) as ser:
        return _execute(ser,source,steps,log,target_identity=block_identity(current),
                        allow_device_mismatch=allow_device_mismatch,
                        allow_firmware_mismatch=allow_firmware_mismatch,
                        journal_path=journal_path,settle=lambda:time.sleep(5),
                        mode_wait=lambda:time.sleep(2),stable_seconds=10,progress=progress,adaptive=adaptive,
                        mode=mode,safety_sha256=current['records_sha256'])


def execute_adaptive_bench(*args,**kwargs):
    return execute_bench(*args,adaptive=True,**kwargs)


def execute_adaptive_simulated(*args,**kwargs):
    return execute_simulated(*args,adaptive=True,**kwargs)
