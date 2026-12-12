"""Plan active curve points, not curve-mode changes.

Legacy ID12/14 writes and unverified firmware remain experimental.
Only the known active coordinate bytes are sent; predicted mirrors are
checked by the shared transaction engine, never written separately.
"""
from decimal import Decimal
from .backup import READ_LENGTHS, OBSERVED_PROFILE, inspection_profile, firmware_version
from .curves import decode_curve, decode_legacy_curve


def _data(snapshot,pid):
    rec=snapshot['records'].get(str(pid),{})
    return bytes.fromhex(rec['data']) if rec.get('status')=='accepted' else None


def active_curve(snapshot,pid):
    if pid not in (65,66):
        raise ValueError('Unknown heating circuit')
    data=_data(snapshot,pid)
    if data is not None:
        return decode_curve(data)
    # No modern curve blocks: only a complete discovery or its observed
    # successor establishes that they are unavailable, not an arbitrary read.
    if (_data(snapshot,65) is None and _data(snapshot,66) is None and
            (len(snapshot['records'])==256 or snapshot.get('profile')==OBSERVED_PROFILE)):
        legacy=_data(snapshot,12 if pid==65 else 14)
        if legacy is not None:
            return decode_legacy_curve(legacy)
    raise ValueError('No recognized curve layout')


def coordinates(curve,pid):
    prefix='l1' if pid==65 else 'l2'
    ys=(1,3,5) if curve.mode==1 else (1,2,3,4,5)
    keys={f'{prefix}_curve_y{i}':(j,1) for j,i in enumerate(ys)}
    if curve.mode==0:
        keys.update({f'{prefix}_curve_x{i+1}':(i,0) for i in (1,2,3)})
    return keys


def point_values(curve,pid,points):
    points=tuple(tuple(p) for p in points)
    if (len(points)!=len(curve.active) or any(len(p)!=2 for p in points)
            or points[0][0]!=-20 or points[-1][0]!=20
            or (curve.mode==1 and tuple(x for x,y in points)!=(-20,0,20))):
        raise ValueError('Curve point count or fixed outdoor coordinates differ')
    return {key:points[i][axis] for key,(i,axis) in coordinates(curve,pid).items()}


def plan(snapshot,values,*,experimental_firmware=False):
    from .bench_parameter import Draft,_partial_state
    profile=inspection_profile(snapshot)
    if (firmware_version(snapshot)!='2.15' or profile!='modern') and not experimental_firmware:
        raise ValueError('Experimental firmware/layout requires test controller')
    identity,state,layout=_partial_state(snapshot,allow_modern_quick=True)
    circuits={65 if k.startswith('l1_curve_') else 66 if k.startswith('l2_curve_') else -1
              for k in values}
    if -1 in circuits or len(circuits)>1:
        raise ValueError('One heating circuit per transaction')
    target=dict(state)
    changes=[]
    steps=()
    if circuits:
        pid=next(iter(circuits))
        original=active_curve(snapshot,pid)
        keys=coordinates(original,pid)
        if set(values)-set(keys):
            raise ValueError('Only active curve coordinates can be changed')
        points=[list(p) for p in original.active]
        for key,(i,axis) in keys.items():
            if key not in values:
                continue
            new=Decimal(str(values[key]))
            if not new.is_finite() or new!=new.to_integral_value():
                raise ValueError('Curve coordinates require whole degrees')
            old=Decimal(points[i][axis])
            if new!=old:
                changes.append((key,old,new))
                points[i][axis]=int(new)
        if (not all(a[0]<b[0] for a,b in zip(points,points[1:]))
                or not all(5<=y<=120 for x,y in points)):
            raise ValueError('Curve coordinates outside setting range or order')
        if changes:
            mirror=12 if pid==65 else 14
            if len(state.get(mirror,b''))!=31:
                raise ValueError('Missing curve settings block')
            if original.provisional:
                # The older format has no separate mode/coordinate block.
                target[mirror]=bytes(y for x,y in points)+state[mirror][3:]
                wire_pid=mirror
            else:
                data=bytearray(state[pid])
                if state[mirror][:3]!=bytes(data[i] for i in (1,3,5)):
                    raise ValueError('Initial curve mirror mismatch')
                if original.mode==1:
                    for offset,(_,y) in zip((1,3,5),points):
                        data[offset]=y
                else:
                    data[1:6]=bytes(y for x,y in points)
                    for offset,(x,_) in zip((6,7,8),points[1:4]):
                        data[offset]=x & 255
                target[pid]=bytes(data)
                target[mirror]=bytes(data[i] for i in (1,3,5))+state[mirror][3:]
                wire_pid=pid
            steps=((wire_pid,tuple(state.items()),tuple(target.items())),)
    return Draft(identity,READ_LENGTHS[1],tuple(state.items()),tuple(target.items()),
                 tuple(changes),steps,expanded=True,experimental_firmware=experimental_firmware,
                 curves=True,partial_layout=layout)


def production_curve(approved):
    """Apply the same production envelope to either modern active curve type."""
    if approved.experimental_firmware or dict(approved.partial_layout)!=READ_LENGTHS or not approved.steps:
        return False
    pid=approved.steps[0][0]
    if pid not in (65,66):
        return False
    curve=decode_curve(dict(approved.after)[pid])
    return (all(15<=y<=70 for x,y in curve.active)
            and all(a[1]>=b[1] for a,b in zip(curve.active,curve.active[1:])))
