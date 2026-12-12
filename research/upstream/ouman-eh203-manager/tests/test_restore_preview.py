import copy
import unittest
from pathlib import Path
from unittest.mock import patch
from ouman_eh203.backup import load
from ouman_eh203.restore_preview import preview

class PreviewTests(unittest.TestCase):
    def setUp(self):
        self.snap = load(Path(__file__).parent / "fixtures/eh203_215/factory_reset_pass1.json")

    def test_identical(self):
        original = copy.deepcopy(self.snap)
        report = preview(self.snap,self.snap)
        self.assertEqual(report["steps"],[])
        self.assertEqual(report["status"],"no_changes")
        self.assertEqual(len(report["fields"]),87)
        self.assertEqual(self.snap,original)

    def test_unvalidated_profile(self):
        with patch("ouman_eh203.restore_preview.block_identity",side_effect=[b"abcd203\x00\xd7",b"abcd203\x00\xd8"]), patch("ouman_eh203.restore_preview.inspection_profile", side_effect=["modern","legacy"]), patch("ouman_eh203.restore_preview.plan") as planner:
            report = preview(self.snap,self.snap)
            self.assertTrue(report["firmware_mismatch"])
            self.assertEqual(report["steps"],[])
            self.assertEqual(len(report["excluded_ids"]),256)
            planner.assert_not_called()

    def test_blocked_plan_preserves_fields(self):
        with patch("ouman_eh203.restore_preview.block",side_effect=[b"a",b"b"]), patch("ouman_eh203.restore_preview.plan",side_effect=ValueError("Five-point mode required")):
            report = preview(self.snap,self.snap)
        self.assertEqual(report["status"],"blocked")
        self.assertEqual(report["steps"],[])
        self.assertEqual(len(report["fields"]),87)
        self.assertIn("Five-point",report["reason"])

    def test_incomplete(self):
        bad = copy.deepcopy(self.snap)
        bad["complete"] = False
        with self.assertRaises(ValueError):
            preview(self.snap,bad)


    def test_restore_progress_tracks_wire_transaction(self):
        from tempfile import TemporaryDirectory
        from ouman_eh203.backup import acquire
        from ouman_eh203.simulator import SimulatedSerial
        from ouman_eh203.restore import plan, execute_simulated
        sim = SimulatedSerial.from_snapshot(self.snap)
        desired = SimulatedSerial.from_snapshot(self.snap)
        # Both endpoints must use five-point mode; this test isolates a
        # single DHW write, not the separate curve-mode conversion.
        for controller in (sim, desired):
            for pid in (65, 66):
                controller.blocks[pid] = bytes(1) + controller.blocks[pid][1:]
                controller.persistent[pid] = controller.blocks[pid]
        data = bytearray(desired.blocks[16])
        data[6] = 70
        desired.blocks[16] = bytes(data)
        with TemporaryDirectory() as tmp:
            source = acquire(desired, Path(tmp)/'source.json', 0,
                             progress=lambda *_: None)
            current = acquire(sim, Path(tmp)/'current.json', 0,
                              progress=lambda *_: None)
            steps = plan(source, current)
            self.assertEqual([p for p,_,_ in steps], [16])
            events = []
            execute_simulated(sim, source, steps, [],
                journal_path=Path(tmp)/'journal.json',
                progress=lambda *args: events.append(args))
            self.assertEqual(events, [
                ('check',0,1,0),('check_step',1,1,16),('write',1,1,16),
                ('settle',1,1,16),('readback',1,1,16),('verified',1,1,16),
                ('final_check',1,1,0),('complete',1,1,0)])
            self.assertEqual(sim.blocks[16], bytes(data))
            self.assertEqual(len([tx for tx in sim.writes if tx[1]==0x82]),1)
