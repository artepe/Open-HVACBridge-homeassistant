import unittest
from datetime import datetime, timezone

import mango_mirror as mirror


class MirrorQualityTests(unittest.TestCase):
    now = 1_800_000_000

    def point(self, key, value, unit, **changes):
        return dict(dict(unique_id=key, name=key, fc=4, address=10, unit=unit,
                         observed_unit=unit, value=value, observed_state=str(value),
                         raw_register=100, scale=0.1, offset=0, data_type='int16',
                         quality='ok', last_reported=self.stamp(self.now)), **changes)

    def stamp(self, value):
        return datetime.fromtimestamp(value, timezone.utc).isoformat()

    def normalize(self, points, *, now=None, previous=None):
        return mirror.normalize(dict(schema_version=1, source='home_assistant_state_mirror',
                                     points=points, timestamp=self.stamp(self.now),
                                     defined_points=len(points), snapshot_fresh=True),
                                previous or {}, self.now if now is None else now)

    def test_sentinels_are_rejected_even_when_mirror_reports_ok(self):
        points = [self.point('raw', 32836, '', raw_register=0x8044),
                  self.point('stale', None, '°C', raw_register=None,
                             observed_state='-3270.2', quality='stale_state')]
        rows, _ = self.normalize(points)
        self.assertEqual([row['sentinel'] for row in rows], [0x8044, 0x8042])
        self.assertTrue(all(row['quality'] == 'invalid' and row['value'] is None for row in rows))

    def test_repeated_observation_expires(self):
        point = self.point('speed', 10, 'rps', last_reported=self.stamp(self.now - 299))
        rows, _ = self.normalize([point])
        self.assertEqual(rows[0]['quality'], 'fresh')
        rows, _ = self.normalize([point], now=self.now + 1, previous={'speed': rows[0]})
        self.assertEqual((rows[0]['quality'], rows[0]['reason']), ('unchanged', 'same_report'))
        expired = mirror.expire_rows(rows, self.now + 2, snapshot_fresh=True)
        self.assertEqual((expired[0]['quality'], expired[0]['value']), ('stale', None))
        _, metadata = self.normalize([point], now=self.now + 21)
        self.assertFalse(metadata['snapshot_fresh'])

    def test_water_power_and_input_time_skew(self):
        points = [self.point('hp_menovesi', 46.4, '°C'), self.point('hp_paluuvesi', 43.1, '°C'),
                  self.point('hp_water_pump_flow', 2117, 'L/h')]
        rows, _ = self.normalize(points)
        results = {r['key']: r['value'] for r in mirror.diagnostics(rows)}
        self.assertEqual(results['water_delta'], 3.3)
        self.assertEqual(results['water_power'], 8.112)
        points[-1]['last_reported'] = self.stamp(self.now - 31)
        rows, _ = self.normalize(points)
        results = {r['key']: r['value'] for r in mirror.diagnostics(rows)}
        self.assertIsNone(results['water_power'])

    def test_future_and_naive_timestamps_are_invalid(self):
        rows, _ = self.normalize([
            self.point('future', 10, 'rps', last_reported=self.stamp(self.now + 11)),
            self.point('naive', 10, 'rps', last_reported='2026-01-01T00:00:00'),
        ])
        self.assertTrue(all(row['quality'] == 'invalid' and row['value'] is None for row in rows))
