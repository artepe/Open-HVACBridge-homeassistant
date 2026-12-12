import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from ouman_eh203.backup import acquire,load
from ouman_eh203.bench_parameter import curve_draft_preview,draft_preview,_apply_draft
from ouman_eh203.curves import decode_curve
from ouman_eh203.simulator import SimulatedSerial


class CurveWriteTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory=Path(tmp.name)
        fixture=load(Path(__file__).parent/'fixtures/eh203_215/factory_reset_pass1.json')
        self.sim=SimulatedSerial.from_snapshot(fixture)
        for pid in (65,66):
            self.sim.blocks[pid]=bytes(1)+self.sim.blocks[pid][1:]
            self.sim.persistent[pid]=self.sim.blocks[pid]
        self.snapshot=self.capture('initial')

    def capture(self,name):
        return acquire(self.sim,self.directory/(name+'.json'),0,quick=True,progress=lambda *_:None)

    def test_settings_capture_selects_72_ids_without_repeating_identity(self):
        from ouman_eh203.backup import verify_read_profile
        from ouman_eh203.registry import QUICK_IDS
        self.sim.writes.clear()
        progress=[]
        result=acquire(self.sim,self.directory/'settings.json',0,
            settings_profile=True,progress=lambda n,total:progress.append((n,total)))
        requests=[tx[4] for tx in self.sim.writes]
        self.assertEqual(len(requests),72)
        self.assertEqual(requests[0],1)
        self.assertEqual(set(requests),set(QUICK_IDS))
        self.assertEqual(requests.count(1),1)
        self.assertEqual(progress[0],(1,72))
        self.assertEqual(progress[-1],(72,72))
        self.assertTrue(verify_read_profile(result,allow_unknown_firmware=True))

    def test_settings_capture_preserves_full_discovery_for_experimental_firmware(self):
        from ouman_eh203.backup import verify_read_profile
        identity=bytearray(self.sim.blocks[1])
        identity[8]=216
        self.sim.blocks[1]=bytes(identity)
        self.sim.writes.clear()
        progress=[]
        result=acquire(self.sim,self.directory/'experimental.json',0,
            settings_profile=True,progress=lambda n,total:progress.append((n,total)))
        requests=[tx[4] for tx in self.sim.writes]
        self.assertEqual(len(requests),256)
        self.assertEqual(requests[0],1)
        self.assertEqual(set(requests),set(range(256)))
        self.assertEqual(progress[-1],(256,256))
        self.assertTrue(verify_read_profile(result,allow_unknown_firmware=True))

    def test_routine_policy_and_confirmation_guard(self):
        from ouman_eh203.bench_parameter import draft_write_policy, execute_draft
        routine=draft_preview(self.snapshot,{'dhw_setpoint':'58.9'},expanded=True)
        self.assertEqual(draft_write_policy(routine),'routine')
        isolated=draft_preview(self.snapshot,{'l1_p_band':141},expanded=True)
        self.assertEqual(draft_write_policy(isolated),'isolated')
        mixed=draft_preview(self.snapshot,{'dhw_setpoint':'58.9','l1_p_band':141},expanded=True)
        self.assertEqual(draft_write_policy(mixed),'isolated')
        curve=curve_draft_preview(self.snapshot,65,((-20,55),(-8,45),(0,36),(5,30),(20,20)))
        self.assertEqual(draft_write_policy(curve),'routine')
        legacy=draft_preview(self.snapshot,{'dhw_setpoint':'58.9'})
        self.assertEqual(draft_write_policy(legacy),'isolated')
        with patch('ouman_eh203.bench_parameter.open_serial') as port:
            for approved in (isolated,mixed,legacy):
                with self.assertRaises(ValueError):
                    execute_draft('/dev/test',self.snapshot,approved,self.directory/'safe.json',
                                  self.directory/'journal.json',confirmation='APPLY')
            port.assert_not_called()
            with patch('ouman_eh203.bench_parameter._apply_draft') as apply:
                execute_draft('/dev/test',self.snapshot,curve,self.directory/'safe.json',
                              self.directory/'journal.json',confirmation='APPLY')
                self.assertEqual(apply.call_args.kwargs['confirmation'],'APPLY')

    def test_experimental_firmware_never_uses_routine_confirmation(self):
        from ouman_eh203.bench_parameter import draft_write_policy, execute_draft
        identity=bytearray(self.sim.blocks[1])
        identity[8]=216
        self.sim.blocks[1]=bytes(identity)
        full=acquire(self.sim,self.directory/'fw216-policy.json',0,progress=lambda *_:None)
        points=list(decode_curve(self.sim.blocks[65]).active)
        x,y=points[1]
        points[1]=(x,y-1)
        approved=curve_draft_preview(full,65,points,experimental_firmware=True)
        self.assertEqual(draft_write_policy(approved),'experimental_firmware')
        with patch('ouman_eh203.bench_parameter.open_serial') as port:
            with self.assertRaises(ValueError):
                execute_draft('/dev/test',full,approved,self.directory/'safe.json',
                              self.directory/'journal.json',confirmation='APPLY')
            port.assert_not_called()

    def test_confirmation_ui_has_safe_default_and_explicit_choice(self):
        os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
        try:
            from PySide6.QtWidgets import QApplication,QMessageBox
        except ImportError:
            self.skipTest('Install optional gui extra')
        from ouman_eh203.write_confirmation import confirm_write
        app=QApplication.instance() or QApplication([])
        approved=draft_preview(self.snapshot,{'dhw_setpoint':'58.9'},expanded=True)
        with patch('ouman_eh203.write_confirmation.QMessageBox') as box:
            box.Icon=QMessageBox.Icon
            box.ButtonRole=QMessageBox.ButtonRole
            message=box.return_value
            write,cancel=object(),object()
            message.addButton.side_effect=[write,cancel]
            message.clickedButton.return_value=cancel
            self.assertIsNone(confirm_write(None,approved,['test'],'en'))
            message.setDefaultButton.assert_called_once_with(cancel)
            message.setEscapeButton.assert_called_once_with(cancel)
            message.addButton.side_effect=[write,cancel]
            message.clickedButton.return_value=write
            self.assertEqual(confirm_write(None,approved,['test'],'en'),'APPLY')

    def test_independent_curve_and_mirror_preserve_unknown_bytes(self):
        for pid,mirror,other in ((65,12,66),(66,14,65)):
            with self.subTest(pid=pid):
                points=((-20,55),(-8,45),(0,36),(5,30),(20,20))
                approved=curve_draft_preview(self.snapshot,pid,points)
                before,after=dict(approved.before),dict(approved.after)
                self.assertEqual([p for p,_,_ in approved.steps],[pid])
                self.assertEqual({i for i in before if before[i]!=after[i]},{pid,mirror})
                self.assertEqual(after[pid][9:],before[pid][9:])
                self.assertEqual(after[mirror][3:],before[mirror][3:])
                self.assertEqual(after[mirror][:3],bytes([55,36,20]))
                self.assertEqual(decode_curve(after[pid]).active,points)
                self.assertEqual(after[other],before[other])
                self.assertEqual(draft_preview(self.snapshot,{k:n for k,_,n in approved.changes},
                    expanded=True,curves=True),approved)

    def test_readback_and_simulated_restart(self):
        points=((-20,55),(-8,45),(0,36),(5,30),(20,20))
        approved=curve_draft_preview(self.snapshot,65,points)
        result=_apply_draft(self.sim,approved,self.directory/'safe.json',
            self.directory/'journal.json',settle=lambda:None,capture_delay=0)
        self.assertEqual(decode_curve(bytes.fromhex(result['records']['65']['data'])).active,points)
        self.assertEqual(load(self.directory/'journal.json')['status'],'complete')
        self.assertEqual([tx[4] for tx in self.sim.writes if tx[1]==0x82],[65])
        self.sim.reboot()
        self.assertEqual(decode_curve(self.sim.blocks[65]).active,points)

    def test_invalid_points_and_circuit_are_blocked(self):
        for points in (
            ((-21,55),(-8,45),(0,36),(5,30),(20,20)),
            ((-20,55),(-8,45),(-8,36),(5,30),(20,20)),
            ((-20,121),(-8,45),(0,36),(5,30),(20,20)),
            ((-20,55),(-8,45),(0,36.5),(5,30),(20,20)),
        ):
            with self.subTest(points=points),self.assertRaises(ValueError):
                curve_draft_preview(self.snapshot,65,points)
        with self.assertRaises(ValueError):
            draft_preview(self.snapshot,{'l1_curve_y1':55,'l2_curve_y1':55},expanded=True,curves=True)

    def test_other_circuit_mode_does_not_block_and_mirror_mismatch_is_blocked(self):
        points=((-20,55),(-8,45),(0,36),(5,30),(20,20))
        self.sim.blocks[66]=bytes([1])+self.sim.blocks[66][1:]
        approved=curve_draft_preview(self.capture('three'),65,points)
        self.assertEqual([p for p,_,_ in approved.steps],[65])
        self.assertEqual(dict(approved.before)[66],dict(approved.after)[66])
        self.sim.blocks[66]=bytes([0])+self.sim.blocks[66][1:]
        self.sim.blocks[12]=bytes([40])+self.sim.blocks[12][1:]
        with self.assertRaisesRegex(ValueError,'mirror mismatch'):
            curve_draft_preview(self.capture('mirror'),65,points)

    def test_noop_and_unchanged_ack(self):
        original=decode_curve(self.sim.blocks[65]).active
        self.assertFalse(curve_draft_preview(self.snapshot,65,original).steps)
        points=((-20,55),(-8,45),(0,36),(5,30),(20,20))
        approved=curve_draft_preview(self.snapshot,65,points)
        with patch.object(self.sim,'apply',return_value=True):
            result=_apply_draft(self.sim,approved,self.directory/'safe.json',
                self.directory/'journal.json',settle=lambda:None,capture_delay=0)
        self.assertEqual(decode_curve(bytes.fromhex(result['records']['65']['data'])).active,original)
        self.assertEqual(load(self.directory/'journal.json')['status'],'not_applied')
        self.assertEqual([tx[4] for tx in self.sim.writes if tx[1]==0x82],[65])

    def test_experimental_firmware_requires_full_capture_and_allows_multiple_coordinates(self):
        identity=bytearray(self.sim.blocks[1])
        identity[8]=216
        self.sim.blocks[1]=bytes(identity)
        full=acquire(self.sim,self.directory/'fw216.json',0,progress=lambda *_:None)
        points=list(decode_curve(self.sim.blocks[65]).active)
        x,y=points[1]
        points[1]=(x,y-1)
        approved=curve_draft_preview(full,65,points,experimental_firmware=True)
        self.assertTrue(approved.experimental_firmware)
        self.assertEqual(len(approved.changes),1)
        self.assertEqual(len(approved.steps),1)
        x,y=points[2]
        points[2]=(x,y-1)
        approved=curve_draft_preview(full,65,points,experimental_firmware=True)
        self.assertEqual(len(approved.changes),2)
        self.assertEqual(len(approved.steps),1)

    def test_qt_draft_and_settings_preview(self):
        os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
        try:
            from PySide6.QtWidgets import QApplication
        except ImportError:
            self.skipTest('Install optional gui extra')
        from ouman_eh203.curve_gui import CurveEditor
        from ouman_eh203.curve_settings_gui import CurveSettingsDialog
        app=QApplication.instance() or QApplication([])
        curve=decode_curve(self.sim.blocks[65])
        editor=CurveEditor(curve,None,True,writable=True)
        dialog=CurveSettingsDialog('/dev/test','fi',sim=self.sim)
        try:
            self.assertFalse(editor.apply_button.isEnabled())
            self.assertFalse(editor.fields[0][0].isEnabled())
            editor.move_point(1,-8,45)
            self.assertTrue(editor.apply_button.isEnabled())
            editor.fields[1][0].setValue(0)
            self.assertFalse(editor.apply_button.isEnabled())
            editor.reset()
            self.assertFalse(editor.apply_button.isEnabled())
            dialog.set_snapshot(self.snapshot)
            self.assertTrue(dialog.edit_buttons[65].isEnabled())
            self.assertFalse(dialog.apply_button.isEnabled())
            points=((-20,55),(-8,45),(0,36),(5,30),(20,20))
            dialog.drafts[65]=type(curve)(0,points)
            dialog.refresh()
            self.assertTrue(dialog.apply_button.isEnabled())
            self.assertEqual(dialog.approved.steps[0][0],65)
            dialog.discard()
            self.assertFalse(dialog.apply_button.isEnabled())
            self.assertFalse(any(tx[1]==0x82 for tx in self.sim.writes))
        finally:
            dialog.discard()
            dialog.close()
            editor.close()
            dialog.deleteLater()
            editor.deleteLater()


if __name__=='__main__':
    unittest.main()
