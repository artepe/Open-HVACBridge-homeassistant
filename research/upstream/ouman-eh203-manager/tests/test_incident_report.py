import unittest
from pathlib import Path

from ouman_eh203.backup import load
from ouman_eh203.incident_report import incident_report, read_local


class IncidentReportTests(unittest.TestCase):
    def setUp(self):
        self.capture = load(Path(__file__).parent /
                            'fixtures/eh203_215/factory_reset_pass1.json')

    def test_shareable_report(self):
        journal = dict(status='interrupted', error='/home/private/secret.json',
                       entries=[dict(id=12, status='write_outcome_unknown',
                                     tx='PRIVATE_FRAME')],
                       changes=[dict(key='l1_room_setpoint', old='PRIVATE_VALUE',
                                     new='PRIVATE_VALUE')])
        report = incident_report('parameter_write', self.capture, journal=journal)
        self.assertIn('ID 12: write_outcome_unknown', report)
        self.assertIn('l1_room_setpoint', report)
        self.assertIn('modern (2.15/2.16)', report)
        for private in ('PRIVATE_FRAME', 'PRIVATE_VALUE', '/home/private',
                        self.capture['records']['1']['data']):
            self.assertNotIn(private, report)

    def test_missing_evidence(self):
        report = incident_report('curve_write', simulated=True, fi=True)
        self.assertIn('Simulaattori', report)
        self.assertIn('Journalia ei saatavilla', report)
        self.assertIn('Varmennettua varmuuskopiota ei saatavilla', report)
        self.assertIsNone(read_local(None))

    def test_restore_compares_source_and_target(self):
        report = incident_report('restore', self.capture, source=self.capture,
                                 journal=dict(status='partial', entries=[
                                     dict(id=14, status='not_applied')]))
        self.assertIn('Target before operation', report)
        self.assertIn('Restore source', report)
        self.assertIn('ID 14: not_applied', report)

    def test_invalid_capture_is_not_reported_as_verified(self):
        report = incident_report('restore', {'records': {}})
        self.assertIn('No verified capture available', report)
        self.assertNotIn('Closest observed layout', report)

    def test_dialog_is_nonblocking_and_report_excludes_local_details(self):
        import os
        os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
        try:
            from PySide6.QtWidgets import QApplication, QDialog, QPlainTextEdit
        except ImportError:
            self.skipTest('Install optional gui extra')
        from ouman_eh203.incident_gui import show_incident
        app = QApplication.instance() or QApplication([])
        parent = QDialog()
        dialog = show_incident(parent, 'curve_write', 'PRIVATE_LOCAL_DETAIL',
                               snapshot=self.capture)
        try:
            report = dialog.findChild(QPlainTextEdit, 'incidentReport')
            self.assertTrue(dialog.isVisible())
            self.assertTrue(dialog.isModal())
            self.assertIsNotNone(report)
            self.assertNotIn('PRIVATE_LOCAL_DETAIL', report.toPlainText())
            self.assertIn('Firmware: 2.15', report.toPlainText())
        finally:
            dialog.reject()
            parent.close()
            app.processEvents()
