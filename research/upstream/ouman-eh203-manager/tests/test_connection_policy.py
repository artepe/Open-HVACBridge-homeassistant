import unittest
from pathlib import Path
from unittest.mock import patch
from dataclasses import replace

from ouman_eh203.backup import load
from ouman_eh203.bench_parameter import expanded_draft_preview, execute_draft
from ouman_eh203.connection_policy import (PRODUCTION, TEST_DEVICE,
    authorize_desktop_write, draft_allowed)


class ConnectionPolicyTests(unittest.TestCase):
    def setUp(self):
        self.snapshot = load(Path(__file__).parent /
                             'fixtures/eh203_215/factory_reset_pass1.json')
        self.routine = expanded_draft_preview(self.snapshot, {'dhw_setpoint':59})
        self.other = expanded_draft_preview(self.snapshot, {'dhw_high_alarm':70})

    def test_production_only_existing_routine_policy(self):
        self.assertTrue(draft_allowed(PRODUCTION,self.routine))
        self.assertFalse(draft_allowed(PRODUCTION,self.other))
        self.assertFalse(draft_allowed(PRODUCTION,replace(self.routine, experimental_firmware=True)))
        self.assertFalse(draft_allowed(PRODUCTION,replace(self.routine,
            identity=self.routine.identity[:8]+bytes([216]))))

    def test_test_controller_never_accepts_production_confirmation(self):
        for draft in (self.routine,self.other):
            with self.assertRaises(ValueError):
                authorize_desktop_write(TEST_DEVICE,draft,'APPLY')
            authorize_desktop_write(TEST_DEVICE,draft,'BENCH')
        experimental=replace(self.routine,experimental_firmware=True)
        with self.assertRaises(ValueError):
            authorize_desktop_write(TEST_DEVICE,experimental,'BENCH')
        authorize_desktop_write(TEST_DEVICE,experimental,'BENCH EXPERIMENTAL')

    def test_production_rejects_before_opening_port(self):
        with patch('ouman_eh203.bench_parameter.open_serial') as port:
            with self.assertRaises(ValueError):
                execute_draft('test',self.snapshot,self.other,'safe.json','journal.json',
                              confirmation='BENCH',mode=PRODUCTION)
            port.assert_not_called()

    def test_desktop_mode_selection_and_restricted_fields(self):
        import os
        import tempfile
        os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
        try:
            from PySide6.QtWidgets import QApplication
            from PySide6.QtCore import QSettings
        except ImportError:
            self.skipTest('Install optional gui extra')
        from ouman_eh203.gui import Window
        from ouman_eh203.bench_parameter_gui import BenchParameterDialog
        from ouman_eh203.restore_gui import RestoreDialog
        app=QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as directory:
            window=Window(QSettings(directory+'/test.ini',QSettings.Format.IniFormat))
            production=BenchParameterDialog('test','en')
            bench=BenchParameterDialog('test','en',mode=TEST_DEVICE)
            restore=RestoreDialog(None,'en')
            try:
                self.assertEqual(window.mode.currentData(),PRODUCTION)
                window.port.setText('COM3')
                window.mode.setCurrentIndex(window.mode.findData(TEST_DEVICE))
                self.assertTrue(window.port.isEnabled())
                self.assertTrue(window.backup_button.isEnabled())
                self.assertIn('TEST CONTROLLER',window.windowTitle())
                production.set_snapshot(self.snapshot)
                bench.set_snapshot(self.snapshot)
                self.assertTrue(production.pencils['dhw_setpoint'].isEnabled())
                self.assertTrue(production.pencils['dhw_high_alarm'].isEnabled())
                self.assertEqual(len(production.original),69)
                self.assertEqual(set(production.original),set(bench.original))
                with patch('ouman_eh203.bench_parameter_gui.QInputDialog.getText',
                           return_value=('72',True)):
                    production.edit('dhw_high_alarm')
                self.assertTrue(production.apply_button.isEnabled())
                production.discard()
                with patch('ouman_eh203.bench_parameter_gui.QInputDialog.getText',
                           return_value=('121',True)):
                    production.edit('dhw_high_alarm')
                self.assertFalse(production.apply_button.isEnabled())
                production.discard()
                self.assertTrue(bench.pencils['dhw_high_alarm'].isEnabled())
                restore.approved_steps=[(13,{}, {})]
                restore.refresh_actions()
                self.assertFalse(restore.apply_button.isEnabled())
                with patch.object(restore,'start_worker') as start:
                    restore.apply_restore()
                    start.assert_not_called()
            finally:
                for widget in (production,bench,restore,window):
                    widget.close()
                    widget.deleteLater()


    def test_test_controller_read_button_uses_full_capture_and_enables_editing(self):
        self._check_scalar_workflow(TEST_DEVICE)

    def test_production_read_button_uses_full_capture_and_enables_editing(self):
        self._check_scalar_workflow(PRODUCTION)

    def _check_scalar_workflow(self, mode):
        import os
        import tempfile
        from contextlib import nullcontext
        os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
        try:
            from PySide6.QtWidgets import QApplication
        except ImportError:
            self.skipTest('Install optional gui extra')
        from ouman_eh203.bench_parameter_gui import BenchParameterDialog
        from ouman_eh203.experimental_parameters import KEYS
        from ouman_eh203.simulator import SimulatedSerial
        app=QApplication.instance() or QApplication([])
        sim=SimulatedSerial.from_snapshot(self.snapshot)
        data=bytearray(sim.blocks[44])
        data[8],data[10]=25,5
        sim.blocks[44]=bytes(data)
        with tempfile.TemporaryDirectory() as directory:
            dialog=BenchParameterDialog('test','en',mode=mode)
            dialog.directory=Path(directory)
            self.assertTrue(dialog.full_scan.isChecked())
            self.assertFalse(dialog.full_scan.isEnabled())
            def run_worker(worker, callback):
                # Run the real worker synchronously; only scheduling is replaced.
                dialog.worker=worker
                dialog.controls()
                if worker.approved is None:
                    self.assertEqual(dialog.full_scan.isChecked(), worker.snapshot is None)
                    self.assertFalse(dialog.full_scan.isEnabled())
                worker.outcome.connect(callback)
                try:
                    worker.run()
                finally:
                    dialog.worker=None
                    dialog.controls()
                    worker.deleteLater()
            try:
                with patch.object(dialog,'start',side_effect=run_worker), \
                     patch('ouman_eh203.bench_parameter_gui.open_serial',
                           side_effect=lambda *a,**k: nullcontext(sim)), \
                     patch('ouman_eh203.backup.time.sleep'):
                    dialog.read_button.click()
                self.assertIsNotNone(dialog.snapshot)
                self.assertEqual(len(dialog.snapshot['records']),256)
                self.assertFalse(dialog.full_scan.isChecked())
                self.assertTrue(dialog.full_scan.isEnabled())
                self.assertEqual(set(dialog.original),set(KEYS))
                self.assertEqual(len(KEYS),69)
                self.assertEqual(dialog.original['pump_summer_threshold'],25)
                self.assertTrue(dialog.pencils['pump_summer_threshold'].isEnabled())
                with patch('ouman_eh203.bench_parameter_gui.QInputDialog.getText',
                           return_value=('22',True)):
                    dialog.edit('pump_summer_threshold')
                self.assertTrue(dialog.apply_button.isEnabled())
                self.assertEqual([p for p,_,_ in dialog.approved.steps],[44])
                self.assertEqual(dict(dialog.approved.after)[44][8],22)
                # A test double accepts the requested frame; this checks the
                # desktop workflow, not physical firmware compatibility.
                def accept(pid,data):
                    sim.blocks[pid]=data
                    return True
                with patch.object(dialog,'start',side_effect=run_worker), \
                     patch('ouman_eh203.bench_parameter_gui.confirm_write',
                           return_value='APPLY' if mode==PRODUCTION else 'BENCH EXPERIMENTAL'), \
                     patch('ouman_eh203.bench_parameter.open_serial',
                           side_effect=lambda *a,**k: nullcontext(sim)), \
                     patch('ouman_eh203.backup.time.sleep'), \
                     patch.object(sim,'apply',side_effect=accept):
                    dialog.apply_button.click()
                self.assertEqual(sim.blocks[44][8],22)
                self.assertEqual(dialog.original['pump_summer_threshold'],22)
                self.assertEqual(len(dialog.snapshot['records']),72)
                self.assertFalse(dialog.dirty())
                self.assertEqual([tx[4] for tx in sim.writes if tx[1]==0x82],[44])
                journal,=Path(directory).glob('*-journal.json')
                self.assertEqual(load(journal)['status'],'complete')
                with patch.object(dialog,'start',side_effect=run_worker), \
                     patch('ouman_eh203.bench_parameter_gui.open_serial',
                           side_effect=lambda *a,**k: nullcontext(sim)), \
                     patch('ouman_eh203.backup.time.sleep'):
                    sim.writes.clear()
                    dialog.read_button.click()
                    self.assertEqual(len(sim.writes),72)
                    self.assertEqual(len(dialog.original),69)
                    dialog.full_scan.setChecked(True)
                    sim.writes.clear()
                    dialog.read_button.click()
                    self.assertEqual(len(sim.writes),256)
                    self.assertEqual(len(dialog.original),69)
            finally:
                dialog.discard()
                dialog.close()
                dialog.deleteLater()

    def test_test_controller_displays_capture_interpretation_error(self):
        import os
        import tempfile
        os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
        try:
            from PySide6.QtWidgets import QApplication
        except ImportError:
            self.skipTest('Install optional gui extra')
        from ouman_eh203.bench_parameter_gui import BenchParameterDialog
        from ouman_eh203.backup import acquire
        from ouman_eh203.simulator import SimulatedSerial
        app=QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as directory:
            sim=SimulatedSerial.from_snapshot(self.snapshot)
            quick=acquire(sim,Path(directory)/'quick.json',0,quick=True,
                          progress=lambda *_:None)
            dialog=BenchParameterDialog('test','en',mode=TEST_DEVICE)
            try:
                dialog.capture_done(quick,'quick.json')
                self.assertIn('Full discovery capture required',dialog.validation.text())
                self.assertIn('interpretation failed',dialog.status.text())
                self.assertFalse(dialog.apply_button.isEnabled())
                dialog.set_snapshot(self.snapshot)
                self.assertEqual(dialog.capture_error,'')
                self.assertTrue(dialog.pencils['dhw_setpoint'].isEnabled())
            finally:
                dialog.close()
                dialog.deleteLater()
