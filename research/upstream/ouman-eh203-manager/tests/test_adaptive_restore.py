import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from ouman_eh203.backup import acquire, load
from ouman_eh203.restore import adaptive_plan, execute_adaptive_simulated, plan
from ouman_eh203.restore_preview import adaptive_preview
from ouman_eh203.simulator import SimulatedSerial


class AdaptiveRestoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.directory = Path(self.tmp.name)
        fixture = load(Path(__file__).parent / 'fixtures/eh203_215/factory_reset_pass1.json')
        self.sim = SimulatedSerial.from_snapshot(fixture)
        self.desired = SimulatedSerial.from_snapshot(fixture)
        self.current = self.capture(self.sim, 'current')

    def capture(self, sim, name):
        return acquire(sim, self.directory / (name + '.json'), 0)

    def set_byte(self, sim, pid, offset, value):
        data = bytearray(sim.blocks[pid])
        data[offset] = value
        sim.blocks[pid] = bytes(data)

    def run_restore(self, source, steps):
        return execute_adaptive_simulated(
            self.sim, source, steps, [],
            journal_path=self.directory / 'journal.json')

    def test_relay_and_routing_do_not_block_independent_alarm(self):
        self.set_byte(self.desired, 44, 9, 3)
        self.set_byte(self.desired, 17, 7, 12)
        self.set_byte(self.desired, 16, 6, 70)
        source = self.capture(self.desired, 'source')
        with self.assertRaises(ValueError):
            plan(source, self.current)
        preview = adaptive_preview(source, self.current)
        self.assertEqual(preview['status'], 'preview_only')
        steps = adaptive_plan(source, self.current)
        self.assertEqual([pid for pid, _, _ in steps], [16])
        report = self.run_restore(source, steps)
        self.assertFalse(report['complete'])
        self.assertEqual(report['remaining'], 1)
        self.assertEqual(report['unresolved'], ['measurement_routing'])
        self.assertEqual(self.sim.blocks[44], bytes.fromhex(self.current['records']['44']['data']))
        self.assertEqual(self.sim.blocks[16][6], 70)
        self.assertEqual(load(self.directory/'journal.json')['status'], 'partial')
        self.assertEqual([tx[4] for tx in self.sim.writes if tx[1] == 0x82], [16])

    def test_unsupported_field_does_not_hide_independent_same_block_candidate(self):
        self.set_byte(self.desired, 16, 6, 71)
        self.set_byte(self.desired, 16, 2, 78)  # 59.0 C
        source = self.capture(self.desired, 'source')
        steps = adaptive_plan(source, self.current)
        self.assertEqual([pid for pid, _, _ in steps], [16])
        self.assertEqual(steps[0][2][16][2], 78)
        self.assertEqual(steps[0][2][16][6], 65)

    def test_acknowledged_unchanged_independent_block_is_not_retried(self):
        self.set_byte(self.desired, 13, 2, 216)
        self.set_byte(self.desired, 16, 6, 70)
        source = self.capture(self.desired, 'source')
        steps = adaptive_plan(source, self.current)
        self.assertEqual([pid for pid, _, _ in steps], [13, 16])
        original = self.sim.apply
        with patch.object(self.sim, 'apply', side_effect=lambda pid, data:
                          True if pid == 13 else original(pid, data)):
            report = self.run_restore(source, steps)
        self.assertEqual(report['not_applied_ids'], [13])
        self.assertEqual(report['remaining'], 1)
        self.assertEqual(self.sim.blocks[16][6], 70)
        self.assertEqual([tx[4] for tx in self.sim.writes if tx[1] == 0x82], [13,16])
        entries = load(self.directory/'journal.json')['entries']
        self.assertEqual([e['status'] for e in entries], ['not_applied','verified'])

    def test_manual_only_plan(self):
        self.set_byte(self.desired, 44, 9, 3)
        source = self.capture(self.desired, 'source')
        report = adaptive_preview(source, self.current)
        self.assertEqual(report['status'], 'manual_only')
        self.assertEqual(report['steps'], [])
        self.assertEqual(report['projected']['remaining'], 1)


    def test_exact_pump_sequence_uses_same_dependencies_as_single_field_probe(self):
        from ouman_eh203.bench_parameter import exact_probe_proposal
        for pid, offset, value in ((44,10,5),(44,8,25),(12,22,0)):
            self.set_byte(self.desired,pid,offset,value)
        source = self.capture(self.desired,'source')
        steps = adaptive_plan(source,self.current)
        self.assertEqual([pid for pid,_,_ in steps], [44,44,12])
        # Emulate only the three individually observed exact transitions;
        # the generic simulator does not model these dependencies.
        def apply(pid,data):
            for key,value in (('r1_config',5),('pump_summer_threshold',25),
                              ('l1_summer_valve_close',0)):
                try:
                    actual, expected = exact_probe_proposal(self.sim.blocks,key,value)
                except ValueError:
                    continue
                if pid==actual and data==expected[pid]:
                    self.sim.blocks = expected
                    return True
            return False
        with patch.object(self.sim,'apply',side_effect=apply):
            report = self.run_restore(source,steps)
        self.assertTrue(report['complete'])
        self.assertEqual(self.sim.blocks[44][8:11], bytes([25,0,5]))
        self.assertEqual(self.sim.blocks[12][22],0)

    def test_pump_group_not_started_when_threshold_transition_is_unknown(self):
        self.set_byte(self.desired,44,10,5)
        self.set_byte(self.desired,44,8,20)
        source = self.capture(self.desired,'source')
        self.assertEqual(adaptive_plan(source,self.current),[])


    def test_cross_firmware_comparison_ignores_confidence_metadata(self):
        from ouman_eh203.backup import compare
        self.set_byte(self.desired,1,0,self.desired.blocks[1][0]^1)
        self.set_byte(self.desired,1,8,216)
        source = self.capture(self.desired,'source')
        for first,second in ((source,self.current),(self.current,source)):
            report = compare(first,second,read_only_profile=True)
            self.assertFalse(report['same_device'])
            self.assertFalse(report['same_firmware'])
            self.assertEqual(report['known_fields_compared'],87)
            self.assertEqual(report['known_field_changes'],{})
            self.assertEqual(report['raw_payload_changed_ids'],[1])
            self.assertEqual(report['status'],'known_settings_match_raw_differs')
        with self.assertRaises(ValueError):
            compare(source,self.current)
        self.set_byte(self.desired,16,6,70)
        changed = self.capture(self.desired,'changed')
        report = compare(self.current,changed,read_only_profile=True)
        self.assertEqual(report['known_field_changes'],{
            'dhw_high_alarm': {'before':'65','after':'70'}})
        self.set_byte(self.desired,1,8,217)
        unknown = self.capture(self.desired,'unknown')
        report = compare(self.current,unknown,read_only_profile=True)
        self.assertEqual(report['known_field_changes'], {'dhw_high_alarm': {'before':'65','after':'70'}})


if __name__ == '__main__':
    unittest.main()
