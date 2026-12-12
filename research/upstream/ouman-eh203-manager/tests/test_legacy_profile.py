"""Synthetic legacy captures based on the observed 1.43 ID/length profile.

No field device identity, serial data or settings file is published.
"""
import copy
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from ouman_eh203.backup import (acquire, compare, digest, inspection_fields,
    inspection_profile, load, verify_file, verify_read_profile)
from ouman_eh203.bench_parameter import expanded_draft_preview
from ouman_eh203.curves import decode_legacy_curve
from ouman_eh203.monitoring import OperationManager
from ouman_eh203.restore import plan
from ouman_eh203.settings_report import report_text
from ouman_eh203.simulator import SimulatedSerial


class LegacyProfileTests(unittest.TestCase):
    def setUp(self):
        self.base = load(Path(__file__).parent/'fixtures/eh203_215/factory_reset_pass1.json')
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)

    def capture(self, firmware=143, extra_change=False):
        sim = SimulatedSerial.from_snapshot(self.base)
        ident = bytearray(sim.blocks[1])
        ident[8] = firmware
        sim.blocks[1] = bytes(ident)
        for pid in range(60, 67):
            del sim.blocks[pid]
        for pid in (58, 59):
            sim.blocks[pid] = sim.blocks[pid][:2]
        for pid, ys in ((12, (58, 41, 18)), (14, (50, 35, 18))):
            sim.blocks[pid] = bytes(ys) + sim.blocks[pid][3:]
        if extra_change:
            sim.blocks[12] = sim.blocks[12][:-1]
        with patch('ouman_eh203.backup.time.sleep'):
            snapshot = acquire(sim, self.directory/'capture.json', 0,
                               settings_profile=True, progress=lambda *_: None)
        self.assertTrue(all(tx[1] == 0x81 for tx in sim.writes))
        return snapshot, sim

    def test_legacy_read_only(self):
        snapshot, sim = self.capture()
        self.assertTrue(verify_file(snapshot, structural_only=True))
        self.assertEqual(len(snapshot['records']), 256)
        self.assertEqual(sum(r['status']=='accepted' for r in snapshot['records'].values()), 65)
        self.assertEqual(inspection_profile(snapshot), 'legacy')
        fields = inspection_fields(snapshot)
        self.assertIn('l1_room_setpoint', fields)
        self.assertNotIn('l1_curve_type', fields)
        self.assertTrue(all(f['confidence']=='layout_candidate' and not f['write_authorized']
                            for f in fields.values()))
        self.assertIn('Provisional three-point curve', report_text(snapshot, 'en'))
        self.assertIn('provisional', report_text(snapshot, 'en'))
        self.assertEqual(compare(snapshot, self.base, inspection=True)['known_fields_compared'], len(fields))
        for operation in (lambda: verify_read_profile(snapshot, allow_unknown_firmware=True),
                          lambda: verify_file(snapshot),
                          lambda: expanded_draft_preview(snapshot, {'dhw_high_alarm': 70}, experimental_firmware=True),
                          lambda: SimulatedSerial.from_snapshot(snapshot),
                          lambda: plan(snapshot, self.base, allow_device_mismatch=True, allow_firmware_mismatch=True)):
            with self.assertRaises(ValueError):
                operation()

    def test_unknown_profile_preserves_raw_only(self):
        snapshot, _ = self.capture(firmware=146, extra_change=True)
        self.assertEqual(inspection_profile(snapshot), 'raw')
        self.assertEqual(inspection_fields(snapshot), {})
        self.assertEqual(compare(snapshot, self.base, inspection=True)['known_fields_compared'], 0)
        damaged = copy.deepcopy(snapshot)
        damaged['records']['12']['rx'] = '00'
        damaged['records_sha256'] = digest(damaged['records'])
        with self.assertRaises(ValueError):
            inspection_profile(damaged)

    def test_arbitrary_version_candidate_requires_matching_layout(self):
        snapshot, _ = self.capture(firmware=147)
        self.assertEqual(inspection_profile(snapshot), 'legacy')
        with self.assertRaises(ValueError):
            verify_read_profile(snapshot, allow_unknown_firmware=True)

    def test_curve_candidate(self):
        curve = decode_legacy_curve(bytes([58, 41, 18]) + bytes(28))
        self.assertTrue(curve.provisional)
        self.assertEqual(curve.active, ((-20,58),(0,41),(20,18)))
        with self.assertRaises(ValueError):
            decode_legacy_curve(bytes(31))

    def test_live_legacy_curve_fallback(self):
        snapshot, sim = self.capture(firmware=147)
        sim.writes.clear()
        manager = OperationManager('', False, interval=0, factory=lambda: sim)
        samples = {}
        def sample(key, value, stamp):
            samples[key] = value
            if key == 66:
                manager.stop()
        manager.run(lambda *_: None, sample)
        self.assertEqual(samples[65].active, ((-20,58),(0,41),(20,18)))
        self.assertEqual(samples[66].active, ((-20,50),(0,35),(20,18)))
        self.assertTrue(samples[65].provisional)
        self.assertTrue(all(tx[1] == 0x81 for tx in sim.writes))

    def test_legacy_gui_exposes_scalar_and_curve_candidates(self):
        os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
        try:
            from PySide6.QtWidgets import QApplication
        except ImportError:
            self.skipTest('Install optional gui extra')
        from ouman_eh203.bench_parameter_gui import BenchParameterDialog
        from ouman_eh203.curve_settings_gui import CurveSettingsDialog
        from ouman_eh203.offline_gui import OfflinePage
        app = QApplication.instance() or QApplication([])
        snapshot, _ = self.capture()
        editor = BenchParameterDialog('COM4', 'en', mode='bench')
        curves = CurveSettingsDialog('COM4', 'en', mode='bench')
        offline = OfflinePage(lambda *_: None)
        try:
            editor.set_snapshot(snapshot)
            self.assertTrue(editor.observed)
            self.assertTrue(editor.write_supported)
            from ouman_eh203.experimental_parameters import KEYS
            self.assertEqual({k for k,p in editor.pencils.items() if p.isEnabled()}, set(KEYS))
            self.assertFalse(editor.apply_button.isEnabled())
            curves.set_snapshot(snapshot)
            self.assertTrue(curves.plots[65].curve.provisional)
            self.assertTrue(curves.writable(65))
            self.assertFalse(curves.apply_button.isEnabled())
            self.assertIsNone(curves.approved)
            from ouman_eh203.curves import HeatingCurve
            curves.drafts[65]=HeatingCurve(1,((-20,57),(0,40),(20,18)),True)
            curves.refresh()
            self.assertTrue(curves.apply_button.isEnabled())
            self.assertEqual(curves.approved.steps[0][0],12)
            curves.discard()
            self.assertTrue(offline.open_path(self.directory/'capture.json'))
            self.assertEqual(offline.raw.rowCount(), 256)
            self.assertGreater(offline.table.rowCount(), 0)
            self.assertIn('Provisional', offline.status.text())
            self.assertIn('operation may be unstable', offline.status.text())
            self.assertIn('operation may be unstable', curves.validation.text())
            self.assertIn('operation may be unstable', editor.validation.text())
        finally:
            for widget in (editor, curves, offline):
                widget.close()
                widget.deleteLater()
