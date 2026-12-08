"""Local session index, Home Assistant inventory and quality-aware analysis."""
import csv
import io
import json
import math
import re
import threading
import time
from contextlib import closing

from mango_mirror import timestamp, valid_age

FRESH_AGE = 300
QUALITY_EXCLUDED = {'stale','invalid','sentinel','zero_ambiguous','unknown','unavailable','missing'}
ENTITY_DOMAINS = {'sensor','binary_sensor','number','select','climate','switch','fan','cover','water_heater'}
ENTITY_PATTERN = re.compile(r'[a-z0-9_]+\.[a-z0-9_]+')
PREF_FIELDS = {'selection','favorites','groups','styles','cards','cop_source','automatic','buildings','templates','alarm_notifications'}


def finite(value):
    return type(value) in (int,float,bool) and math.isfinite(value)


def description(value, limit=140):
    return value[:limit] if isinstance(value,str) else ''


class Inventory:
    def __init__(self):
        self.items = {}
        self.registry = {}
        self.devices = {}
        self.previous = {}

    def reset(self, states, registry):
        self.items.clear()
        self.previous.clear()
        self.devices.clear()
        self.registry = {entry['entity_id']: entry for entry in registry
                         if isinstance(entry.get('entity_id'),str) and not entry.get('disabled_by')}
        for state in states.values():
            self.update(state.get('entity_id'),state)

    def update(self, entity, item):
        if not isinstance(entity,str) or not ENTITY_PATTERN.fullmatch(entity):
            return
        if not isinstance(item,dict):
            self.items.pop(entity,None)
            return
        attributes = item.get('attributes', {})
        domain = entity.split('.')[0]
        observed = item.get('state')
        state_class = description(attributes.get('device_class'))
        value = None
        if domain in ENTITY_DOMAINS and state_class not in ('timestamp','date'):
            if observed in ('on','off'):
                value = int(observed=='on')
            else:
                try:
                    candidate = float(observed)
                    if finite(candidate):
                        value = candidate
                except (TypeError,ValueError,OverflowError):
                    pass
        reported = timestamp(item.get('last_reported') or item.get('last_updated'))
        previous = self.previous.get(entity)
        if reported is not None and (previous is None or reported > previous[0]):
            self.previous[entity] = (reported, reported-previous[0] if previous else None)
        entry = self.registry.get(entity,{})
        self.items[entity] = dict(key='ha:'+entity, entity_id=entity, domain=domain,
                                  label=description(attributes.get('friendly_name')) or entity,
                                  integration=description(entry.get('platform')),
                                  device_id=description(entry.get('device_id')),
                                  classification=state_class, unit=description(attributes.get('unit_of_measurement'),24),
                                  reported_at=reported, raw=None, address='', value=value,
                                  datatype='number' if finite(value) else 'state',
                                  observed=description(observed,64) if domain in ENTITY_DOMAINS else '',
                                  period=self.previous.get(entity,(None,None))[1])

    def set_devices(self, rows):
        self.devices = {x['id']: x for x in rows if isinstance(x.get('id'),str)}

    def rows(self, now, keys=None):
        for item in self.items.values() if keys is None else (
                self.items[key.removeprefix('ha:')] for key in keys
                if key.startswith('ha:') and key.removeprefix('ha:') in self.items):
            device = self.devices.get(item['device_id'],{})
            valid = valid_age(item['reported_at'],now,FRESH_AGE)
            valid_value = item['value'] if valid else None
            yield dict(item, value=valid_value, quality=('stale' if not valid else
                        'measured' if finite(valid_value) else 'state_only'),
                       manufacturer=description(device.get('manufacturer')),
                       model=description(device.get('model')),
                       firmware=description(device.get('sw_version')),
                       device=description(device.get('name_by_user') or device.get('name')))


def usable(row, at):
    value = row.get('value')
    if not finite(value) or row.get('quality') in QUALITY_EXCLUDED:
        return None
    reported = row.get('reported_at')
    if reported is None and row.get('updated'):
        reported = timestamp(row['updated'])
        if reported is None:
            return None
    if reported is not None and not valid_age(reported,at,FRESH_AGE):
        return None
    return float(value)


def readings(sample, at):
    rows = {}
    for row in sample.get('rows',[]) + sample.get('workbench_entities',[]):
        rows[row['key']] = (usable(row,at),row.get('unit') or '',row.get('label',row['key']),
                            row.get('reported_at') or timestamp(row.get('updated')),row.get('quality'),row.get('address'))
    for row in sample.get('mango_diagnostics',[]):
        rows[row['key']] = (row.get('value'),row['unit'],row['label'],None,'calculated','')
    for key,value in sample.get('derived',{}).items():
        rows[key] = (value,'K',key,None,'calculated','')
    return rows


class Recorder:
    def __init__(self, database):
        self.database = database
        self.lock = threading.RLock()
        with closing(database()) as db, db:
            db.execute('CREATE TABLE IF NOT EXISTS workbench_preferences(key TEXT PRIMARY KEY, payload TEXT)')
            db.execute('''CREATE TABLE IF NOT EXISTS workbench_recordings(
                session TEXT PRIMARY KEY, label TEXT, site TEXT, mode TEXT, identity TEXT,
                transport TEXT, started REAL, ended REAL, status TEXT)''')
        self.prefs = self.preferences()

    def preferences(self):
        with closing(self.database()) as db:
            return {key: json.loads(value) for key,value in db.execute('SELECT key,payload FROM workbench_preferences')}

    def save(self, request):
        if not isinstance(request,dict) or not request.keys() <= PREF_FIELDS:
            raise ValueError('Tuntematon työtilan asetus')
        for name,value in request.items():
            if name in ('selection','favorites','cards') and (
                    not isinstance(value,list) or len(value)>150
                    or any(not isinstance(key,str) or not 1<=len(key)<=180 for key in value)):
                raise ValueError('Mittausvalinta ei kelpaa')
            if name in ('automatic','alarm_notifications') and type(value) is not bool:
                raise ValueError('Virheellinen tallennusasetus')
            if name=='cop_source' and (not isinstance(value,str) or (value and not value.startswith('ha:sensor.'))):
                raise ValueError('COP-lähteen tulee olla HA-mittausentiteetti')
            if len(json.dumps(value))>36_000:
                raise ValueError('Työtilan asetus on liian suuri')
        with self.lock, closing(self.database()) as db, db:
            db.executemany('INSERT OR REPLACE INTO workbench_preferences VALUES(?,?)',
                           [(key,json.dumps(value)) for key,value in request.items()])
            self.prefs = {**self.prefs,**request}
        return self.prefs

    def capture(self, db, session, sample, transport):
        at = sample['time']
        with self.lock:
            current = db.execute('SELECT status FROM workbench_recordings WHERE session=?',(session,)).fetchone()
            status = current[0] if current else ('recording' if self.prefs.get('automatic',True) else 'idle')
            db.execute('''INSERT INTO workbench_recordings VALUES(?,?,?,?,?,?,?,NULL,?)
                ON CONFLICT(session) DO UPDATE SET mode=excluded.mode,identity=excluded.identity,
                transport=excluded.transport''',
                (session,'','',sample['mode'],sample.get('identity'),transport,at,status))
            if status=='recording':
                db.execute('INSERT INTO samples VALUES(?,?,?)',(session,at,json.dumps(sample,ensure_ascii=False,allow_nan=False)))

    def control(self, session, request):
        action = request.get('action')
        options = dict(start='recording',pause='paused',resume='recording',stop='stopped')
        if not session or action not in options:
            raise ValueError('Avaa ensin yhteys tai simulaatio')
        label = description(request.get('label'),100)
        site = description(request.get('site'),100)
        now = time.time()
        with closing(self.database()) as db, db:
            db.execute('''INSERT INTO workbench_recordings VALUES(?,?,?,NULL,NULL,NULL,?,?,?)
                ON CONFLICT(session) DO UPDATE SET status=excluded.status,ended=excluded.ended,
                label=COALESCE(NULLIF(excluded.label,''),label),
                site=COALESCE(NULLIF(excluded.site,''),site)''',
                (session,label,site,now,now if action=='stop' else None,options[action]))
        return {'status':options[action]}

    def end(self, session):
        if session:
            with closing(self.database()) as db, db:
                db.execute("UPDATE workbench_recordings SET status='stopped',ended=? WHERE session=? AND ended IS NULL",
                           (time.time(),session))

    def sessions(self):
        with closing(self.database()) as db:
            db.row_factory = __import__('sqlite3').Row
            return [dict(row) for row in db.execute('''
                SELECT s.session, MIN(s.time) AS first, MAX(s.time) AS last, COUNT(*) AS count,
                    COALESCE(r.label,'') AS label, COALESCE(r.site,'') AS site, r.mode, r.identity,
                    r.transport, COALESCE(r.status,'historical') AS status
                FROM samples s LEFT JOIN workbench_recordings r ON r.session=s.session
                GROUP BY s.session ORDER BY last DESC LIMIT 200''')]

    def range(self, session, start, end, keys):
        if not isinstance(session,str) or len(session)>80 or not isinstance(keys,list) or len(keys)>24:
            raise ValueError('Virheellinen mittausjakso')
        start = float(start or 0)
        end = float(end or (time.time()+1))
        if not all(map(math.isfinite,(start,end))) or start>end:
            raise ValueError('Virheellinen aikaväli')
        if any(not isinstance(key,str) or not 1<=len(key)<=180 for key in keys):
            raise ValueError('Virheellinen mittaustunniste')
        series = {key:dict(key=key,label=key,unit='',points=[]) for key in keys}
        accumulators = {key:[0,0.0,0.0,float('inf'),float('-inf')] for key in keys}
        units = {}
        last = None
        with closing(self.database()) as db:
            clause='FROM samples WHERE session=? AND time BETWEEN ? AND ?'
            total=db.execute('SELECT COUNT(*) '+clause,(session,start,end)).fetchone()[0]
            stride=max(1,math.ceil(total/6000))
            records=db.execute('SELECT time,data '+clause+' ORDER BY time',(session,start,end))
            count=0
            for stamp,data in records:
                count+=1
                current=readings(json.loads(data),stamp)
                if last is not None and stamp-last>15:
                    for item in series.values():
                        item['points'].append([last+0.001,None,'gap'])
                for key,item in series.items():
                    value,unit,label,reported,quality,_=current.get(key,(None,'',key,None,'missing',''))
                    point=[stamp,value,quality]
                    if key in current:
                        item['label']=label
                    if finite(value):
                        units.setdefault(key,unit)
                        item['unit']=units[key]
                        if units[key]!=unit:
                            value=None
                            point=[stamp,None,'unit_changed']
                    if finite(value):
                        accum=accumulators[key]
                        accum[0]+=1
                        delta=value-accum[1]
                        accum[1]+=delta/accum[0]
                        accum[2]+=delta*(value-accum[1])
                        accum[3]=min(accum[3],value)
                        accum[4]=max(accum[4],value)
                    previous=item['points'][-1] if item['points'] else None
                    if (stride==1 or count%stride==1 or count==total or
                            (previous is not None and (previous[1] is None)!=(value is None))):
                        item['points'].append(point)
                last=stamp
            events=[dict(time=at,name=name,value=value) for at,name,value in db.execute(
                'SELECT created,name,value FROM service_events WHERE session=? AND created BETWEEN ? AND ? ORDER BY created LIMIT 200',
                (session,start,end))]
            events.extend(dict(time=at,name=label,value=1) for at,label in db.execute(
                'SELECT opened,label FROM workbench_alerts WHERE session=? AND opened BETWEEN ? AND ? ORDER BY opened LIMIT 200',
                (session,start,end)))
        for key,item in series.items():
            n,mean,m2,minimum,maximum=accumulators[key]
            item['statistics']=(dict(count=n,minimum=minimum,maximum=maximum,average=mean,
                                     deviation=math.sqrt(max(0,m2/n))) if n else {'count':0})
        return dict(series=list(series.values()),events=sorted(events,key=lambda e:e['time']),count=count,
                    stride=stride)

    def frame(self, session, at):
        with closing(self.database()) as db:
            row = db.execute('SELECT data FROM samples WHERE session=? AND time<=? ORDER BY time DESC LIMIT 1',
                             (session,float(at))).fetchone()
        return json.loads(row[0]) if row else {}

    def export(self, options):
        start=float(options.get('from') or 0)
        end=float(options.get('to') or time.time()+1)
        keys=options.get('keys',[])
        if not isinstance(keys,list) or len(keys)>24 or any(not isinstance(k,str) for k in keys):
            raise ValueError('Virheellinen vientivalinta')
        out=io.StringIO()
        writer=csv.writer(out)
        writer.writerow(['unix_time','entity','value','unit','quality'])
        with closing(self.database()) as db:
            records=db.execute('SELECT time,data FROM samples WHERE session=? AND time BETWEEN ? AND ? ORDER BY time',
                               (options['session'],start,end))
            for stamp,data in records:
                current=readings(json.loads(data),stamp)
                for key in keys:
                    value,unit,_,_,quality,_=current.get(key,(None,'','',None,'missing',''))
                    safe_key = "'"+key if key.startswith(('=','+','-','@','\t','\r')) else key
                    safe_unit = "'"+unit if unit.startswith(('=','+','-','@','\t','\r')) else unit
                    writer.writerow([stamp,safe_key,value,safe_unit,quality])
        return out.getvalue()
