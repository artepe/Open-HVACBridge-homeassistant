"""Layout diagnostics must not grant write authorization."""
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from ouman_eh203.backup import acquire, load, verify_read_profile
from ouman_eh203.layout_diagnostics import layout_evidence, layout_report
from ouman_eh203.simulator import SimulatedSerial


class LayoutDiagnosticsTests(unittest.TestCase):
    def setUp(self):
        self.base = load(Path(__file__).parent /
                         'fixtures/eh203_215/factory_reset_pass1.json')
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

    def capture(self, *, firmware=143, legacy=False, quick=False):
        sim = SimulatedSerial.from_snapshot(self.base)
        ident = bytearray(sim.blocks[1])
        ident[8] = firmware
        sim.blocks[1] = bytes(ident)
        if legacy:
            for pid in range(60, 67):
                del sim.blocks[pid]
            for pid in (58, 59):
                sim.blocks[pid] = sim.blocks[pid][:2]
        return acquire(sim, Path(self.temp.name)/f'capture-{firmware}.json', 0,
                       quick=quick, progress=lambda *_: None)

    def test_modern_layout(self):
        evidence = layout_evidence(self.base)
        self.assertEqual(evidence['closest'], ['modern (2.15/2.16)'])
        self.assertTrue(evidence['full_discovery'])
        self.assertEqual(evidence['accepted_count'], 72)
        self.assertEqual(evidence['comparisons']['modern (2.15/2.16)']
                         ['differences'], 0)

    def test_legacy_and_unknown_firmware(self):
        for firmware in (143, 147):
            with self.subTest(firmware=firmware):
                snap = self.capture(firmware=firmware, legacy=True)
                evidence = layout_evidence(snap)
                self.assertEqual(evidence['closest'], ['legacy (1.43)'])
                self.assertEqual(evidence['accepted_count'], 65)
                modern = evidence['comparisons']['modern (2.15/2.16)']
                self.assertEqual(modern['rejected_expected'], list(range(60, 67)))
                self.assertEqual(modern['length_mismatches'],
                                 {58: {'expected': 4, 'observed': 2},
                                  59: {'expected': 4, 'observed': 2}})
                self.assertEqual(modern['differences'], 9)
                self.assertIn('may be unavailable', layout_report(snap))
                self.assertIn('tarkista säätimen LCD-valikko',
                              layout_report(snap, fi=True))
                with self.assertRaises(ValueError):
                    verify_read_profile(snap, allow_unknown_firmware=True)

    def test_quick_capture_not_full_discovery(self):
        snap = self.capture(firmware=215, quick=True)
        evidence = layout_evidence(snap)
        self.assertFalse(evidence['full_discovery'])
        self.assertEqual(evidence['queried_count'], 72)
        self.assertEqual(evidence['closest'], ['modern (2.15/2.16)'])

    def test_modified_capture_rejected(self):
        self.base['records']['12']['rx'] = '00'
        with self.assertRaises(ValueError):
            layout_evidence(self.base)

    def test_report_does_not_export_identity_or_raw_data(self):
        report = layout_report(self.base)
        self.assertNotIn(self.base['records']['1']['data'], report)
        self.assertNotIn(self.base['records']['12']['data'], report)
        self.assertIn('does not establish', report)
