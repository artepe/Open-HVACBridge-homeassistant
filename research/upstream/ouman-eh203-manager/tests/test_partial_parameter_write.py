import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from ouman_eh203.backup import acquire, load
from ouman_eh203.bench_parameter import (expanded_draft_preview, execute_draft,
    _apply_draft, draft_write_policy, partial_parameter_values)
from ouman_eh203.simulator import SimulatedSerial


class PartialParameterWriteTests(unittest.TestCase):
    def setUp(self):
        fixture = load(Path(__file__).parent /
                       'fixtures/eh203_215/factory_reset_pass1.json')
        self.sim = SimulatedSerial.from_snapshot(fixture)
        self.sim.blocks[1] = self.sim.blocks[1][:8]+bytes([147])+self.sim.blocks[1][9:]
        for pid in range(60, 67):
            del self.sim.blocks[pid]
        for pid in (58, 59):
            self.sim.blocks[pid] = self.sim.blocks[pid][:2]
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name)

    def capture(self):
        return acquire(self.sim, self.directory/'initial.json', 0,
                       progress=lambda *_: None)

    def preview(self, snapshot, **values):
        return expanded_draft_preview(snapshot, values, experimental_firmware=True)

    def apply(self, approved):
        return _apply_draft(self.sim, approved, self.directory/'safe.json',
                            self.directory/'journal.json', settle=lambda: None,
                            capture_delay=0)

    def test_partial_write_preserves_unrelated_blocks_and_unknown_bytes(self):
        # A third, unrelated layout difference must not block a candidate.
        self.sim.blocks[12] = self.sim.blocks[12][:-1]
        snapshot = self.capture()
        approved = self.preview(snapshot, l1_room_setpoint='21.6')
        self.assertEqual(draft_write_policy(approved), 'experimental_firmware')
        self.assertTrue(approved.partial_layout)
        self.assertEqual([p for p, _, _ in approved.steps], [13])
        self.assertNotIn(65, dict(approved.before))
        before = dict(self.sim.blocks)
        result = self.apply(approved)
        self.assertEqual({p for p in before if before[p] != self.sim.blocks[p]}, {13})
        self.assertEqual(self.sim.blocks[13][1:3], bytes([0,216]))
        self.assertEqual(len(result['records']), 256)
        self.assertEqual(load(self.directory/'journal.json')['status'], 'complete')
        self.assertEqual([tx[4] for tx in self.sim.writes if tx[1] == 0x82], [13])

    def test_missing_or_changed_candidate_blocks_do_not_authorize_write(self):
        del self.sim.blocks[13]
        self.sim.blocks[16] = self.sim.blocks[16][:-1]
        snapshot = self.capture()
        self.assertEqual(partial_parameter_values(snapshot), {})
        with self.assertRaises(ValueError):
            self.preview(snapshot, l1_room_setpoint=22)
        with self.assertRaises(ValueError):
            self.preview(snapshot, dhw_setpoint=59)
        self.assertTrue(all(tx[1] == 0x81 for tx in self.sim.writes))

    def test_unverified_fields_and_multiple_changes_remain_blocked(self):
        snapshot = self.capture()
        for values in ({'l1_parallel_shift': 1},
                       {'l1_room_setpoint': 22, 'dhw_setpoint': 59},
                       {'l1_room_setpoint': '21.55'},
                       {'dhw_setpoint': 90}):
            with self.subTest(values=values), self.assertRaises(ValueError):
                self.preview(snapshot, **values)
        self.assertTrue(all(tx[1] == 0x81 for tx in self.sim.writes))

    def test_explicit_confirmation_before_opening_port(self):
        snapshot = self.capture()
        approved = self.preview(snapshot, l1_room_setpoint=22)
        with patch('ouman_eh203.bench_parameter.open_serial') as port:
            with self.assertRaisesRegex(ValueError, 'BENCH EXPERIMENTAL'):
                execute_draft('test', snapshot, approved, self.directory/'safe.json',
                              self.directory/'journal.json', confirmation='BENCH')
            port.assert_not_called()

    def test_rejected_write_is_journaled_without_retry(self):
        snapshot = self.capture()
        approved = self.preview(snapshot, l1_room_setpoint=22)
        with patch.object(self.sim, 'apply', return_value=False):
            with self.assertRaises(ValueError):
                self.apply(approved)
        journal = load(self.directory/'journal.json')
        self.assertEqual(journal['status'], 'interrupted')
        self.assertEqual(journal['entries'][0]['status'], 'write_outcome_unknown')
        self.assertEqual([tx[4] for tx in self.sim.writes if tx[1] == 0x82], [13])

    def test_layout_change_after_preview_stops_before_writing(self):
        snapshot = self.capture()
        approved = self.preview(snapshot, l1_room_setpoint=22)
        self.sim.blocks[58] += b'\x00'
        with self.assertRaises(ValueError):
            self.apply(approved)
        self.assertTrue(all(tx[1] == 0x81 for tx in self.sim.writes))
