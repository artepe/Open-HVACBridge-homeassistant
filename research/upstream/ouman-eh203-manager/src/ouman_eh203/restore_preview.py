"""Offline assessment only; never authorizes or executes writes."""
from .backup import verify_file, verify_read_profile, known_fields, inspection_profile
from .restore import compatibility, block_identity, plan
from .restore import IDS, restore_report, verify_restore_capture
from .validation import block

def preview(source, target, *, adaptive=False, mode=None):
    for snap in (source, target):
        verify_file(snap, structural_only=True)
    report = compatibility(block_identity(source), block_identity(target))
    report.update(steps=[], fields=[], excluded_ids=[], source_hash=source['records_sha256'],
                  target_hash=target['records_sha256'])
    report['compatible'] = all(inspection_profile(snap) == 'modern' for snap in (source, target))
    if not report['compatible']:
        report['status'] = 'unsupported_layout'
        report['excluded_ids'] = list(range(256))
        return report
    for snap in (source, target):
        verify_restore_capture(snap)
    desired = known_fields(source, read_only_profile=True)['fields']
    current = known_fields(target, read_only_profile=True)['fields']
    report['fields'] = [(key, current[key]['value'], desired[key]['value'], desired[key]['unit'])
                        for key in sorted(desired)]
    report['excluded_ids'] = sorted(set(range(256))-set(IDS))
    if all(block(source,i)==block(target,i) for i in IDS):
        report['status'] = 'no_changes'
        return report
    try:
        options = dict(allow_device_mismatch=True,
                       allow_firmware_mismatch=report['experimental'])
        if adaptive:
            options['adaptive'] = True
        if mode is not None:
            options['mode'] = mode
        steps = plan(source, target, **options)
    except ValueError as exc:
        report['status'] = 'blocked'
        report['reason'] = str(exc)
        return report
    report['steps'] = [pid for pid, _, _ in steps]
    report['status'] = 'preview_only'
    if adaptive:
        final = steps[-1][2] if steps else {i:block(target,i) for i in IDS}
        projected = restore_report(source,final)
        report['projected'] = projected
        if not steps:
            report['status'] = 'manual_only'
    return report


def adaptive_preview(source,target,*,mode=None):
    return preview(source,target,adaptive=True,mode=mode)

