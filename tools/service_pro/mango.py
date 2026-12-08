"""Read-only Mango R290 profile and Home Assistant state transport."""
import json
import math
import time

import mango_mirror as mirror
from collections import defaultdict
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

PROFILE = json.loads(Path(__file__).with_name('mango_r290.json').read_text(encoding='utf-8'))
REGISTERS = PROFILE['registers']
TIMEOUT = 5
RETRIES = 3
MESSAGE_WAIT = 0.001


def websocket_url(value):
    parts = urlsplit(value.strip())
    if (parts.scheme not in ('http', 'https', 'ws', 'wss') or not parts.hostname
            or parts.username is not None or parts.query or parts.fragment):
        raise ValueError('Syötä Home Assistantin HTTP(S)- tai WS(S)-osoite')
    scheme = 'wss' if parts.scheme in ('https', 'wss') else 'ws'
    path = parts.path.rstrip('/')
    if not path.endswith('/api/websocket'):
        path += '/api/websocket'
    return urlunsplit((scheme, parts.netloc, path, '', ''))


def measurement(register, value=None, *, source=None, raw=None, unit=None, updated=None, entity=None):
    return dict(key=register['id'], label=register['name'], value=value,
                unit=register['unit'] if unit is None else unit, raw=raw,
                quality=register['status'], address=f"FC{register['function']:02d}/{register['address']}",
                data_type=register['type'], scale=register['scale'], source=source,
                updated=updated, entity_id=entity, precision=register['precision'])


def modbus_snapshots(config, stop, tcp, modbus_error):
    """Deduplicate wire reads while keeping both YAML aliases in the output."""
    from contextlib import ExitStack

    addresses = dict.fromkeys((r['function'], r['address']) for r in REGISTERS)
    client = None
    with ExitStack() as connection:
        while not stop.is_set():
            values = {}
            for fc, address in addresses:
                for attempt in range(RETRIES + 1):
                    if stop.is_set():
                        return
                    try:
                        if client is None:
                            client = connection.enter_context(tcp(config))
                    except OSError as error:
                        if attempt == RETRIES:
                            raise ConnectionError(f'TCP-yhteyden avaus epäonnistui: {error}') from error
                        if stop.wait(MESSAGE_WAIT):
                            return
                        continue
                    try:
                        values[fc, address] = client.read(fc, address)[0]
                        break
                    except modbus_error as error:
                        if error.code not in ('MODBUS_EXCEPTION_0x05', 'MODBUS_EXCEPTION_0x06'):
                            break
                        if attempt == RETRIES:
                            break
                    except OSError as error:
                        connection.close()
                        client = None
                        if attempt == RETRIES:
                            raise ConnectionError(f'Modbus FC{fc:02d}/{address}: {error}') from error
                    if stop.wait(MESSAGE_WAIT):
                        return
                if stop.wait(MESSAGE_WAIT):
                    return
            rows = []
            for register in REGISTERS:
                raw = values.get((register['function'], register['address']))
                value = raw
                if value is not None:
                    if register['type'] == 'int16' and value >= 32768:
                        value -= 65536
                    value = round(value * register['scale'], register['precision'])
                rows.append(measurement(register, value, source='Modbus TCP', raw=raw))
            yield rows
            stop.wait(config['interval'])


def entity_index(states, registry):
    by_name = defaultdict(list)
    by_unique_id = defaultdict(list)
    for entry in registry:
        if entry.get('platform') == 'modbus':
            by_unique_id[entry.get('unique_id')].append(entry['entity_id'])
    for state in states:
        entity = state['entity_id']
        name = state.get('attributes', {}).get('friendly_name', '')
        by_name[(entity.partition('.')[0], name.casefold())].append(entity)

    mapping = {}
    for register in REGISTERS:
        domain = 'sensor' if register['function'] == 4 else 'binary_sensor'
        candidates = [e for e in by_unique_id[register['id']] if e.startswith(domain + '.')]
        if not candidates:
            candidates = by_name[(domain, register['name'].casefold())]
        if len(candidates) == 1:
            mapping[register['id']] = candidates[0]
    return mapping


def ha_rows(states, mapping):
    rows = []
    for register in REGISTERS:
        entity = mapping.get(register['id'])
        state = states.get(entity) or {}
        value = state.get('state')
        unit = state.get('attributes', {}).get('unit_of_measurement') if state else None
        if register['type'] == 'bool':
            value = {'on': 1, 'off': 0}.get(value)
        else:
            try:
                value = float(value)
                if not math.isfinite(value):
                    value = None
            except (TypeError, ValueError):
                value = None
        rows.append(measurement(register, value, source='Home Assistant', unit=unit,
                                entity=entity, updated=state.get('last_reported') or state.get('last_updated')))
    return rows


def ha_current_rows(rows, now):
    by_key = {register['id']: register for register in REGISTERS}
    checked = []
    for row in rows:
        current = row
        if row['value'] is not None:
            reported = mirror.timestamp(row['updated'])
            register = by_key.get(row['key'])
            if not mirror.valid_age(reported,now,mirror.POINT_AGE):
                current = dict(row,value=None,quality='stale',reason='point_expired')
            elif register is not None:
                sentinel = mirror.sentinel_word(dict(
                    fc=register['function'],unit=register['unit'],observed_unit=row['unit'],
                    observed_state=row['value'],offset=0,scale=register['scale'],data_type=register['type']))
                if sentinel is not None:
                    current = dict(row,value=None,quality='invalid',sentinel=sentinel,reason='sentinel_candidate')
        checked.append(current)
    return checked


def ha_diagnostic_inputs(rows, now):
    by_key = {register['id']: register for register in REGISTERS}
    accepted = []
    for row in rows:
        register = by_key.get(row['key'])
        reported = mirror.timestamp(row['updated'])
        if row['value'] is None or not mirror.valid_age(reported, now, mirror.POINT_AGE):
            continue
        if register is not None:
            word = mirror.sentinel_word(dict(fc=register['function'], unit=register['unit'],
                                            observed_unit=row['unit'], observed_state=row['value'],
                                            offset=0, scale=register['scale'], data_type=register['type']))
            if row['unit'] != register['unit'] or word is not None:
                continue
        accepted.append(dict(row, reported_at=reported, quality='fresh'))
    return accepted


def ha_external_row(states, entity, *, key, label, units, output_unit):
    state = states.get(entity) or {}
    unit = state.get('attributes', {}).get('unit_of_measurement')
    try:
        value = float(state.get('state'))
    except (ValueError,TypeError):
        return None
    if unit not in units or not math.isfinite(value):
        return None
    return dict(key=key, label=label, address=entity,
                value=value * units[unit], unit=output_unit, raw=None, data_type='number',
                scale=1, quality='ha_meter', updated=state.get('last_reported') or state.get('last_updated'))


def ha_snapshots(config, stop, token, parameter_update=None, observer=None):
    from websockets.sync.client import connect

    with connect(config['ha_url'], proxy=None, open_timeout=TIMEOUT, close_timeout=1,
                 max_size=32 * 1024 * 1024, ping_interval=20, ping_timeout=10) as ws:
        def receive(timeout=TIMEOUT):
            return json.loads(ws.recv(timeout=timeout))

        def send(**message):
            ws.send(json.dumps(message))

        if receive().get('type') != 'auth_required':
            raise ConnectionError('Home Assistant ei pyytänyt tunnistautumista')
        send(type='auth', access_token=token)
        if receive().get('type') != 'auth_ok':
            raise ConnectionError('Home Assistant hylkäsi tunnuksen')

        send(id=1, type='config/entity_registry/list')
        reply = receive()
        registry = reply.get('result', []) if reply.get('success') else []
        send(id=2, type='subscribe_events', event_type='state_changed')
        if not receive().get('success'):
            raise ConnectionError('Home Assistant hylkäsi tilamuutosten tilauksen')
        send(id=3, type='get_states')

        while not stop.is_set():
            reply = receive()
            if reply.get('id') == 3:
                if not reply.get('success'):
                    raise ConnectionError('Home Assistant hylkäsi tilojen lukemisen')
                break
        else:
            return

        states = {state['entity_id']: state for state in reply['result']}
        mapping = entity_index(states.values(), registry)
        watched = set(mapping.values())
        parameter_entities = {e['entity_id'] for e in registry if e.get('platform') == 'mango_tuya_local'}
        if parameter_update:
            parameter_update({e: states[e] for e in parameter_entities & states.keys()}, registry)
        if not watched:
            raise ConnectionError('Mango-profiilin entiteettejä ei löytynyt Home Assistantista')
        optional = [
            (config.get('grid_power_entity'), 'mango_grid_input_kw', 'Koko lämpöpumpun sähköteho',
             {'W':.001,'kW':1}, 'kW'),
            (config.get('liquid_temperature_entity'), 'mango_liquid_temperature',
             'Nestelinjan lämpötila lauhduttimen jälkeen', {'°C':1}, '°C'),
        ]
        watched.update(entity for entity, *_ in optional if entity)

        def rows_with_external():
            rows = ha_rows(states, mapping)
            for entity, key, label, units, output_unit in optional:
                reading = ha_external_row(states, entity, key=key, label=label, units=units,
                                          output_unit=output_unit)
                if reading is not None:
                    if not mirror.valid_age(mirror.timestamp(reading['updated']), time.time(), mirror.POINT_AGE):
                        reading = dict(reading, value=None, quality='stale')
                    rows.append(reading)
            return rows

        if observer:
            observer('initial',states,registry)
        yield rows_with_external()
        if observer:
            send(id=4,type='config/device_registry/list')

        last_sample = time.monotonic()
        dirty = False
        next_sample = time.monotonic() + 1
        while not stop.is_set():
            try:
                message = receive(max(0, next_sample - time.monotonic()))
            except TimeoutError:
                message = {}
            if observer and message.get('id')==4 and message.get('type')=='result' and message.get('success'):
                observer('devices',message.get('result',[]),None)
            if message.get('type') == 'event' and message.get('id') == 2:
                data = message['event']['data']
                entity = data['entity_id']
                if observer:
                    observer('state',entity,data['new_state'])
                if parameter_update and entity in parameter_entities:
                    states[entity] = data['new_state']
                    parameter_update({e: states[e] for e in parameter_entities & states.keys()}, registry)
                if entity in watched:
                    states[entity] = data['new_state']
                    dirty = True
            if time.monotonic() >= next_sample:
                if dirty or (observer and time.monotonic()-last_sample>=5):
                    yield rows_with_external()
                    last_sample=time.monotonic()
                    dirty = False
                next_sample = time.monotonic() + 1
