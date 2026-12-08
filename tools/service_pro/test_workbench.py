import json
import sqlite3
import tempfile
import threading
import time
import unittest
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from ai_diagnostics import AI, endpoint, evidence, provider_request
from analysis_engine import Alarms, observations, pressure_ratio
from mango import ha_current_rows, ha_snapshots
from test_mango_ha import FakeConnection
from thermodynamics import state_points
from workbench import Inventory, Recorder


class WorkbenchTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.database=lambda: sqlite3.connect(Path(temp.name)/'test.sqlite3')
        with closing(self.database()) as db,db:
            db.execute('CREATE TABLE samples(session TEXT,time REAL,data TEXT)')
            db.execute('CREATE TABLE service_events(session TEXT,created REAL,name TEXT,value INTEGER)')
        Alarms(self.database)
        self.recorder=Recorder(self.database)

    def sample(self, time_, value=2, quality='fresh'):
        return dict(time=time_,mode='mango',identity='Mango fixture',rows=[
            dict(key='flow',label='Flow',value=value,quality=quality,unit='L/h')])

    def record(self, t, value=2, quality='fresh'):
        with closing(self.database()) as db,db:
            self.recorder.capture(db,'a',self.sample(t,value,quality),'mirror')

    def test_persistent_session_pause_and_real_gaps(self):
        self.record(100)
        self.recorder.control('a',{'action':'pause','label':'Fixture'})
        self.record(105)
        self.recorder.control('a',{'action':'resume'})
        self.record(120,4)
        self.record(125,99,'stale')
        self.recorder.end('a')
        recorder=Recorder(self.database)
        listing=recorder.sessions()[0]
        self.assertEqual((listing['count'],listing['label'],listing['status']),(3,'Fixture','stopped'))
        trend=recorder.range('a',0,200,['flow'])
        self.assertEqual([p[1] for p in trend['series'][0]['points']],[2,None,4,None])
        self.assertEqual(trend['series'][0]['statistics']['average'],3)
        self.assertEqual(recorder.frame('a',123)['time'],120)

    def test_manual_mode_and_selection_persist(self):
        self.recorder.save({'automatic':False,'selection':['ha:sensor.power'],'cop_source':'ha:sensor.power'})
        self.record(100)
        self.assertEqual(self.recorder.sessions(),[])
        self.recorder.control('a',{'action':'start'})
        self.record(105)
        self.assertEqual(self.recorder.sessions()[0]['count'],1)
        self.assertEqual(Recorder(self.database).prefs['cop_source'],'ha:sensor.power')

    def test_inventory_accepts_numeric_sensors_expires_them_and_exposes_no_raw_secrets(self):
        inventory=Inventory()
        entity='sensor.power'
        now=1700000000
        stamp=datetime.fromtimestamp(now,timezone.utc).isoformat()
        fixture={'entity_id':entity,'last_reported':stamp,'state':'2400','attributes':{
            'unit_of_measurement':'W','friendly_name':'Power','access_token':'fixture-secret'}}
        inventory.reset({entity:fixture},[dict(entity_id=entity,device_id='d',platform='shelly')])
        inventory.set_devices([dict(id='d',manufacturer='Shelly',name='Meter')])
        fresh=list(inventory.rows(now))[0]
        self.assertEqual((fresh['value'],fresh['manufacturer'],fresh['raw']),(2400,'Shelly',None))
        self.assertNotIn('secret',json.dumps(fresh))
        self.assertIsNone(list(inventory.rows(now+301))[0]['value'])

    def test_mango_existing_session_gets_state_and_inventory(self):
        now=time.time()
        timestamp=datetime.fromtimestamp(now,timezone.utc).isoformat()
        signal='sensor.power'
        row=dict(entity_id=signal,state='11',last_reported=timestamp,
                 attributes={'friendly_name':'HP Running speed','unit_of_measurement':'rps'})
        registry=[dict(platform='modbus',unique_id='hp_running_speed',entity_id=signal,device_id='d')]
        connection=FakeConnection([{'type':'auth_required'},{'type':'auth_ok'},
            {'id':1,'success':True,'result':registry},{'id':2,'success':True},
            {'id':3,'success':True,'result':[row]}])
        seen=[]
        with patch('websockets.sync.client.connect',return_value=connection):
            samples=ha_snapshots({'ha_url':'ws://example.invalid/api/websocket'},threading.Event(),'fixture',
                                 observer=lambda *event:seen.append(event))
            first=next(samples)
            samples.close()
        self.assertEqual(seen[0][0],'initial')
        speed=next(row for row in first if row['key']=='hp_running_speed')
        self.assertEqual(speed['value'],11)
        self.assertIsNone(ha_current_rows([speed],now+310)[0]['value'])

    def test_alarm_delay_hysteresis_and_missing_data(self):
        alarm=Alarms(self.database)
        alarm.save(dict(label='High',tests=[dict(key='flow',operator='above',limit=10,hysteresis=2)],delay=5))
        with closing(self.database()) as db,db:
            for t,value in [(1,11),(3,None),(4,11),(9,11),(10,9),(11,None),(12,7)]:
                alarm.evaluate(db,'a',t,{'flow':(value,)})
        record=alarm.list()['events'][0]
        self.assertEqual((record['opened'],record['closed']),(9,12))
        alarm.acknowledge(record['id'])
        self.assertIsNotNone(alarm.list()['events'][0]['acknowledged'])

    def test_causality_requires_flow_change_first(self):
        rows=[dict(key='hp_water_pump_flow',unit='L/h',points=[(10,1000,''),(20,600,''),(30,610,''),(40,610,'')]),
              dict(key='hp_cond_sat_temperature',unit='°C',points=[(10,40,''),(20,40,''),(30,45,''),(40,45,'')])]
        self.assertEqual(observations({'series':rows})[0]['first'],20)
        rows[1]['points']=[(2,40,''),(5,47,''),(15,47,''),(40,47,'')]
        self.assertEqual(observations({'series':rows}),[])

    def test_privacy_and_provider_payloads(self):
        self.record(100)
        trend=self.recorder.range('a',0,200,['flow'])
        payload=json.dumps(evidence(trend))
        self.assertNotIn('Flow',payload)
        self.assertNotIn('"flow"',payload)
        for provider,header in [('openai','Authorization'),('anthropic','X-api-key'),('gemini','X-goog-api-key')]:
            request=provider_request(dict(provider=provider,model='fixture'),'sample','fixture')
            self.assertTrue(request.has_header(header))
        with self.assertRaises(ValueError):
            endpoint('compatible','http://example.invalid/v1')
        with self.assertRaises(ValueError):
            AI(self.database,self.recorder).analyze({'authorized':False})

    def test_pressure_reference_and_thermodynamic_gate(self):
        self.assertEqual(pressure_ratio(3,15,'gauge',1),4)
        self.assertIsNone(pressure_ratio(3,15,'gauge'))
        self.assertIsNone(pressure_ratio(3,15,''))
        with self.assertRaises(ValueError):
            state_points({'fluid':'R290','confirmed':False})
