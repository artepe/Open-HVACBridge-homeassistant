"""Engineering observations and local threshold alarms."""
import json
import time
import threading
from contextlib import closing

from workbench import finite


def finding(code,title,first,last,evidence,causes,consequences,alternative,checks,severity='attention'):
    return dict(code=code,title=title,first=first,last=last,duration=last-first,evidence=evidence,
                causes=causes,consequences=consequences,alternative=alternative,checks=checks,
                severity=severity,confidence='hypothesis')


def observations(trend):
    by_key = {line['key']: line for line in trend['series']}
    results = []
    flow = by_key.get('hp_water_pump_flow')
    condenser = by_key.get('hp_cond_sat_temperature')
    if flow and condenser and flow['unit']=='L/h' and condenser['unit']=='°C':
        def valid_observations(series):
            return [(at,value) for at,value,_ in series['points'] if finite(value)]
        a,b = valid_observations(flow),valid_observations(condenser)
        if len(a)>=4 and len(b)>=4 and a[0][1]>0 and a[-1][1] <= a[0][1]*0.75:
            first_low = next((t for t,v in a if v<=a[0][1]*0.75),None)
            before = [(t,v) for t,v in b if t <= first_low]
            after = [(t,v) for t,v in b if first_low+5 <= t <= first_low+300]
            rise = next(((t,v) for t,v in after if before and v-before[-1][1]>=3),None)
            if rise:
                results.append(finding('flow_then_cond','Virtaama laski ennen lauhtumislämpötilan nousua',
                    first_low,rise[0],[flow['key'],condenser['key']],
                    'Pienempi vesivirtaama voi heikentää lämmönsiirtoa.',
                    'Lauhtumislämpötila ja kompressorin kuormitus voivat kasvaa.',
                    'Tehopyynnön tai toimintatilan muutos voi selittää molemmat havainnot.',
                    'Vertaa pumpun nopeutta, lämpötilaeroa ja toimintatilaa. Tarkista virtaama riippumattomasti.'))
    return results


def pressure_ratio(low, high, reference, ambient=None):
    if not finite(low) or not finite(high):
        return None
    if reference=='gauge':
        if not finite(ambient) or not 0.7<=ambient<=1.2:
            return None
        low,high=low+ambient,high+ambient
    elif reference!='absolute':
        return None
    return high/low if high>=low>0 else None


class Alarms:
    def __init__(self,database):
        self.database=database
        self.runtime={}
        self.lock=threading.RLock()
        with closing(database()) as db, db:
            db.execute('CREATE TABLE IF NOT EXISTS workbench_rules(id INTEGER PRIMARY KEY, label TEXT, payload TEXT)')
            db.execute('''CREATE TABLE IF NOT EXISTS workbench_alerts(
                id INTEGER PRIMARY KEY, session TEXT, rule INTEGER, label TEXT, opened REAL,
                closed REAL, acknowledged REAL, evidence TEXT)''')

    def save(self, request):
        label=request.get('label')
        tests=request.get('tests')
        if not isinstance(label,str) or not 1<=len(label)<=100 or not isinstance(tests,list) or not 1<=len(tests)<=4:
            raise ValueError('Anna nimi ja 1–4 hälytysehtoa')
        delay=request.get('delay',0)
        if not finite(delay) or not 0<=delay<=86400:
            raise ValueError('Virheellinen hälytysviive')
        for test in tests:
            if (not isinstance(test.get('key'),str) or not 1<=len(test['key'])<=180
                    or test.get('operator') not in ('above','below','missing','rate')
                    or not finite(test.get('limit')) or not finite(test.get('hysteresis',0))
                    or test.get('hysteresis',0)<0):
                raise ValueError('Virheellinen hälytysehto')
        with closing(self.database()) as db, db:
            db.execute('INSERT INTO workbench_rules(label,payload) VALUES(?,?)',
                       (label,json.dumps(dict(tests=tests,delay=delay))))

    def list(self):
        with closing(self.database()) as db:
            rules=[dict(id=id_,label=label,**json.loads(payload))
                   for id_,label,payload in db.execute('SELECT * FROM workbench_rules ORDER BY id')]
            events=[dict(id=id_,label=label,opened=at,closed=closed,acknowledged=ack,evidence=json.loads(evidence))
                    for id_,label,at,closed,ack,evidence in db.execute(
                        'SELECT id,label,opened,closed,acknowledged,evidence FROM workbench_alerts ORDER BY opened DESC LIMIT 200')]
        return dict(rules=rules,events=events)

    def acknowledge(self, alert):
        with closing(self.database()) as db, db:
            db.execute('UPDATE workbench_alerts SET acknowledged=? WHERE id=? AND acknowledged IS NULL',(time.time(),alert))

    def remove(self, rule):
        with closing(self.database()) as db, db:
            db.execute('DELETE FROM workbench_rules WHERE id=?',(rule,))
            db.execute('UPDATE workbench_alerts SET closed=? WHERE rule=? AND closed IS NULL',(time.time(),rule))

    def evaluate(self, db, session, at, samples, connection_lost=False):
        with self.lock:
            self._evaluate(db,session,at,samples,connection_lost)

    def _evaluate(self, db, session, at, samples, connection_lost):
        for id_,label,payload in db.execute('SELECT * FROM workbench_rules'):
            data=json.loads(payload)
            current=db.execute('SELECT id FROM workbench_alerts WHERE session=? AND rule=? AND closed IS NULL',
                               (session,id_)).fetchone()
            results=[]
            evidence={}
            for test in data['tests']:
                key,operator,limit=test['key'],test['operator'],test['limit']
                sample=samples.get(key,(None,'','',None,None,''))
                value=sample[0]
                observed_at=(sample[3] if len(sample)>3 else None) or at
                identity=(session,id_,key)
                previous=self.runtime.get(identity)
                if operator=='rate':
                    rate=((value-previous[1])/(observed_at-previous[0])*60
                          if finite(value) and previous and 0<observed_at-previous[0]<=30 else None)
                    if finite(value) and (not previous or observed_at>previous[0]):
                        self.runtime[identity]=(observed_at,value)
                    value=rate
                h=test.get('hysteresis',0) if current else 0
                evidence[key]=value
                results.append((value is None or connection_lost) if operator=='missing'
                    else None if value is None else value <= limit+h if operator=='below' else value >= limit-h)
            active_key=(session,id_)
            if all(result is True for result in results):
                since=self.runtime.setdefault(active_key,at)
                if not current and at-since>=data['delay']:
                    db.execute('INSERT INTO workbench_alerts(session,rule,label,opened,evidence) VALUES(?,?,?,?,?)',
                               (session,id_,label,at,json.dumps(evidence)))
            else:
                self.runtime.pop(active_key,None)
                if current and any(result is False for result in results):
                    db.execute('UPDATE workbench_alerts SET closed=? WHERE id=?',(at,current[0]))
