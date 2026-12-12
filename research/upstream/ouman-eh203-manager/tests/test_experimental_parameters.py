import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from ouman_eh203.backup import acquire, load
from ouman_eh203.bench_parameter import expanded_draft_preview, execute_draft, _apply_draft
from ouman_eh203.connection_policy import PRODUCTION, TEST_DEVICE, draft_allowed
from ouman_eh203.experimental_parameters import KEYS, values_from_capture, warnings_for
from ouman_eh203.simulator import SimulatedSerial


class ExperimentalParametersTests(unittest.TestCase):
    def setUp(self):
        fixture=load(Path(__file__).parent/'fixtures/eh203_215/factory_reset_pass1.json')
        self.sim=SimulatedSerial.from_snapshot(fixture)
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory=Path(tmp.name)

    def capture(self):
        return acquire(self.sim,self.directory/'initial.json',0,progress=lambda *_:None)

    def plan(self,snapshot,**values):
        return expanded_draft_preview(snapshot,values,experimental_settings=True)

    def apply(self,approved):
        return _apply_draft(self.sim,approved,self.directory/'safe.json',
                            self.directory/'journal.json',settle=lambda:None,capture_delay=0)

    def test_inventory_and_summer_threshold_reverse_transition(self):
        b=bytearray(self.sim.blocks[44])
        b[8],b[10]=25,5
        self.sim.blocks[44]=bytes(b)
        snapshot=self.capture()
        self.assertEqual(len(KEYS),69)
        self.assertEqual(len(values_from_capture(snapshot)),69)
        approved=self.plan(snapshot,pump_summer_threshold=22)
        self.assertTrue(approved.experimental_settings)
        self.assertEqual([p for p,_,_ in approved.steps],[44])
        before,after=dict(approved.before),dict(approved.after)
        self.assertEqual(after[44],before[44][:8]+bytes([22])+before[44][9:])
        self.assertTrue(draft_allowed(PRODUCTION,approved))
        self.assertTrue(draft_allowed(TEST_DEVICE,approved))
        self.assertTrue(warnings_for(approved.changes))

    def test_unknown_legacy_layout_and_missing_unrelated_blocks(self):
        self.sim.blocks[1]=self.sim.blocks[1][:8]+bytes([143])+self.sim.blocks[1][9:]
        for pid in range(60,67):
            del self.sim.blocks[pid]
        for pid in (58,59):
            self.sim.blocks[pid]=self.sim.blocks[pid][:2]
        del self.sim.blocks[44]
        snapshot=self.capture()
        available=values_from_capture(snapshot)
        self.assertIn('dhw_high_alarm',available)
        self.assertNotIn('pump_summer_threshold',available)
        approved=self.plan(snapshot,dhw_high_alarm=72)
        self.assertTrue(approved.experimental_firmware)
        self.assertEqual([p for p,_,_ in approved.steps],[16])
        with self.assertRaises(ValueError):
            self.plan(snapshot,pump_summer_threshold=22)

    def test_manual_range_is_warning_but_wire_range_is_enforced(self):
        snapshot=self.capture()
        approved=self.plan(snapshot,dhw_high_alarm=121)
        self.assertIn('outside manual range',' '.join(warnings_for(approved.changes)))
        for values in ({'dhw_high_alarm':256},{'l1_room_setpoint':'21.55'},
                       {'dhw_setpoint':'NaN'},{'l1_curve_y1':30},
                       {'unknown':1}):
            with self.subTest(values=values),self.assertRaises(ValueError):
                self.plan(snapshot,**values)

    def test_same_block_changes_grouped_and_mirror_predicted(self):
        snapshot=self.capture()
        approved=self.plan(snapshot,l1_room_gain=5,l1_night_reduction=3,
                           l2_parallel_shift=-3)
        self.assertEqual([p for p,_,_ in approved.steps],[12,14])
        self.assertEqual(dict(approved.after)[66][9],253)
        self.assertEqual(dict(approved.after)[12][5],3)

    def test_shared_draft_requires_explicit_mode_and_matching_confirmation(self):
        snapshot=self.capture()
        approved=self.plan(snapshot,dhw_setpoint=59)
        with patch('ouman_eh203.bench_parameter.open_serial') as port:
            for mode,confirmation in ((PRODUCTION,'BENCH EXPERIMENTAL'),(None,'BENCH EXPERIMENTAL'),
                                      (TEST_DEVICE,'BENCH')):
                with self.subTest(mode=mode),self.assertRaises(ValueError):
                    execute_draft('test',snapshot,approved,'safe.json','journal.json',
                                  confirmation=confirmation,mode=mode)
            port.assert_not_called()

    def test_successful_roundtrip_with_explicit_test_double(self):
        b=bytearray(self.sim.blocks[44])
        b[8],b[10]=25,5
        self.sim.blocks[44]=bytes(b)
        snapshot=self.capture()
        approved=self.plan(snapshot,pump_summer_threshold=22)
        # Deliberately model only the requested write for this transaction test.
        # This is not a claim that the actual controller accepts the transition.
        def apply(pid,data):
            self.sim.blocks[pid]=data
            return True
        with patch.object(self.sim,'apply',side_effect=apply):
            result=self.apply(approved)
        self.assertEqual(bytes.fromhex(result['records']['44']['data'])[8],22)
        journal=load(self.directory/'journal.json')
        self.assertTrue(journal['experimental_settings'])
        self.assertEqual(journal['status'],'complete')
        self.assertEqual(len(result['records']),72)
        self.assertEqual(journal['safety_profile'],'eh203-observed-v1')
        self.assertEqual(len(load(self.directory/'safe.json')['records']),72)
        self.assertEqual([tx[4] for tx in self.sim.writes if tx[1]==0x82],[44])

    def test_failed_first_write_aborts_remaining_steps(self):
        snapshot=self.capture()
        approved=self.plan(snapshot,l1_room_gain=5,dhw_high_alarm=72)
        with patch.object(self.sim,'apply',return_value=False):
            with self.assertRaises(ValueError):
                self.apply(approved)
        journal=load(self.directory/'journal.json')
        self.assertEqual(journal['status'],'interrupted')
        self.assertEqual(journal['entries'][1]['status'],'not_started')
        self.assertEqual([tx[4] for tx in self.sim.writes if tx[1]==0x82],[12])


    def test_production_bounds_and_unknown_firmware(self):
        from dataclasses import replace
        from ouman_eh203.connection_policy import authorize_desktop_write
        snapshot=self.capture()
        normal=self.plan(snapshot,dhw_high_alarm=72)
        self.assertTrue(draft_allowed(PRODUCTION,normal))
        authorize_desktop_write(PRODUCTION,normal,'APPLY')
        for key,value in (('dhw_high_alarm',121),('dhw_setpoint',80),
                          ('r1_config',255)):
            with self.subTest(key=key):
                draft=self.plan(snapshot,**{key:value})
                self.assertFalse(draft_allowed(PRODUCTION,draft))
                self.assertTrue(draft_allowed(TEST_DEVICE,draft))
        self.assertFalse(draft_allowed(PRODUCTION,replace(normal,
            identity=normal.identity[:8]+bytes([216]),experimental_firmware=True)))
        self.assertFalse(draft_allowed(PRODUCTION,replace(normal,partial_layout=())))
        self.assertFalse(draft_allowed(PRODUCTION,
            self.plan(snapshot,pump_summer_threshold=22)))
