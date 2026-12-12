import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from ouman_eh203.backup import acquire, load, observed_profile
from ouman_eh203.restore import adaptive_plan, execute_adaptive_simulated, verify_restore_capture
from ouman_eh203.restore_preview import adaptive_preview
from ouman_eh203.simulator import SimulatedSerial


class RestoreObservedCurveTests(unittest.TestCase):
    def setUp(self):
        fixture=load(Path(__file__).parent/'fixtures/eh203_215/factory_reset_pass1.json')
        self.sim=SimulatedSerial.from_snapshot(fixture)
        self.desired=SimulatedSerial.from_snapshot(fixture)
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory=Path(tmp.name)
        for sim in (self.sim,self.desired):
            for pid,mirror in ((65,12),(66,14)):
                b=bytearray(sim.blocks[pid])
                b[0]=1
                b[1],b[3],b[5]=38,29,22
                sim.blocks[pid]=bytes(b)
                sim.blocks[mirror]=bytes([38,29,22])+sim.blocks[mirror][3:]

    def capture(self,sim,name,**kwargs):
        return acquire(sim,self.directory/(name+'.json'),0,progress=lambda *_:None,**kwargs)

    def set_points(self,sim,pid,points):
        b=bytearray(sim.blocks[pid])
        for offset,value in zip((1,3,5),points):
            b[offset]=value
        sim.blocks[pid]=bytes(b)
        mirror=12 if pid==65 else 14
        sim.blocks[mirror]=bytes(points)+sim.blocks[mirror][3:]

    def test_observed_capture_is_accepted_as_source_and_target(self):
        self.set_points(self.desired,65,(37,29,22))
        source=self.capture(self.desired,'source')
        current=self.capture(self.sim,'current')
        source_fast=self.capture(self.desired,'source-fast',observed=observed_profile(source))
        current_fast=self.capture(self.sim,'current-fast',observed=observed_profile(current))
        self.assertEqual(len(source_fast['records']),72)
        self.assertEqual(len(current_fast['records']),72)
        self.assertEqual(adaptive_plan(source,current),adaptive_plan(source_fast,current_fast))
        self.assertEqual(adaptive_preview(source_fast,current_fast)['steps'],[65])
        for a,b in ((source_fast,current),(source,current_fast)):
            self.assertEqual(adaptive_plan(a,b),adaptive_plan(source,current))

    def test_both_three_point_curves_restore_with_mirrors(self):
        self.set_points(self.desired,65,(37,29,22))
        self.set_points(self.desired,66,(37,30,21))
        source=self.capture(self.desired,'source')
        current=self.capture(self.sim,'current')
        steps=adaptive_plan(source,current)
        self.assertEqual([p for p,_,_ in steps],[65,66])
        report=execute_adaptive_simulated(self.sim,source,steps,[],
                            journal_path=self.directory/'journal.json')
        self.assertTrue(report['complete'])
        self.assertEqual(self.sim.blocks[12][:3],bytes([37,29,22]))
        self.assertEqual(self.sim.blocks[14][:3],bytes([37,30,21]))
        self.assertEqual([tx[4] for tx in self.sim.writes if tx[1]==0x82],[65,66])

    def test_inactive_coordinates_are_not_written_or_hidden_in_report(self):
        self.set_points(self.desired,65,(37,29,22))
        b=bytearray(self.desired.blocks[65]);b[2]=b[2]+1
        self.desired.blocks[65]=bytes(b)
        source=self.capture(self.desired,'source')
        current=self.capture(self.sim,'current')
        steps=adaptive_plan(source,current)
        self.assertEqual([p for p,_,_ in steps],[65])
        self.assertEqual(steps[0][2][65][2],steps[0][1][65][2])
        report=execute_adaptive_simulated(self.sim,source,steps,[],
                            journal_path=self.directory/'journal.json')
        self.assertFalse(report['complete'])
        self.assertEqual(report['remaining'],1)
        self.assertIn('l1_curve_y2',[key for key,a,b,_ in report['fields'] if a!=b])

    def test_restore_does_not_invent_five_to_three_mode_change(self):
        for pid in (65,66):
            self.sim.blocks[pid]=bytes([0])+self.sim.blocks[pid][1:]
        source=self.capture(self.desired,'source')
        current=self.capture(self.sim,'current')
        steps=adaptive_plan(source,current)
        self.assertFalse(any(pid in (65,66) for pid,_,_ in steps))
        self.assertFalse(adaptive_preview(source,current)['projected']['complete'])

    def test_unrelated_partial_capture_still_rejected(self):
        partial=self.capture(self.sim,'partial',start=1,end=17)
        with self.assertRaises(ValueError):
            verify_restore_capture(partial)
