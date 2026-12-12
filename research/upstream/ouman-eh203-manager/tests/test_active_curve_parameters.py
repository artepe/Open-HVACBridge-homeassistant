import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from ouman_eh203.backup import acquire,load
from ouman_eh203.bench_parameter import curve_draft_preview,_apply_draft
from ouman_eh203.connection_policy import PRODUCTION,TEST_DEVICE,draft_allowed
from ouman_eh203.curve_parameters import active_curve
from ouman_eh203.simulator import SimulatedSerial


class ActiveCurveTests(unittest.TestCase):
    def setUp(self):
        fixture=load(Path(__file__).parent/'fixtures/eh203_215/factory_reset_pass1.json')
        self.sim=SimulatedSerial.from_snapshot(fixture)
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory=Path(tmp.name)

    def capture(self,name='initial'):
        return acquire(self.sim,self.directory/(name+'.json'),0,progress=lambda *_:None)

    def apply(self,approved):
        return _apply_draft(self.sim,approved,self.directory/'safe.json',
                            self.directory/'journal.json',settle=lambda:None,capture_delay=0)

    def test_three_point_modern_preserves_inactive_coordinates_and_other_circuit(self):
        for pid in (65,66):
            self.sim.blocks[pid]=bytes([1])+self.sim.blocks[pid][1:]
        snapshot=self.capture()
        original=active_curve(snapshot,65)
        self.assertEqual(len(original.active),3)
        points=((-20,55),(0,35),(20,20))
        approved=curve_draft_preview(snapshot,65,points)
        before,after=dict(approved.before),dict(approved.after)
        self.assertTrue(draft_allowed(PRODUCTION,approved))
        self.assertTrue(draft_allowed(TEST_DEVICE,approved))
        self.assertEqual(after[65][0],1)
        self.assertEqual({i for i,(a,b) in enumerate(zip(before[65],after[65])) if a!=b},
                         {i for i in (1,3,5) if before[65][i]!=after[65][i]})
        self.assertEqual(after[12][:3],bytes([55,35,20]))
        self.assertEqual(before[12][3:],after[12][3:])
        self.assertEqual(before[66],after[66])
        result=self.apply(approved)
        self.assertEqual(active_curve(result,65).active,points)
        self.assertEqual(len(result['records']),72)
        self.assertEqual([tx[4] for tx in self.sim.writes if tx[1]==0x82],[65])

    def test_legacy_curve_candidate_only_writes_first_three_bytes(self):
        self.sim.blocks[1]=self.sim.blocks[1][:8]+bytes([143])+self.sim.blocks[1][9:]
        for pid in range(60,67):
            del self.sim.blocks[pid]
        for pid in (58,59):
            self.sim.blocks[pid]=self.sim.blocks[pid][:2]
        snapshot=self.capture()
        self.assertTrue(active_curve(snapshot,65).provisional)
        points=((-20,55),(0,35),(20,20))
        approved=curve_draft_preview(snapshot,65,points,experimental_firmware=True)
        before,after=dict(approved.before),dict(approved.after)
        self.assertEqual(approved.steps[0][0],12)
        self.assertEqual(after[12],bytes([55,35,20])+before[12][3:])
        self.assertEqual(before[14],after[14])
        self.assertFalse(draft_allowed(PRODUCTION,approved))
        self.assertTrue(draft_allowed(TEST_DEVICE,approved))
        # This is a transaction test double, not a physical 1.43 acceptance.
        def accept(pid,data):
            self.sim.blocks[pid]=data
            return True
        with patch.object(self.sim,'apply',side_effect=accept):
            result=self.apply(approved)
        self.assertEqual(active_curve(result,65).active,points)
        self.assertEqual(len(result['records']),65)
        self.assertEqual([tx[4] for tx in self.sim.writes if tx[1]==0x82],[12])
        self.assertEqual(load(self.directory/'journal.json')['status'],'complete')

    def test_test_controller_can_explore_manual_curve_range(self):
        for pid in (65,66):
            self.sim.blocks[pid]=bytes([0])+self.sim.blocks[pid][1:]
        snapshot=self.capture()
        for points in (((-20,71),(-8,45),(0,36),(5,30),(20,20)),
                       ((-20,55),(-8,45),(0,46),(5,30),(20,20))):
            with self.subTest(points=points):
                approved=curve_draft_preview(snapshot,65,points)
                self.assertFalse(draft_allowed(PRODUCTION,approved))
                self.assertTrue(draft_allowed(TEST_DEVICE,approved))

    def test_missing_single_modern_block_not_misinterpreted_as_legacy(self):
        del self.sim.blocks[65]
        snapshot=self.capture()
        with self.assertRaises(ValueError):
            active_curve(snapshot,65)

    def test_legacy_qt_draft_has_three_fixed_x_coordinates(self):
        import os
        os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
        try:
            from PySide6.QtWidgets import QApplication
        except ImportError:
            self.skipTest('Install optional gui extra')
        from ouman_eh203.curves import HeatingCurve
        from ouman_eh203.curve_gui import CurveEditor
        app=QApplication.instance() or QApplication([])
        curve=HeatingCurve(1,((-20,58),(0,41),(20,18)),True)
        dialog=CurveEditor(curve,None,False,writable=True,experimental=True)
        try:
            self.assertEqual(len(dialog.fields),3)
            self.assertTrue(all(not a.isEnabled() for a,b in dialog.fields))
            dialog.fields[1][1].setValue(40)
            self.assertTrue(dialog.apply_button.isEnabled())
            self.assertEqual(dialog.plot.draft.active,((-20,58),(0,40),(20,18)))
        finally:
            dialog.close()
            dialog.deleteLater()


    def test_three_point_production_policy_for_both_circuits(self):
        from ouman_eh203.connection_policy import authorize_desktop_write
        from ouman_eh203.bench_parameter import execute_draft
        for pid in (65,66):
            self.sim.blocks[pid]=bytes([1])+self.sim.blocks[pid][1:]
        snapshot=self.capture()
        for pid in (65,66):
            with self.subTest(pid=pid):
                good=curve_draft_preview(snapshot,pid,((-20,55),(0,35),(20,20)))
                self.assertTrue(draft_allowed(PRODUCTION,good))
                authorize_desktop_write(PRODUCTION,good,'APPLY')
                with patch('ouman_eh203.bench_parameter.open_serial') as port:
                    with self.assertRaises(ValueError):
                        execute_draft('test',snapshot,good,'safe.json','journal.json',
                                      confirmation='BENCH',mode=PRODUCTION)
                    port.assert_not_called()
                for points in (((-20,71),(0,35),(20,20)),
                               ((-20,55),(0,35),(20,14)),
                               ((-20,35),(0,55),(20,20))):
                    draft=curve_draft_preview(snapshot,pid,points)
                    self.assertFalse(draft_allowed(PRODUCTION,draft))
                    self.assertTrue(draft_allowed(TEST_DEVICE,draft))

    def test_three_point_production_dialog_allows_both_circuits(self):
        import os
        os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
        try:
            from PySide6.QtWidgets import QApplication
        except ImportError:
            self.skipTest('Install optional gui extra')
        from ouman_eh203.curves import HeatingCurve
        from ouman_eh203.curve_settings_gui import CurveSettingsDialog
        from ouman_eh203.curve_gui import CurveEditor
        app=QApplication.instance() or QApplication([])
        for pid in (65,66):
            self.sim.blocks[pid]=bytes([1])+self.sim.blocks[pid][1:]
        snapshot=self.capture()
        dialog=CurveSettingsDialog('test','en',mode=PRODUCTION)
        try:
            dialog.set_snapshot(snapshot)
            for pid in (65,66):
                with self.subTest(pid=pid):
                    self.assertTrue(dialog.writable(pid))
                    self.assertEqual(dialog.edit_buttons[pid].text(),'Edit curve')
                    editor=CurveEditor(dialog.plots[pid].curve,None,False,writable=True)
                    try:
                        self.assertTrue(all(not a.isEnabled() for a,b in editor.fields))
                        for (_,field),value in zip(editor.fields,(55,35,20)):
                            field.setValue(value)
                        self.assertTrue(editor.apply_button.isEnabled())
                        dialog.drafts[pid]=HeatingCurve(1,editor.points())
                        dialog.refresh()
                        self.assertTrue(dialog.apply_button.isEnabled())
                        self.assertEqual(dialog.approved.steps[0][0],pid)
                        dialog.discard()
                    finally:
                        editor.close()
                        editor.deleteLater()
        finally:
            dialog.discard()
            dialog.close()
            dialog.deleteLater()
