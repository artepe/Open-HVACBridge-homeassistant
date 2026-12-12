import os
import tempfile
import unittest
from unittest.mock import patch
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
try:
    from PySide6.QtWidgets import QApplication
    from PySide6.QtCore import QCoreApplication, QEvent
except ImportError:
    QApplication = None

@unittest.skipIf(QApplication is None, "Install optional gui extra")
class RestoreGuiTests(unittest.TestCase):
    def setUp(self):
        from ouman_eh203.restore_gui import RestoreDialog
        self.app = QApplication.instance() or QApplication([])
        self.directory = tempfile.TemporaryDirectory()
        with patch("ouman_eh203.restore_gui.QStandardPaths.writableLocation", return_value=self.directory.name):
            self.dialog = RestoreDialog(None, "en", mode='bench')

    def tearDown(self):
        self.dialog.close()
        self.dialog.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.directory.cleanup()

    def test_filter(self):
        d = self.dialog
        d.fields = [("dhw_setpoint", 58, 60, "°C"), ("dhw_i_time", 18, 18, "s")]
        d.populate_fields()
        self.assertTrue(d.only_changes.isChecked())
        self.assertEqual(d.table.rowCount(), 1)
        d.only_changes.setChecked(False)
        self.assertEqual(d.table.rowCount(), 2)

    def test_clear_preview(self):
        d = self.dialog
        d.fields = [("dhw_setpoint", 58, 60, "°C")]
        d.technical_text = "66"
        d.technical.setEnabled(True)
        d.populate_fields()
        d.clear_preview()
        d.only_changes.setChecked(False)
        self.assertEqual(d.table.rowCount(), 0)
        self.assertFalse(d.technical.isEnabled())
        self.assertEqual(d.technical_text, "")
        self.assertEqual(d.fields, [])


    def test_finished_during_compatibility_confirmation(self):
        from unittest.mock import Mock
        d = self.dialog
        d.source = {"source": True}
        steps = [(65, {}, {})]
        for accepted in (False, True):
            with self.subTest(accepted=accepted):
                d.worker = Mock()
                d.approved_steps = None
                d.refresh_actions()
                def confirm(_):
                    # Simulate finished being dispatched by the nested modal loop.
                    d.worker_done()
                    self.assertIsNone(d.worker)
                    self.assertFalse(d.apply_button.isEnabled())
                    self.assertFalse(d.source_button.isEnabled())
                    self.assertFalse(d.choose.isEnabled())
                    d.firmware_approved = accepted
                    return accepted
                with patch.object(d, 'open_target', side_effect=confirm), \
                     patch('ouman_eh203.restore_gui.preview', return_value={'status':'preview_only','steps':[65]}), \
                     patch('ouman_eh203.restore_gui.plan', return_value=steps) as plan:
                    d.capture_done({"target": True}, "unused.json")
                    self.assertEqual(plan.called, accepted)
                    if accepted:
                        self.assertTrue(plan.call_args.kwargs['allow_firmware_mismatch'])
                self.assertEqual(d.apply_button.isEnabled(), accepted)
                self.assertTrue(d.source_button.isEnabled())
                self.assertTrue(d.choose.isEnabled())
                self.assertEqual(d.approved_steps, steps if accepted else None)

    def test_finish_after_capture_and_blocked_preview(self):
        from unittest.mock import Mock
        d = self.dialog
        d.source = {"source": True}
        for status in ('blocked', 'preview_only'):
            with self.subTest(status=status):
                d.worker = Mock()
                with patch.object(d, 'open_target', return_value=True), \
                     patch('ouman_eh203.restore_gui.preview', return_value={'status':status,'steps':[65]}), \
                     patch('ouman_eh203.restore_gui.plan', return_value=[(65, {}, {})]):
                    d.capture_done({"target": True}, "unused.json")
                    self.assertFalse(d.apply_button.isEnabled())
                d.worker_done()
                self.assertEqual(d.apply_button.isEnabled(), status == 'preview_only')


    def test_restore_progress_counts_only_verified_steps(self):
        d = self.dialog
        d.show_restore_progress('write', 1, 5, 65)
        self.assertEqual(d.restore_bar.value(), 0)
        self.assertIn('Writing settings (1/5, ID 65)', d.status.text())
        d.show_restore_progress('stabilize', 1, 5, 65)
        self.assertEqual(d.restore_bar.value(), 0)
        self.assertIn('curve stabilization', d.status.text())
        d.show_restore_progress('verified', 1, 5, 65)
        self.assertEqual(d.restore_bar.value(), 1)
        d.show_restore_progress('final_check', 5, 5, 0)
        self.assertEqual(d.restore_bar.value(), 5)
        self.assertIn('Checking final state', d.status.text())
        d.restore_done(True, 'journal.json')
        self.assertTrue(d.restore_bar.isHidden())
        self.assertIn('Restore verified by readback', d.status.text())

    def test_close_disabled_during_worker(self):
        from unittest.mock import Mock
        d = self.dialog
        d.worker = Mock()
        d.refresh_actions()
        self.assertFalse(d.close_button.isEnabled())
        d.worker_done()
        self.assertTrue(d.close_button.isEnabled())


    def test_partial_result_keeps_manual_rows_and_lcd_guidance(self):
        d = self.dialog
        d.restore_done({
            'fields': [('dhw_setpoint','58.0','58.0','°C'),
                       ('r1_config','0','5','enum')],
            'remaining': 1, 'complete': False,
            'unresolved': ['measurement_routing'],
            'raw_differences': [17,44], 'excluded_ids': [],
            'not_applied_ids': [],
        }, 'journal.json')
        self.assertIn('Partial restore', d.status.text())
        self.assertIn('Measurement routing', d.status.text())
        self.assertEqual(d.table.rowCount(), 1)
        self.assertEqual(d.table.item(0,4).text(), 'Manual review')
        self.assertTrue(d.table.item(0,4).toolTip())
        self.assertTrue(d.technical.isEnabled())
