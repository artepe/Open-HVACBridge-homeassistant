"""Parameter catalogs and session-scoped, read-confirmed setting transactions."""
import json
import re
import sqlite3
import secrets
import time
from contextlib import closing
from pathlib import Path

from drivers.mango_tuya.client import MangoClient
from drivers.ouman import native as ouman_native
from drivers.mango_tuya.protocol import Profile

ROOT = Path(__file__).parent
GITHUB = 'https://github.com/artepe/Open-HVACBridge-homeassistant'
NIBE_SOURCE = GITHUB + '/tree/research/nibe-f1355-emmy-archive-20261208/research/nibe-f1355-emmy'
NIBE_TCP_SOURCE = ('https://www.nibe.eu/download/18.42a6470a1963dded290bb1/'
                   '1746538843623/Technical%20information%20Modbus%20S-Series.pdf')
NIBE_IDENTITY = re.compile(r'\d{1,3}, version: *9445R7, *F1355-28')
NIBE_POINTS_TCP = (
    (1, 'outdoor', 'Ulkolämpötila BT1'), (5, 'supply', 'Menovesi BT2'),
    (7, 'return', 'Paluuvesi BT3'), (8, 'dhw', 'Käyttöveden yläosa BT7'),
    (9, 'dhw_charge', 'Käyttöveden lataus BT6'), (10, 'brine_in', 'Keruun tulo BT10'),
    (11, 'brine_out', 'Keruun paluu BT11'), (12, 'condenser_out', 'Lauhduttimen lähtö BT12'),
    (13, 'discharge', 'Kuumakaasu BT14'), (14, 'liquid', 'Nesteputki BT15'),
    (16, 'suction', 'Imukaasu BT17'), (26, 'room', 'Huone BT50'),
    (39, 'external_supply', 'Ulkoinen menovesi BT25'),
)
OUMAN_POINTS = (
    (54, 'L1 menoveden minimi', 5, 95, '°C'), (55, 'L1 menoveden maksimi', 5, 95, '°C'),
    *((number, f'L1 lämpökäyrä {temp} °C', 0, 100, '°C')
      for number, temp in zip((67, 69, 71, 73, 75), (-20, -10, 0, 10, 20))),
    (91, 'L1 kesäsulku', 5, 95, 'raw'), (126, 'L1 suurin muutosnopeus', 1, 50, 'raw'),
    (127, 'L1 menoveden asetus', 0, 95, '°C'), (134, 'L1 hienosäätö', -4, 4, '°C'),
)

MANGO = Profile.load()
MANGO_TEXT = json.loads((ROOT/'drivers/mango_tuya/descriptions.json').read_text())
THERMIA = json.loads((ROOT/'catalog/thermia.json').read_text())
NIBE_ARCHIVE = json.loads((ROOT/'catalog/nibe_emmy.json').read_text())
NIBE_RESEARCH = {item['id']: item for item in NIBE_ARCHIVE['definitions']}


def parameter(key, name, address, manufacturer, model, firmware, source, *,
              category='Mittaukset', datatype='', unit='', minimum=None, maximum=None,
              description='', writable=False, verified=False, readable=True):
    return dict(key=str(key), name=name, address=str(address), manufacturer=manufacturer,
                model=model, firmware=firmware, source=source, category=category, datatype=datatype,
                unit=unit, minimum=minimum, maximum=maximum, description=description,
                read=readable, write=writable, verification='Verified' if verified else 'Research')


def catalog(kind, firmware, nibe_points, labels):
    if kind == 'mango':
        titles = {group['group']: group['title'] for group in MANGO_TEXT['groups']}
        return [parameter(p.key, p.name, p.id_hex, 'Mango Energy', 'R290', '—',
                          GITHUB+'/blob/main/docs/MANGO_TUYA_LOCAL.md', category=titles[p.group],
                          datatype='int16 raw', unit='raw', minimum=p.lower, maximum=p.upper,
                          description=MANGO_TEXT['parameters'].get(p.key, {}).get('description', ''))
                for p in MANGO.parameters.values()]
    if kind == 'thermia':
        version = firmware
        fallback = version == '9.01'
        definitions = THERMIA['versions'].get('14' if fallback else version, [])
        source = THERMIA['sources'].get('14' if fallback else version, '')
        names = THERMIA['labels'].get('14' if fallback else version, {})
        return [parameter(f'{fc}/{address}', names.get(f'{fc}/{address}', f'FC{fc:02d}/{address}'),
                          f'FC{fc:02d}/{address}', 'Thermia', 'Genesis', version, source,
                          category=('Lämpökäyrä' if fc == 3 and 6 <= address <= 12 else
                                    'Käyttövesi' if 'hot water' in names.get(f'{fc}/{address}', '').lower()
                                    else f'FC{fc:02d}'),
                          unit=unit or '', datatype='bit' if fc <= 2 else 'word',
                          description=f'Sivu {page}. ' + ('Genesis 14 -vertailukartta.' if fallback else ''),
                          readable=not fallback)
                for fc, address, divisor, unit, page, word, hint in definitions]
    if kind == 'nibe_tcp':
        return [parameter(address, name, f'FC04/{address}', 'NIBE', firmware, '—',
                          NIBE_TCP_SOURCE, datatype='s16', unit='°C')
                for address, _, name in NIBE_POINTS_TCP]
    if kind == 'ouman_native':
        common = ('Ouman', 'EH-201/V', '1.28', ouman_native.TREND)
        fields = [parameter(f'{field.address}/0x{field.mask:X}' if field.mask else field.address,
                            ouman_native.LABELS[field.key],
                            f'{field.address}/0x{field.mask:X}' if field.mask else field.address,
                            *common, unit=field.unit or '',
                            datatype='bit' if field.mask else f"{'i' if field.signed else 'u'}{field.size*8}",
                            description='Lukureitti havaittu. Kentän merkitys valmistajan EH-201/V-profiilista.',
                            verified=True)
                  for field in ouman_native.EH201V.fields]
        return fields + [parameter(16, 'Käyttöveden asetuslohko', 16, *common,
                                   category='Asetukset', datatype='31-byte HEX',
                                   description='Lohko luettu EH-201/V:stä. Yksittäiset kentät odottavat varmennusta.')]
    if kind == 'ouman':
        return [parameter(address, name, f'PROPERTY {address}', 'Ouman', 'EH-800B', '—',
                          GITHUB+'/blob/main/docs/EH800B_CONTROLS.md', category='L1',
                          datatype='number', unit=unit, minimum=lo, maximum=hi, readable=False,
                          description='Itsenäistä USB-takaisinlukua ei ole todennettu.')
                for address, name, lo, hi, unit in OUMAN_POINTS]
    points = {addr: (labels.get(key, key), unit) for addr, key, _, unit in nibe_points}
    return [parameter(addr, points.get(addr, (entry.get('label', ''), ''))[0],
                      f'RI {addr}', 'NIBE', 'F1355-28', '9445R7', NIBE_SOURCE,
                      category='Lämpökäyrä' if addr == 47007 else 'Mittaukset',
                      unit=points.get(addr, ('', ''))[1], datatype='integer',
                      minimum=6 if addr == 47007 else None, maximum=7 if addr == 47007 else None,
                      description=entry.get('verification', ''),
                      writable=addr == 47007, verified=addr == 47007, readable=addr in points)
            for addr in sorted(points.keys() | NIBE_RESEARCH.keys())
            for entry in [NIBE_RESEARCH.get(addr, {})]]


def ha_mango_parameters(states, registry, now):
    """Match published Mango integration anchors and preserve HA report freshness."""
    permitted = {entry['entity_id'] for entry in registry
                 if entry.get('platform') == 'mango_tuya_local' and entry.get('device_id')
                 and not entry.get('disabled_by') and entry['entity_id'].startswith(('number.', 'select.'))}
    candidates = {}
    ambiguous = set()
    for entity_id in permitted & states.keys():
        state = states[entity_id] or {}
        attrs = state.get('attributes', {})
        key = f"{attrs.get('parameter_group')}:{attrs.get('parameter_slot')}"
        param = MANGO.parameters.get(key)
        if not param or attrs.get('parameter_id') != param.id_hex or state.get('state') in ('unknown','unavailable'):
            continue
        stamp = attrs.get('data_received_at')
        if type(stamp) not in (int,float) or not -10 <= now - stamp <= 300:
            continue
        value = attrs.get('raw_value')
        if type(value) is not int or not -32768 <= value <= 32767:
            continue
        if key in candidates:
            ambiguous.add(key)
        candidates[key] = dict(value=value, time=stamp, quality='ha_parameter_report',
                               write_permission=attrs.get('write_permission'))
    return {key: value for key, value in candidates.items() if key not in ambiguous}


class NibeCurve:
    setting = '47007'

    def __init__(self, client):
        self.client = client
        self.identity = client.identity
        self.device = client.device
        if not NIBE_IDENTITY.fullmatch(self.identity):
            raise ValueError('NIBE-malli tai firmware ei täsmää')

    def read(self, key):
        if key != self.setting:
            raise ValueError('Parametri ei ole sallittu')
        return self.client.read([47007])[0]

    def write(self, key, before, value):
        if (key != self.setting or type(before) is not int or type(value) is not int
                or {before, value} != {6, 7} or self.read(key) != before):
            raise ValueError('NIBE-kirjoituksen ajuritarkistus hylättiin')
        self.client.write_curve(value)


class Journal:
    def __init__(self, database):
        self.database = database
        with closing(database()) as db, db:
            db.execute('''CREATE TABLE IF NOT EXISTS parameter_changes(
                id TEXT PRIMARY KEY, created REAL NOT NULL, device TEXT NOT NULL,
                identity TEXT NOT NULL, parameter TEXT NOT NULL, original INTEGER NOT NULL,
                target INTEGER NOT NULL, status TEXT NOT NULL, verified REAL)''')
            if 'session' not in {row[1] for row in db.execute('PRAGMA table_info(parameter_changes)')}:
                db.execute('ALTER TABLE parameter_changes ADD COLUMN session TEXT')
            db.execute('CREATE TABLE IF NOT EXISTS parameter_favorites(key TEXT PRIMARY KEY)')
            db.execute('''CREATE TABLE IF NOT EXISTS parameter_backups(
                id TEXT PRIMARY KEY, created REAL NOT NULL, label TEXT NOT NULL,
                profile TEXT NOT NULL, content TEXT NOT NULL)''')

    def blocked(self):
        with closing(self.database()) as db:
            return db.execute("SELECT EXISTS(SELECT 1 FROM parameter_changes WHERE status IN ('pending','uncertain'))").fetchone()[0] == 1

    def begin(self, plan, session=None):
        change_id = secrets.token_hex(16)
        with closing(self.database()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            if db.execute("SELECT 1 FROM parameter_changes WHERE status IN ('pending','uncertain') LIMIT 1").fetchone():
                raise RuntimeError('Aiempi muutos on epävarma')
            db.execute('''INSERT INTO parameter_changes(
                           id,created,device,identity,parameter,original,target,status,verified,session)
                           VALUES (?,?,?,?,?,?,?,?,NULL,?)''',
                       (change_id, time.time(), plan['device'], plan['identity'], plan['parameter'],
                        plan['original'], plan['target'], 'pending', session))
        return change_id

    def finish(self, change_id, verified):
        with closing(self.database()) as db, db:
            db.execute('UPDATE parameter_changes SET status=?, verified=? WHERE id=?',
                       ('verified' if verified else 'uncertain', time.time() if verified else None, change_id))

    def changes(self):
        with closing(self.database()) as db:
            db.row_factory = sqlite3.Row
            return [dict(row) for row in db.execute('''SELECT id, created, identity, parameter,
                original, target, status, verified, session FROM parameter_changes ORDER BY created DESC LIMIT 100''')]

    def restoration(self, change_id, adapter):
        with closing(self.database()) as db:
            match = db.execute('''SELECT parameter, target, original FROM parameter_changes
                                  WHERE id=? AND identity=? AND device=? AND status='verified' ''',
                               (change_id, adapter.identity, adapter.device)).fetchone()
        if match is None:
            raise ValueError('Palautukseen tarvitaan saman laitteen varmennettu muutos')
        return dict(zip(('parameter', 'expected', 'value'), match))

    def favorites(self, key=None, favorite=None):
        with closing(self.database()) as db, db:
            if key is not None:
                if not isinstance(key, str) or not 1 <= len(key) <= 120 or type(favorite) is not bool:
                    raise ValueError('Virheellinen suosikkiparametri')
                if favorite:
                    db.execute('INSERT OR IGNORE INTO parameter_favorites VALUES (?)', (key,))
                else:
                    db.execute('DELETE FROM parameter_favorites WHERE key=?', (key,))
            return [row[0] for row in db.execute('SELECT key FROM parameter_favorites')]

    def backup(self, label, profile, rows):
        if not isinstance(label, str) or not label.strip() or len(label) > 80 or not rows:
            raise ValueError('Anna varmuuskopion nimi ja lue asetukset')
        with closing(self.database()) as db, db:
            db.execute('INSERT INTO parameter_backups VALUES(?,?,?,?,?)',
                       (secrets.token_hex(16), time.time(), label.strip(), profile, json.dumps(rows)))

    def backups(self):
        with closing(self.database()) as db:
            return [dict(id=id_, time=stamp, label=label, profile=profile, rows=json.loads(rows))
                    for id_, stamp, label, profile, rows in db.execute(
                        'SELECT * FROM parameter_backups ORDER BY created DESC LIMIT 30')]


def preview(adapter, request):
    key, expected, target = (request.get(k) for k in ('parameter', 'expected', 'value'))
    if key != adapter.setting or type(expected) is not int or type(target) is not int or {expected, target} != {6, 7}:
        raise ValueError('Hyväksytty muutos on vain F1355-28:n lämpökäyrä 47007 välillä 6 ↔ 7')
    if adapter.read(key) != expected:
        raise ValueError('Nykyinen arvo ei vastaa esikatselua')
    return dict(parameter=key, original=expected, target=target,
                identity=adapter.identity, device=adapter.device)


def apply(journal, open_adapter, plan, *, session=None):
    change_id = None
    try:
        with open_adapter() as adapter:
            request = dict(parameter=plan['parameter'], expected=plan['original'], value=plan['target'])
            if preview(adapter, request) != plan:
                raise ValueError('Laitteen tunniste muuttui')
            change_id = journal.begin(plan,session)
            adapter.write(plan['parameter'], plan['original'], plan['target'])
            if adapter.read(plan['parameter']) != plan['target']:
                raise RuntimeError('Takaisinluku ei täsmää')
        journal.finish(change_id, True)
    except BaseException as error:
        if change_id is not None:
            journal.finish(change_id, False)
            raise RuntimeError('Tulos epävarma. Muut kirjoitukset on keskeytetty.') from error
        raise
    return plan['target']


def mango_group(host, device_id, key, group):
    if not isinstance(host, str) or not re.fullmatch(r'[A-Za-z0-9._:-]{1,253}', host):
        raise ValueError('Tarkista Tuya-isäntä')
    if not isinstance(device_id, str) or not re.fullmatch(r'[A-Za-z0-9]{6,80}', device_id):
        raise ValueError('Tarkista Tuya-laitetunnus')
    if not isinstance(key, str) or len(key) != 16 or type(group) is not int or group not in MANGO.sections:
        raise ValueError('Tarkista Tuya-avain ja kategoria')
    client = MangoClient(host, device_id, key, MANGO)
    try:
        snapshot = client.read_group(group)
        return {p.key: dict(value=field.value, minimum=field.lower, maximum=field.upper, time=snapshot.received_at)
                for p in MANGO.parameters.values() if p.group == group for field in [snapshot.field(p)]}
    except Exception as error:
        raise RuntimeError(f'Tuya-kategorian luku epäonnistui ({type(error).__name__})') from None
    finally:
        client.close()
