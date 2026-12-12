"""Local, privacy-conscious incident summary; no device access or networking."""
import platform

from . import __version__
from .backup import load
from .layout_diagnostics import layout_report
from .registry import FIELDS

ISSUES_URL = 'https://github.com/ollavarma-create/ouman-eh203/issues'
OPERATIONS = {
    'parameter_write': ('Parameter write', 'Parametrin kirjoitus'),
    'curve_write': ('Heating curve write', 'Lämmityskäyrän kirjoitus'),
    'restore': ('Restore', 'Palautus'),
}
STATES = frozenset(('running', 'interrupted', 'complete', 'partial',
                    'verified', 'not_applied', 'not_started',
                    'write_outcome_unknown'))
FIELD_NAMES = frozenset(f[0] for f in FIELDS)


def read_local(path):
    if path is not None:
        try:
            return load(path)
        except (OSError, ValueError, TypeError):
            pass
    return None


def incident_report(operation, snapshot=None, *, source=None, journal=None,
                    safety=None, simulated=False, fi=False):
    """Only share whitelisted metadata and structural evidence by default.

    Exception strings, full backups, raw frames, setting values and file
    paths remain local. Missing evidence is not evidence of no writes.
    """
    def t(en, su):
        return su if fi else en

    lines = [
        t('EH-203 Manager incident report', 'EH-203 Managerin virheraportti'),
        'Manager: ' + __version__,
        'OS: ' + platform.system(),
        t('Operation', 'Toiminto') + ': ' + OPERATIONS[operation][int(fi)],
        t('Environment', 'Ympäristö') + ': ' +
        (t('Simulator', 'Simulaattori') if simulated else
         t('Physical controller', 'Fyysinen säädin')),
    ]
    if isinstance(journal, dict):
        state = journal.get('status')
        if isinstance(state, str) and state in STATES:
            lines.append(t('Journal status', 'Journalin tila') + ': ' + state)
        entries = journal.get('entries')
        if isinstance(entries, list):
            for entry in entries:
                if not isinstance(entry, dict):
                    continue
                pid, state = entry.get('id'), entry.get('status')
                if (type(pid) is int and 0 <= pid <= 255 and
                        isinstance(state, str) and state in STATES):
                    lines.append(f'ID {pid}: {state}')
        changes = journal.get('changes')
        if isinstance(changes, list):
            keys = sorted({c['key'] for c in changes if isinstance(c, dict)
                           and isinstance(c.get('key'), str)
                           and c['key'] in FIELD_NAMES})
            if keys:
                lines.append(t('Parameters', 'Parametrit') + ': ' + ', '.join(keys))
    else:
        lines.append(t('Journal unavailable; write outcome not established.',
                       'Journalia ei saatavilla; kirjoituksen tulosta ei ole selvitetty.'))
    for heading, capture in (
        (t('Target before operation', 'Kohde ennen toimintoa'), snapshot),
        (t('Safety capture', 'Turvavarmuuskopio'), safety),
        (t('Restore source', 'Palautuksen lähde'), source),
    ):
        if capture is None and heading != t('Target before operation', 'Kohde ennen toimintoa'):
            continue
        lines.extend(['', heading])
        try:
            lines.append(layout_report(capture, fi=fi))
        except (ValueError, KeyError, TypeError, AttributeError, IndexError):
            lines.append(t('No verified capture available.',
                           'Varmennettua varmuuskopiota ei saatavilla.'))
    lines.extend(['', t('Steps to reproduce / error message (add manually):',
                        'Toistamisvaiheet / virheilmoitus (lisää käsin):'),
                  '', t('Review the report before posting publicly.',
                        'Tarkista raportti ennen julkista lähettämistä.')])
    return '\n'.join(lines)
