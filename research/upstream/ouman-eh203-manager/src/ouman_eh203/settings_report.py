"""Read-only, human-readable backup reports. No serial or Qt dependencies."""
from .backup import inspection_fields, inspection_profile, firmware_version, firmware_warning
from .curves import decode_legacy_curve
from .metadata import PARAMETERS
from .schedules import decode_pair

MANUALS = {
    'fi': 'https://ouman.fi/documentbank/EH-203__manual__fi.pdf',
    'en': 'https://ouman.fi/documentbank/EH-203__manual__en.pdf',
}


def report_text(snapshot, lang='fi'):
    if lang not in MANUALS:
        raise ValueError('Unsupported report language')
    fi = lang == 'fi'
    def t(a, b):
        return a if fi else b
    profile = inspection_profile(snapshot)
    if profile == 'raw':
        raise ValueError('Unknown settings layout; inspect raw JSON')
    fields = inspection_fields(snapshot)
    firmware = firmware_version(snapshot)
    ident = bytes.fromhex(snapshot['records']['1']['data'])
    lines = [
        t('OUMAN EH-203 – ASETUSRAPORTTI', 'OUMAN EH-203 – SETTINGS REPORT'),
        t('Varmuuskopioitu (UTC): ', 'Captured (UTC): ') + snapshot['created_at'],
        'Firmware: ' + firmware,
        t('Laitetunniste (hex): ', 'Device identity (hex): ') + ident[:9].hex(),
        'SHA-256: ' + snapshot['records_sha256'],
        t('Ohjekirja: ', 'Manual: ') + MANUALS[lang],
        '',
        t('Raportti sisältää tulkitut tunnetut asetukset, ei kaikkia säätimen asetuksia.',
          'Report contains interpreted known settings, not all controller settings.'),
        t('Tarkista arvot LCD-valikoista ennen käsin palauttamista. Säilytä myös alkuperäinen JSON.',
          'Check values against LCD menus before manual restoration. Keep the original JSON.'),
        t('Raportti ei ole kirjoituslupa eikä takaa automaattista palautettavuutta.',
          'Report is not write authorization or a guarantee of automatic restoration.'),
    ]
    warning = firmware_warning(firmware, fi)
    if warning:
        lines.append(warning)
    if firmware == '2.16':
        lines.append(t('2.16: lohkorakenne vastaa 2.15-profiilia; kenttien tulkinta on alustava.',
                       '2.16: block layout matches the 2.15 profile; field interpretation is provisional.'))
    if profile == 'legacy':
        lines.append(t('Legacy: kaikki tulkitut arvot ovat alustavia; tarkista LCD.',
                       'Legacy: all interpreted values are provisional; check LCD.'))
    groups = [('l1', 'L1'), ('l2', 'L2'), ('dhw', t('LV', 'DHW')),
              ('r1', 'R1'), ('r2', 'R2'), ('other', t('Muut asetukset', 'Other settings'))]
    for prefix, title in groups:
        lines.extend(['', title, '-' * len(title)])
        for key, field in fields.items():
            group = key.split('_', 1)[0]
            if group not in ('l1','l2','dhw','r1','r2'):
                group = 'other'
            if group != prefix:
                continue
            meta = PARAMETERS[key]
            if '_curve_' in key and not key.endswith('_curve_type'):
                # Coordinates are presented together below, not as individual settings.
                continue
            label = meta['label'].get(lang) or key
            value = field['value']
            choices = meta.get('choices') or {}
            choice = choices.get(field['raw'])
            if choice:
                value = choice[lang] + ' (' + value + ')'
            elif field['unit'] == 'enum':
                value += t(' (koodi; tarkista LCD)', ' (code; check LCD)')
            elif field['unit']:
                value += ' ' + field['unit']
            page = meta['manual_page'].get(lang)
            ref = (t('s. ', 'p. ') + str(page)) if page is not None else t('sivu tuntematon', 'page unknown')
            lines.append(f'{label}: {value} | {ref}')
            menu = meta.get('menu_path', {}).get(lang)
            if menu:
                lines.append('  ' + ' > '.join(menu))
            if meta.get('documentation_status') in ('pending','unresolved'):
                lines.append('  ' + t('Tulkinta epävarma: ', 'Interpretation uncertain: ') + key)
        if prefix in ('l1','l2') and profile == 'legacy':
            try:
                pid = 12 if prefix == 'l1' else 14
                curve = decode_legacy_curve(bytes.fromhex(snapshot['records'][str(pid)]['data']))
                lines.append(t('Alustava 3-pistekäyrä:', 'Provisional three-point curve:'))
                lines.extend(f'  {x} °C → {y} °C' for x, y in curve.active)
            except ValueError:
                lines.append(t('Käyrää ei voida tulkita.', 'Curve could not be decoded.'))
        elif prefix in ('l1','l2'):
            mode = fields[prefix+'_curve_type']['raw']
            if mode in (0,1):
                indices = (1,2,3,4,5) if mode == 0 else (1,3,5)
                lines.append(t('Säätökäyrä (ulkolämpötila → menovesi):', 'Heating curve (outdoor → supply):'))
                for i in indices:
                    x = -20 if i == 1 else 20 if i == 5 else 0 if mode == 1 else fields[f'{prefix}_curve_x{i}']['value']
                    y = fields[f'{prefix}_curve_y{i}']['value']
                    lines.append(f'  {x} °C → {y} °C')
            else:
                lines.append(t('Tuntematon käyrätyyppi; tarkista LCD.', 'Unknown curve type; check LCD.'))
    lines.extend(['', t('Aikaohjelmat (raakakoodit)', 'Schedules (raw event codes)')])
    try:
        if profile == 'legacy':
            raise ValueError('Legacy schedules not validated')
        blocks = {i: bytes.fromhex(snapshot['records'][str(i)]['data']) for i in range(4,10)}
        for pair in (4,6,8):
            rows = decode_pair(blocks[pair], blocks[pair+1], pair)
            lines.append(f'ID {pair}/{pair+1}:')
            if not rows:
                lines.append('  ' + t('Ei tapahtumia', 'No events'))
            for minute, mask, kind in rows:
                lines.append(f'  {minute//60:02d}:{minute%60:02d} | mask=0x{mask:02X} | event=0x{kind:02X}')
    except ValueError:
        lines.append(t('Aikaohjelman tulkinta epäonnistui; tarkista LCD ja JSON.',
                       'Schedule decoding failed; inspect LCD and JSON.'))
    lines.extend(['', t('Tuntemattomat ja kartoittamattomat kentät: alkuperäinen JSON.',
                       'Unknown and unmapped fields: original JSON.')])
    return '\n'.join(lines) + '\n'
