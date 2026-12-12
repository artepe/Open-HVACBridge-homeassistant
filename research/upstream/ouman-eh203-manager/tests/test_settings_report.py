import copy
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from ouman_eh203.backup import (load, acquire, digest, known_fields, verify_file,
    verify_read_profile, firmware_version)
from ouman_eh203.settings_report import report_text
from ouman_eh203.restore import plan, execute_simulated
from ouman_eh203.restore_preview import preview
from ouman_eh203.simulator import SimulatedSerial


class SettingsReportTests(unittest.TestCase):
    def setUp(self):
        self.base = load(Path(__file__).parent/'fixtures/eh203_215/factory_reset_pass1.json')

    def variant(self, firmware=216):
        snapshot = copy.deepcopy(self.base)
        record = snapshot['records']['1']
        rx = bytearray.fromhex(record['rx'])
        rx[13] = firmware
        rx[-1] = sum(rx[1:-1]) & 255
        record['rx'] = rx.hex(' ').upper()
        record['data'] = rx[5:-1].hex(' ').upper()
        snapshot['records_sha256'] = digest(snapshot['records'])
        return snapshot

    def test_read_only_profile(self):
        candidate = self.variant()
        self.assertTrue(verify_read_profile(candidate))
        self.assertEqual(firmware_version(candidate), '2.16')
        fields = known_fields(candidate, read_only_profile=True)
        self.assertEqual(fields['firmware'], '2.16')
        self.assertEqual(fields['fields']['l1_room_setpoint']['confidence'], 'layout_candidate')
        with self.assertRaises(ValueError):
            verify_file(candidate)
        with self.assertRaises(ValueError):
            known_fields(candidate)
        self.assertEqual(SimulatedSerial.from_snapshot(candidate).blocks[1][8],216)
        with self.assertRaises(ValueError):
            plan(candidate, self.base, allow_device_mismatch=True)
        self.assertTrue(preview(self.base, candidate)['compatible'])

    def test_unknown_firmware_accepted_but_bad_length_rejected(self):
        self.assertTrue(verify_read_profile(self.variant(217)))
        candidate = self.variant()
        rec = candidate['records']['12']
        rx = bytearray.fromhex(rec['rx'])
        del rx[-2]
        rx[2] -= 1
        rx[-1] = sum(rx[1:-1]) & 255
        rec['rx'] = rx.hex(' ').upper()
        rec['data'] = rx[5:-1].hex(' ').upper()
        candidate['records_sha256'] = digest(candidate['records'])
        with self.assertRaisesRegex(ValueError, 'ID/length'):
            verify_read_profile(candidate)

    def test_reports_use_language_and_actual_firmware_without_mutation(self):
        candidate = self.variant()
        before = copy.deepcopy(candidate)
        fi = report_text(candidate, 'fi')
        en = report_text(candidate, 'en')
        self.assertIn('Firmware: 2.16', fi)
        self.assertIn('Huonelämpötilan asetus: 21.5 °C | s. 6', fi)
        self.assertIn('Room temperature setting: 21.5 °C | p. 6', en)
        self.assertIn('alustava', fi)
        self.assertIn('provisional', en)
        self.assertIn(candidate['records_sha256'], fi)
        self.assertIn('EH-203__manual__fi.pdf', fi)
        self.assertIn('EH-203__manual__en.pdf', en)
        self.assertIn('Säätökäyrä', fi)
        self.assertIn('Schedules', en)
        self.assertEqual(candidate, before)
        self.assertNotIn('layout matches', report_text(self.base, 'en'))

    def test_capture_records_actual_firmware(self):
        sim = SimulatedSerial.from_snapshot(self.base)
        identity = bytearray(sim.blocks[1])
        identity[8] = 216
        sim.blocks[1] = bytes(identity)
        with TemporaryDirectory() as d:
            result = acquire(sim, Path(d)/'capture.json', 0, progress=lambda *_: None)
        self.assertEqual(result['device']['actual_firmware'], '2.16')
        self.assertTrue(verify_read_profile(result))
        self.assertTrue(all(tx[1] == 0x81 for tx in sim.writes))


    def test_candidate_migration_writes_only_target_settings(self):
        # The existing restore engine requires five-point mode.
        for pid in (65, 66):
            rec = self.base['records'][str(pid)]
            rx = bytearray.fromhex(rec['rx'])
            rx[5] = 0
            rx[-1] = sum(rx[1:-1]) & 255
            rec['rx'] = rx.hex(' ').upper()
            rec['data'] = rx[5:-1].hex(' ').upper()
        self.base['records_sha256'] = digest(self.base['records'])
        candidate = self.variant()
        rec = candidate['records']['12']
        rx = bytearray.fromhex(rec['rx'])
        rx[9] = 65
        rx[-1] = sum(rx[1:-1]) & 255
        rec['rx'] = rx.hex(' ').upper()
        rec['data'] = rx[5:-1].hex(' ').upper()
        candidate['records_sha256'] = digest(candidate['records'])
        report = preview(candidate, self.base)
        self.assertTrue(report['experimental'])
        self.assertEqual(report['status'], 'preview_only')
        self.assertEqual(report['steps'], [12])
        steps = plan(candidate, self.base, allow_firmware_mismatch=True)
        sim = SimulatedSerial.from_snapshot(self.base)
        with self.assertRaises(ValueError):
            execute_simulated(sim, candidate, steps, [],
                              target_identity=sim.blocks[1][:9])
        self.assertFalse(any(tx[1] == 0x82 for tx in sim.writes))
        execute_simulated(sim, candidate, steps, [],
                          target_identity=sim.blocks[1][:9],
                          allow_firmware_mismatch=True)
        self.assertEqual([tx[4] for tx in sim.writes if tx[1] == 0x82], [12])
        sim.reboot()
        self.assertEqual(sim.blocks[12][4], 65)
        self.assertEqual(sim.blocks[1][8], 215)

    def test_untested_target_with_same_version_requires_confirmation(self):
        for pid in (65, 66):
            rec = self.base['records'][str(pid)]
            rx = bytearray.fromhex(rec['rx'])
            rx[5] = 0
            rx[-1] = sum(rx[1:-1]) & 255
            rec['rx'] = rx.hex(' ').upper()
            rec['data'] = rx[5:-1].hex(' ').upper()
        self.base['records_sha256'] = digest(self.base['records'])
        target = self.variant(217)
        source = copy.deepcopy(target)
        rec = source['records']['12']
        rx = bytearray.fromhex(rec['rx'])
        rx[9] = 65
        rx[-1] = sum(rx[1:-1]) & 255
        rec['rx'] = rx.hex(' ').upper()
        rec['data'] = rx[5:-1].hex(' ').upper()
        source['records_sha256'] = digest(source['records'])
        report = preview(source, target)
        self.assertTrue(report['compatible'])
        self.assertTrue(report['experimental'])
        self.assertFalse(report['firmware_mismatch'])
        self.assertEqual(report['steps'], [12])
        with self.assertRaisesRegex(ValueError, 'experimental firmware confirmation'):
            plan(source, target)
        steps = plan(source, target, allow_firmware_mismatch=True)
        sim = SimulatedSerial.from_snapshot(target)
        with self.assertRaises(ValueError):
            execute_simulated(sim, source, steps, [])
        self.assertFalse(any(tx[1] == 0x82 for tx in sim.writes))
        execute_simulated(sim, source, steps, [], allow_firmware_mismatch=True)
        self.assertEqual([tx[4] for tx in sim.writes if tx[1] == 0x82], [12])
        self.assertEqual(sim.blocks[12][4], 65)
        self.assertEqual(sim.blocks[1][8], 217)

    def test_unknown_source_allowed_when_layout_matches(self):
        candidate = self.variant(217)
        report = preview(candidate, self.base)
        self.assertTrue(report['compatible'])
        self.assertTrue(report['experimental'])
        self.assertEqual(report['steps'], [])
        self.assertEqual(report['status'], 'no_changes')
        self.assertIn('operation may be unstable', report_text(candidate, 'en'))
        with self.assertRaisesRegex(ValueError, 'experimental firmware confirmation'):
            plan(candidate, self.base)


    def test_unrestored_routing_offset_blocks_plan(self):
        from ouman_eh203.validation import propose
        candidate = self.variant()
        rec = candidate['records']['17']
        rx = bytearray.fromhex(rec['rx'])
        rx[5+3] = 12
        rx[-1] = sum(rx[1:-1]) & 255
        rec['rx'] = rx.hex(' ').upper()
        rec['data'] = rx[5:-1].hex(' ').upper()
        candidate['records_sha256'] = digest(candidate['records'])
        sim = SimulatedSerial.from_snapshot(self.base)
        with self.assertRaisesRegex(ValueError, 'Unrestored measurement routing offsets: 3'):
            propose(candidate, 17, dict(sim.blocks))
        self.assertEqual(sim.writes, [])


    def test_actual_migration_plan_rejects_all_unrestored_routing(self):
        for pid in (65, 66):
            rec = self.base['records'][str(pid)]
            rx = bytearray.fromhex(rec['rx'])
            rx[5] = 0
            rx[-1] = sum(rx[1:-1]) & 255
            rec['rx'] = rx.hex(' ').upper()
            rec['data'] = rx[5:-1].hex(' ').upper()
        self.base['records_sha256'] = digest(self.base['records'])
        candidate = self.variant()
        rec = candidate['records']['17']
        rx = bytearray.fromhex(rec['rx'])
        rx[8] = 12
        rx[-1] = sum(rx[1:-1]) & 255
        rec['rx'] = rx.hex(' ').upper()
        rec['data'] = rx[5:-1].hex(' ').upper()
        candidate['records_sha256'] = digest(candidate['records'])
        with self.assertRaisesRegex(ValueError, 'Unrestored measurement routing offsets: 3'):
            plan(candidate, self.base, allow_firmware_mismatch=True)

    def test_trace_compares_payloads_not_headers_or_timestamps(self):
        from ouman_eh203.bench_trace import differences
        sim = SimulatedSerial.from_snapshot(self.base)
        b = bytearray(sim.blocks[44])
        b[10] = 5
        sim.blocks[44] = bytes(b)
        with TemporaryDirectory() as d:
            after = acquire(sim, Path(d)/'after.json', 0, quick=True, progress=lambda *_: None)
        self.assertEqual(differences(self.base, after), {44: [(10, 0, 5)]})
        self.assertTrue(all(tx[1] == 0x81 for tx in sim.writes))

    def test_trace_rejects_different_identity_and_incomplete_capture(self):
        from ouman_eh203.bench_trace import differences
        sim = SimulatedSerial.from_snapshot(self.base)
        b = bytearray(sim.blocks[1])
        b[0] ^= 1
        sim.blocks[1] = bytes(b)
        with TemporaryDirectory() as d:
            after = acquire(sim, Path(d)/'after.json', 0, quick=True, progress=lambda *_: None)
        with self.assertRaisesRegex(ValueError, 'Different controller'):
            differences(self.base, after)
        del after['records']['101']
        after['records_sha256'] = digest(after['records'])
        with self.assertRaises(ValueError):
            differences(self.base, after)
