import json
import threading
import time
import unittest
from datetime import datetime, timezone
from unittest.mock import patch

from mango import ha_diagnostic_inputs, ha_snapshots
from mango_mirror import diagnostics
from parameter_engine import ha_mango_parameters


class FakeConnection:
    def __init__(self, inbound):
        self.inbound = iter(inbound)
        self.calls = []

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def recv(self, **kwargs):
        return json.dumps(next(self.inbound))

    def send(self, value):
        self.calls.append(json.loads(value))


class MangoHARegressionTests(unittest.TestCase):
    def test_existing_websocket_flow_and_optional_power(self):
        now=time.time()
        timestamp=datetime.fromtimestamp(now,timezone.utc).isoformat()
        known = [
            ('hp_menovesi','46.4','°C'),('hp_paluuvesi','43.1','°C'),('hp_water_pump_flow','2117','L/h'),
        ]
        registry=[dict(platform='modbus',unique_id=key,entity_id='sensor.'+key) for key,_,_ in known]
        states=[dict(entity_id='sensor.'+key,state=value,last_reported=timestamp,
                     attributes=dict(unit_of_measurement=unit)) for key,value,unit in known]
        states.append(dict(entity_id='sensor.power',state='2000',last_reported=timestamp,
                           attributes=dict(unit_of_measurement='W')))
        connection=FakeConnection([
            {'type':'auth_required'}, {'type':'auth_ok'},
            {'id':1,'success':True,'result':registry}, {'id':2,'success':True},
            {'id':3,'success':True,'result':states},
        ])
        with patch('websockets.sync.client.connect', return_value=connection):
            samples=ha_snapshots({'ha_url':'ws://example.invalid/api/websocket',
                                  'grid_power_entity':'sensor.power'},threading.Event(),'fixture')
            rows=next(samples)
            samples.close()
        values={r['key']:r['value'] for r in diagnostics(ha_diagnostic_inputs(rows,now))}
        self.assertAlmostEqual(values['mango_cop'],4.056,places=3)
        self.assertEqual([call['type'] for call in connection.calls],
                         ['auth','config/entity_registry/list','subscribe_events','get_states'])
        self.assertEqual(len([r for r in rows if r['key']=='hp_menovesi']),1)

    def test_ha_parameters_require_registered_source_and_recent_sample(self):
        state={'state':'1','attributes':{'parameter_group':0,'parameter_slot':20,
                 'parameter_id':'0x037B','data_received_at':100,'raw_value':1}}
        entry={'entity_id':'select.sound','device_id':'dev','platform':'mango_tuya_local'}
        states={'select.sound':state}
        self.assertEqual(ha_mango_parameters(states,[entry],110)['0:20']['value'],1)
        self.assertFalse(ha_mango_parameters(states,[entry],500))
        self.assertFalse(ha_mango_parameters(states,[dict(entry,platform='template')],110))
        self.assertFalse(ha_mango_parameters(dict(states,**{'select.other':state}),
                         [entry,dict(entry,entity_id='select.other')],110))
