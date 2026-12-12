"""Read-only, shareable layout evidence for alpha compatibility incidents.

A matching ID/length layout is not evidence that a write is safe.
No serial number, parameter values, paths or raw frames are exported here.
"""
from .backup import (LEGACY_READ_LENGTHS, READ_LENGTHS, firmware_version,
                     verify_file)

PROFILES = {'legacy (1.43)': LEGACY_READ_LENGTHS,
            'modern (2.15/2.16)': READ_LENGTHS}


def layout_evidence(snapshot):
    """Compare a verified capture to each observed reference layout.

    Distinguish rejected IDs from unqueried IDs in a quick capture.
    Scores count observed structural differences, not firmware probabilities.
    """
    verify_file(snapshot, structural_only=True)
    records = {int(k): v for k, v in snapshot['records'].items()}
    accepted = {pid: len(bytes.fromhex(r['data']))
                for pid, r in records.items() if r['status'] == 'accepted'}
    comparisons = {}
    for name, reference in PROFILES.items():
        missing = sorted(pid for pid in reference
                         if pid in records and pid not in accepted)
        unqueried = sorted(set(reference) - set(records))
        extra = sorted(set(accepted) - set(reference))
        changed = {pid: {'expected': reference[pid], 'observed': accepted[pid]}
                   for pid in sorted(set(reference) & set(accepted))
                   if reference[pid] != accepted[pid]}
        comparisons[name] = dict(rejected_expected=missing,
                                 unqueried_expected=unqueried,
                                 unexpected_accepted=extra,
                                 length_mismatches=changed,
                                 differences=len(missing)+len(extra)+len(changed))
    minimum = min(c['differences'] for c in comparisons.values())
    closest = [name for name, c in comparisons.items()
               if c['differences'] == minimum]
    return dict(firmware=firmware_version(snapshot),
                full_discovery=set(records) == set(range(256)),
                accepted_count=len(accepted),
                queried_count=len(records),
                comparisons=comparisons, closest=closest,
                curve_blocks={pid: ('accepted' if pid in accepted else
                                    'rejected' if pid in records else 'unqueried')
                              for pid in (12, 14, 65, 66)})


def layout_report(snapshot, *, fi=False):
    """Human-readable structural evidence, suitable for manual sharing."""
    evidence = layout_evidence(snapshot)
    def t(en, su):
        return su if fi else en

    def ids(values):
        return ', '.join(map(str, values)) or '-'

    lines = [
        t('EH-203 layout evidence', 'EH-203:n rakennehavainnot'),
        'Firmware: ' + evidence['firmware'],
        t('Accepted / queried IDs', 'Hyväksytyt / luetut ID:t') +
        f": {evidence['accepted_count']}/{evidence['queried_count']}",
        t('Full discovery', 'Täysi kartoitus') + ': ' +
        (t('yes', 'kyllä') if evidence['full_discovery'] else t('no', 'ei')),
        t('Closest observed layout(s)', 'Lähimmät havaitut rakenteet') +
        ': ' + ', '.join(evidence['closest']),
    ]
    for name, comparison in evidence['comparisons'].items():
        lines.extend([
            '',
            name,
            t('Expected but rejected IDs', 'Odotetut mutta hylätyt ID:t') +
            ': ' + ids(comparison['rejected_expected']),
            t('Expected but unqueried IDs', 'Odotetut mutta kysymättömät ID:t') +
            ': ' + ids(comparison['unqueried_expected']),
            t('Unexpected accepted IDs', 'Odottamatta hyväksytyt ID:t') +
            ': ' + ids(comparison['unexpected_accepted']),
            t('Length differences (expected -> observed)',
              'Pituuserot (odotettu -> havaittu)') + ': ' +
            (', '.join(f"{pid}: {d['expected']} -> {d['observed']}"
                       for pid, d in comparison['length_mismatches'].items()) or '-'),
        ])
    if all(evidence['curve_blocks'][pid] == 'rejected' for pid in (65, 66)):
        lines.extend(['', t(
            'IDs 65 and 66 were rejected. Five-point curves may be unavailable via RS-232; check the controller LCD menu.',
            'ID:t 65 ja 66 hylättiin. Viisipistekäyrät eivät ehkä ole käytettävissä RS-232:n kautta; tarkista säätimen LCD-valikko.')])
    lines.extend(['', t(
        'Structural similarity does not establish field semantics, write compatibility or the cause of an error.',
        'Rakenteellinen samankaltaisuus ei osoita kenttien merkitystä, kirjoitusyhteensopivuutta tai virheen syytä.')])
    return '\n'.join(lines)
