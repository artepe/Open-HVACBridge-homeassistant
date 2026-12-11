"""Local service notes and transitions from accepted device states."""
import time
from contextlib import closing


class ServiceHistory:
    def __init__(self, database):
        self.database = database
        with closing(database()) as db, db:
            db.execute('''CREATE TABLE IF NOT EXISTS service_notes(
                session TEXT, created REAL, customer TEXT, device TEXT, note TEXT)''')
            db.execute('''CREATE TABLE IF NOT EXISTS service_events(
                session TEXT, created REAL, signal TEXT, name TEXT, value INTEGER, duration REAL)''')

    def save(self, session, request):
        values = [request.get(key) for key in ('customer', 'device', 'note')]
        if (not session or any(not isinstance(value, str) or not value.strip() or len(value) > limit
                               for value, limit in zip(values, (100, 100, 300)))):
            raise ValueError('Täytä asiakas, laite ja huoltomerkintä voimassa olevalle istunnolle')
        with closing(self.database()) as db, db:
            db.execute('INSERT INTO service_notes VALUES(?,?,?,?,?)',
                       (session, time.time(), *(value.strip() for value in values)))

    def list(self, session):
        with closing(self.database()) as db:
            notes = db.execute('''SELECT session,created,customer,device,note
                FROM service_notes ORDER BY created DESC LIMIT 100''')
            records = [dict(zip(('session','time','customer','device','note'), row)) for row in notes]
            events = db.execute('''SELECT created,name,value,duration FROM service_events
                WHERE session=? ORDER BY created DESC LIMIT 100''',(session,))
            return dict(records=records, events=[dict(zip(('time','name','value','duration'), row))
                                                  for row in events])


class Transitions:
    def __init__(self):
        self.previous = {}

    def record(self, db, session, rows):
        for row in rows:
            key = row['key']
            defrost = key == 'hp_m0_defrost_venttiili'
            alarm = key.startswith(('alarm_', 'hp_fault_')) or key == 'hp_kylmaine_vuoto'
            if not (defrost or alarm):
                continue
            value, reported = row['value'], row.get('reported_at')
            if row['quality'] not in ('fresh', 'unchanged') or value is None or reported is None:
                self.previous.pop(key, None)
                continue
            previous = self.previous.get(key)
            if previous is not None and reported <= previous[1]:
                continue
            on = bool(value)
            start = previous[2] if previous is not None else None
            if previous is None or on != previous[0]:
                if on or previous is not None:
                    duration = (reported - start if defrost and not on and start is not None else None)
                    db.execute('INSERT INTO service_events VALUES(?,?,?,?,?,?)',
                               (session, reported, key, row['label'], int(value), duration))
                start = reported if on and previous is not None else None
            self.previous[key] = (on, reported, start)
