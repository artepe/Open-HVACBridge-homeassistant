import sqlite3
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

import parameter_engine as engineering
import service
from service_history import Transitions


class FakeNibe:
    identity = '1, version: 9445R7, F1355-28'
    device = 'simulated-device'

    def __init__(self):
        self.current = 6
        self.transmissions = []
        self.failure = None

    def read(self, ids):
        if self.failure == 'readback' and self.transmissions:
            raise TimeoutError('no readback')
        return [self.current]

    def write_curve(self, value):
        self.transmissions.append(value)
        if self.failure == 'disconnect':
            raise ConnectionError('lost after send')
        if self.failure != 'mismatch':
            self.current = value


class ParameterEngineTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.database = lambda: sqlite3.connect(Path(self.temp.name) / 'settings.sqlite3')
        self.journal = engineering.Journal(self.database)
        self.device = FakeNibe()

    @contextmanager
    def open(self):
        yield engineering.NibeCurve(self.device)

    def plan(self, **diff):
        data = dict(parameter='47007', expected=6, value=7)
        data.update(diff)
        return engineering.preview(engineering.NibeCurve(self.device), data)

    def test_exact_firmware_and_model(self):
        for identity in ['1, version: 9445R8, F1355-28','1, version: 9445R7, F1355-43']:
            with self.subTest(identity=identity):
                self.device.identity = identity
                with self.assertRaises(ValueError):
                    self.plan()
        self.assertEqual(self.device.transmissions, [])

    def test_wrong_parameter_value_and_type(self):
        for diff in [dict(parameter='47008'),dict(value=8),dict(value=True),dict(value=7.0),
                     dict(value=float('nan')),dict(expected=7),dict(value='7')]:
            with self.subTest(diff=diff), self.assertRaises(ValueError):
                self.plan(**diff)
        self.assertEqual(self.device.transmissions, [])

    def test_single_write_readback_and_restoration(self):
        self.assertEqual(engineering.apply(self.journal, self.open, self.plan()),7)
        change = self.journal.changes()[0]
        self.assertEqual(change['original'], 6)
        self.assertEqual(change['status'], 'verified')
        self.assertIsNotNone(change['verified'])
        adapter = engineering.NibeCurve(self.device)
        restore = self.journal.restoration(change['id'], adapter)
        plan = engineering.preview(adapter, restore)
        self.assertEqual(engineering.apply(self.journal, self.open, plan), 6)
        self.assertEqual(self.device.transmissions, [7,6])

    def test_readback_failure_persists_lock_across_sessions(self):
        for failure in ('readback','disconnect','mismatch'):
            with self.subTest(failure=failure):
                self.device.failure = failure
                with self.assertRaisesRegex(RuntimeError,'epävarma'):
                    engineering.apply(self.journal,self.open,self.plan())
                self.assertEqual(self.device.transmissions,[7])
                self.assertTrue(engineering.Journal(self.database).blocked())
                self.assertEqual(self.journal.changes()[0]['status'],'uncertain')
                with self.database() as db:
                    db.execute('DELETE FROM parameter_changes')
                self.device = FakeNibe()

    def test_stale_plan_and_replaced_controller_send_nothing(self):
        plan = self.plan()
        self.device.current = 7
        with self.assertRaises(ValueError):
            engineering.apply(self.journal, self.open, plan)
        self.device.current = 6
        self.device.device = 'different-device'
        with self.assertRaises(ValueError):
            engineering.apply(self.journal, self.open, plan)
        self.assertEqual(self.device.transmissions, [])

    def test_sqlite_claim_serializes_independent_connections(self):
        plan = self.plan()
        barrier = threading.Barrier(2)
        def claim():
            journal = engineering.Journal(self.database)
            barrier.wait(timeout=5)
            try:
                return journal.begin(plan)
            except RuntimeError:
                return None
        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = list(pool.map(lambda _: claim(),range(2)))
        self.assertEqual(sum(value is not None for value in outcomes),1)
        self.assertTrue(self.journal.blocked())

    def test_journal_exists_before_transmission(self):
        plan=self.plan()
        send=self.device.write_curve
        def checked(target):
            records=self.journal.changes()
            self.assertEqual((records[0]['status'],records[0]['original']),('pending',6))
            send(target)
        self.device.write_curve=checked
        engineering.apply(self.journal,self.open,plan)

    def test_service_requires_arm_confirmation_and_single_use_token(self):
        with patch.object(service,'database',self.database):
            engine=service.Engine()
            engine.c={'mode':'nibe'}
            engine.session='test-session'
            engine.latest={'status':'snapshot','rows':[]}
            engine._nibe_adapter=self.open
            request={'parameter':'47007','expected':6,'value':7}
            with self.assertRaises(ValueError):
                engine.preview(request)
            engine.arm({'authorization':'F1355-28 / 9445R7'})
            token=engine.preview(request)['token']
            with self.assertRaises(ValueError):
                engine.apply({'token':token,'confirm':'APPLY','authorized':False})
            self.assertEqual(self.device.transmissions,[])
            engine.arm({'authorization':'F1355-28 / 9445R7'})
            approved={'token':engine.preview(request)['token'],'confirm':'APPLY','authorized':True}
            self.assertEqual(engine.apply(approved)['actual'],7)
            with self.assertRaises(ValueError):
                engine.apply(approved)
            self.assertEqual(self.device.transmissions,[7])

    def test_thermia_simulation_and_physical_guard(self):
        request=dict(point=4,expected=36,value=36.5,min=20,max=55)
        self.assertEqual(service.simulate_thermia(request)['readback'][3],3650)
        with self.assertRaises(ValueError):
            service.simulate_thermia(dict(request,value=38))
        with self.assertRaises(ValueError):
            service.TCP({'mode':'thermia'}).request(b'\x06')
        with self.assertRaises(ValueError):
            service.TCP({'mode':'mango'}).request(b'\x10')

    def test_defrost_duration_requires_contiguous_valid_observations(self):
        transitions=Transitions()
        db=sqlite3.connect(':memory:')
        db.execute('CREATE TABLE service_events(session,created,signal,name,value,duration)')
        for stamp, value, quality in [(1,0,'fresh'),(5,1,'fresh'),(10,0,'fresh'),
                (11,1,'fresh'),(12,None,'stale'),(13,0,'fresh')]:
            row=dict(key='hp_m0_defrost_venttiili',label='Defrost',value=value,
                     reported_at=stamp,quality=quality)
            transitions.record(db,'session',[row])
        durations=db.execute('SELECT duration FROM service_events WHERE duration IS NOT NULL').fetchall()
        self.assertEqual(durations,[(5,)])


if __name__ == '__main__':
    unittest.main()
