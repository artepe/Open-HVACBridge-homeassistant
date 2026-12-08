"""Read-only ingestion and diagnostics for the Mango HAOS snapshot."""
import json
import math
import time
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, build_opener

POLL_SECONDS = 5
SNAPSHOT_AGE = 20
POINT_AGE = 300
CLOCK_TOLERANCE = 10
INPUT_SKEW = 30
SENTINELS = {0x8044, 0x8042}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def snapshot_url(value):
    parts = urlsplit(value.strip())
    if (parts.scheme not in ('http', 'https') or not parts.hostname
            or parts.username is not None or parts.query or parts.fragment
            or parts.path.rstrip('/') != '/snapshot'
            or any(c.isspace() or ord(c) < 32 for c in value.strip())):
        raise ValueError('Syötä peilin HTTP(S)-osoite, joka päättyy /snapshot')
    if parts.port == 0:
        raise ValueError('Virheellinen peilin portti')
    return parts._replace(path='/snapshot').geturl()


def fetch_snapshot(url):
    with build_opener(ProxyHandler({}), NoRedirect()).open(url, timeout=4) as response:
        payload = response.read(1_048_577)
        if response.status != 200 or len(payload) > 1_048_576:
            raise ValueError('Virheellinen peilin HTTP-vastaus')
    return json.loads(payload)


def timestamp(value):
    try:
        stamp = datetime.fromisoformat(value)
        return stamp.timestamp() if stamp.utcoffset() is not None else None
    except (TypeError, ValueError, OverflowError, OSError):
        return None


def valid_age(stamp, now, limit):
    return stamp is not None and -CLOCK_TOLERANCE <= now - stamp <= limit


def sentinel_word(point):
    if point['fc'] != 4:
        return None
    raw = point.get('raw_register')
    if raw is not None:
        return raw if type(raw) is int and raw in SENTINELS else None
    # The mirror clears raw_register on stale states. Reconstruct only exact
    # matches from the preserved HA observation with matching units.
    if point.get('unit') != point.get('observed_unit'):
        return None
    try:
        word = ((Decimal(str(point.get('observed_state'))) - Decimal(str(point['offset'])))
                / Decimal(str(point['scale'])))
        if not word.is_finite() or word != word.to_integral_value(rounding=ROUND_HALF_UP):
            return None
        word = int(word)
        lo, hi = (-32768, 32767) if point['data_type'] == 'int16' else (0, 65535)
        if lo <= word <= hi and (word & 0xFFFF) in SENTINELS:
            return word & 0xFFFF
    except (ArithmeticError, KeyError, ValueError):
        pass
    return None


def normalize(snapshot, previous, now):
    if (not isinstance(snapshot, dict) or snapshot.get('schema_version') != 1
            or snapshot.get('source') != 'home_assistant_state_mirror'):
        raise ValueError('Tuntematon peilin otosmuoto')
    points = snapshot.get('points')
    if not isinstance(points, list) or not points or len(points) != snapshot.get('defined_points'):
        raise ValueError('Peilin mittausotos on vajaa')
    taken = timestamp(snapshot.get('timestamp'))
    fresh = (snapshot.get('snapshot_fresh') is True and not snapshot.get('error')
             and valid_age(taken, now, SNAPSHOT_AGE))
    rows = []
    keys = set()
    for point in points:
        key = point['unique_id']
        if not isinstance(key, str) or not key or key in keys:
            raise ValueError('Peilin mittauspisteen tunniste on virheellinen')
        keys.add(key)
        stamp = point.get('last_reported')
        reported = timestamp(stamp)
        upstream = point.get('quality')
        raw = point.get('raw_register')
        value = point.get('value')
        word = sentinel_word(point)
        reason = upstream
        if word is not None:
            quality, reason = 'invalid', f'sentinel_candidate_0x{word:04X}'
        elif not fresh or upstream in ('stale_state', 'snapshot_unavailable'):
            quality = 'stale'
            if not fresh and upstream == 'ok':
                reason = 'snapshot_expired'
        elif upstream != 'ok':
            quality = 'invalid'
        elif not valid_age(reported, now, POINT_AGE):
            quality = 'stale' if reported is not None and reported < now else 'invalid'
            reason = 'point_expired' if quality == 'stale' else 'invalid_report_time'
        elif (type(raw) is not int or not 0 <= raw <= 65535
              or type(value) not in (int, float, bool) or not math.isfinite(value)
              or (point['fc'] == 2 and (raw not in (0, 1) or value != raw))):
            quality, reason = 'invalid', 'invalid_value'
        else:
            old = previous.get(key)
            quality = 'unchanged' if old and old['value'] == value else 'fresh'
            reason = ('same_report' if old['updated'] == stamp else 'same_value'
                      ) if quality == 'unchanged' else 'ok'
        accepted = quality in ('fresh', 'unchanged')
        rows.append(dict(key=key, label=point['name'], unit=point.get('unit') or '',
                         value=value if accepted else None, raw=raw, updated=stamp,
                         reported_at=reported, observed=point.get('observed_state'),
                         observed_unit=point.get('observed_unit'), sentinel=word,
                         source_quality=upstream, quality=quality, reason=reason,
                         address=f"FC{point['fc']:02d}/{point['address']}",
                         entity_id=point.get('entity_id'), data_type=point['data_type'],
                         scale=point['scale'], offset=point['offset'], precision=3))
    return rows, dict(snapshot_timestamp=snapshot.get('timestamp'), snapshot_at=taken,
                      snapshot_fresh=fresh, hardware_verified=snapshot.get('hardware_verified') is True)


def expire_rows(rows, now, *, snapshot_fresh):
    return [dict(row, quality='stale', value=None,
                 reason='snapshot_expired' if not snapshot_fresh else 'point_expired')
            if row['value'] is not None and
            (not snapshot_fresh or not valid_age(row['reported_at'], now, POINT_AGE))
            else row for row in rows]


def diagnostics(rows):
    by_key = {row['key']: row for row in rows if row['value'] is not None}
    results = []

    def derive(key, label, unit, inputs, formula, valid=lambda *values: True):
        matches = [by_key.get(point) for point, _ in inputs]
        value, reason = None, 'Mittaus puuttuu tai sen laatu estää laskennan'
        if all(row and row['unit'] == expected for row, (_, expected) in zip(matches, inputs)):
            times = [row['reported_at'] for row in matches]
            values = [row['value'] for row in matches]
            if max(times) - min(times) > INPUT_SKEW:
                reason = 'Lähtömittausten aikaero ylittää 30 s'
            elif not valid(*values):
                reason = 'Lähtömittausten arvot laskenta-alueen ulkopuolella'
            else:
                value, reason = round(formula(*values), 3), ''
        results.append(dict(key=key, label=label, unit=unit, value=value, reason=reason))

    water = [('hp_menovesi', '°C'), ('hp_paluuvesi', '°C')]
    derive('water_delta', 'Veden meno − paluu', 'K', water, lambda supply, ret: supply - ret)
    derive('water_power', 'Lämpöteho vesipuolella (vesiarvio)', 'kW',
           water + [('hp_water_pump_flow', 'L/h')],
           lambda supply, ret, flow: 4.18 * flow * (supply - ret) / 3600,
           lambda supply, ret, flow: flow >= 0)
    flow_input = [('hp_water_pump_flow', 'L/h')]
    derive('mango_cop', 'COP · lämpöteho / mitattu kokonaisottoteho', '',
           water + flow_input + [('mango_grid_input_kw','kW')],
           lambda supply, ret, flow, power: 4.18 * flow * (supply - ret) / (3600 * power),
           lambda supply, ret, flow, power: flow > 0 and power > 0 and supply > ret)
    derive('subcool_estimate', 'Alijäähtyminen', 'K',
           [('hp_cond_sat_temperature', '°C'), ('mango_liquid_temperature', '°C')],
           lambda saturation, liquid: saturation - liquid)
    derive('calculated_superheat', 'Laskettu imutulistus', 'K',
           [('hp_suction_temperature', '°C'), ('hp_evap_sat_temperature', '°C')],
           lambda suction, saturation: suction - saturation)
    derive('superheat_difference', 'Laskettu tulistus − säätimen tulistus', 'K',
           [('hp_suction_temperature', '°C'), ('hp_evap_sat_temperature', '°C'),
            ('hp_main_eev_superheat_actual', '°C')],
           lambda suction, saturation, controller: suction - saturation - controller)
    derive('pressure_delta', 'Korkea- ja matalapaineen erotus', 'bar',
           [('hp_high_pressure', 'bar'), ('hp_low_pressure', 'bar')], lambda high, low: high - low)
    derive('saturation_delta', 'Lauhdutus- ja höyrystymislämpötilan erotus', 'K',
           [('hp_cond_sat_temperature', '°C'), ('hp_evap_sat_temperature', '°C')],
           lambda cond, evap: cond - evap)
    derive('condenser_water_approach', 'Lauhdutuslämpötila − menovesi', 'K',
           [('hp_cond_sat_temperature','°C'),('hp_menovesi','°C')],lambda sat, water: sat-water)
    derive('evaporator_ambient_approach', 'Ulkoilma − höyrystyminen (ulkoanturi)', 'K',
           [('hp_ulkolampotila','°C'),('hp_evap_sat_temperature','°C')],lambda ambient, sat: ambient-sat)
    derive('compressor_error', 'Kompressorin nopeuspoikkeama (toteuma − tavoite)', 'rps',
           [('hp_running_speed', 'rps'), ('hp_compressor_target_speed', 'rps')],
           lambda actual, target: actual - target)
    for fan in (1, 2):
        derive(f'fan_{fan}_error', f'Puhallin {fan} · nopeuspoikkeama (toteuma − tavoite)', 'rpm',
               [(f'hp_fan_{fan}_rpm_actual', 'rpm'), (f'hp_fan_{fan}_rpm_target', 'rpm')],
               lambda actual, target: actual - target)
    return results
