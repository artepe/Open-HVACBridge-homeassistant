import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from ouman_eh203.backup import (acquire, load, verify_file, inspection_profile,
    observed_profile, OBSERVED_PROFILE)
from ouman_eh203.bench_parameter import expanded_draft_preview, _apply_draft
from ouman_eh203.layout_diagnostics import layout_evidence
from ouman_eh203.simulator import SimulatedSerial


class ObservedReadProfileTests(unittest.TestCase):
    def setUp(self):
        fixture=load(Path(__file__).parent/'fixtures/eh203_215/factory_reset_pass1.json')
        self.sim=SimulatedSerial.from_snapshot(fixture)
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory=Path(tmp.name)

    def capture(self,name,**kwargs):
        return acquire(self.sim,self.directory/name,0,progress=lambda *_:None,**kwargs)

    def legacy(self):
        self.sim.blocks[1]=self.sim.blocks[1][:8]+bytes([143])+self.sim.blocks[1][9:]
        for pid in range(60,67):
            del self.sim.blocks[pid]
        for pid in (58,59):
            self.sim.blocks[pid]=self.sim.blocks[pid][:2]

    def test_modern_discovery_then_72_fresh_reads(self):
        initial=self.capture('full.json')
        self.assertEqual(len(self.sim.writes),256)
        self.sim.writes.clear()
        b=bytearray(self.sim.blocks[16]); b[4]+=1
        self.sim.blocks[16]=bytes(b)
        fresh=self.capture('fresh.json',observed=observed_profile(initial))
        self.assertEqual(fresh['profile'],OBSERVED_PROFILE)
        self.assertEqual(len(self.sim.writes),72)
        self.assertEqual(set(fresh['records']),{str(i) for i in self.sim.blocks})
        self.assertNotEqual(fresh['records']['16']['data'],initial['records']['16']['data'])
        self.assertTrue(verify_file(fresh,structural_only=True))
        self.assertEqual(inspection_profile(fresh),'modern')
        self.assertEqual(observed_profile(initial),observed_profile(fresh))
        self.assertFalse(layout_evidence(fresh)['full_discovery'])

    def test_legacy_discovery_then_65_fresh_reads(self):
        self.legacy()
        initial=self.capture('full.json')
        self.sim.writes.clear()
        fresh=self.capture('fresh.json',observed=observed_profile(initial))
        self.assertEqual(len(self.sim.writes),65)
        self.assertEqual(inspection_profile(fresh),'legacy')
        self.assertEqual(layout_evidence(fresh)['curve_blocks'][65],'unqueried')
        self.assertNotIn('65',fresh['records'])

    def test_identity_change_stops_profile_before_other_reads(self):
        initial=self.capture('full.json')
        self.sim.blocks[1]=self.sim.blocks[1][:8]+bytes([216])+self.sim.blocks[1][9:]
        self.sim.writes.clear()
        with self.assertRaisesRegex(ValueError,'ID 1: observed read profile'):
            self.capture('changed.json',observed=observed_profile(initial))
        self.assertEqual(len(self.sim.writes),1)
        self.assertFalse(load(self.directory/'changed.json')['complete'])

    def test_rejected_or_changed_length_does_not_shrink_profile(self):
        initial=self.capture('full.json')
        profile=observed_profile(initial)
        old=self.sim.blocks[101]
        for i,value in enumerate((None,old[:-1])):
            with self.subTest(value=value):
                if value is None:
                    self.sim.blocks.pop(101,None)
                else:
                    self.sim.blocks[101]=value
                name=f'changed-{i}.json'
                with self.assertRaisesRegex(ValueError,'ID 101: observed read profile'):
                    self.capture(name,observed=profile)
                self.assertFalse(load(self.directory/name)['complete'])

    def test_shared_legacy_write_uses_only_discovered_ids(self):
        self.legacy()
        initial=self.capture('full.json')
        approved=expanded_draft_preview(initial,{'dhw_setpoint':59},experimental_settings=True)
        self.sim.writes.clear()
        def accept(pid,data):
            self.sim.blocks[pid]=data
            return True
        with patch.object(self.sim,'apply',side_effect=accept):
            result=_apply_draft(self.sim,approved,self.directory/'safe.json',
                               self.directory/'journal.json',settle=lambda:None,capture_delay=0)
        self.assertEqual(len(result['records']),65)
        self.assertEqual(len(load(self.directory/'safe.json')['records']),65)
        self.assertTrue(all(tx[4] in self.sim.blocks for tx in self.sim.writes))
        self.assertEqual([tx[4] for tx in self.sim.writes if tx[1]==0x82],[16])
        self.assertEqual(load(self.directory/'journal.json')['status'],'complete')
        again=expanded_draft_preview(result,{'dhw_setpoint':60},experimental_settings=True)
        self.assertEqual(again.partial_layout,approved.partial_layout)
