from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from nibe_service_tool import alarm_observations, compare, dashboard, report


class ServiceToolTests(unittest.TestCase):
    def test_compare_tracks_missing_and_changed_registers(self):
        before = {"identity": "F1355", "version": "9445", "values": {"1": 0, "2": 1}}
        after = {**before, "values": {"1": 1, "3": 2}}
        self.assertEqual(compare(before, after), {
            "1": {"before": 0, "after": 1},
            "2": {"before": 1, "after": None},
            "3": {"before": None, "after": 2},
        })
        with self.assertRaises(ValueError):
            compare(before, {**after, "version": "other"})

    def test_report_escapes_text_and_does_not_scale_ambiguous_zero(self):
        entry = {"address": 1, "name": "<script>", "unit": "C", "scale_divisor": 10, "data_type": "s16",
                 "usb_read_status": "zero_only_in_capture"}
        sample = {"values": {"1": 0}}
        data = report({"registers": [entry]}, sample)
        self.assertIsNone(data["registers"][0]["scaled"])
        self.assertIn("&lt;script&gt;", dashboard(data))
        verified = {**entry, "usb_read_status": "observed_nonzero"}
        data = report({"registers": [verified]}, {"values": {"1": 17}})
        self.assertEqual(data["registers"][0]["scaled"], 1.7)

    def test_alarm_observations_preserve_zero_and_skip_missing(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "samples.jsonl"
            path.write_text(
                '{"time":"t1","values":{"45001":0}}\n'
                '{"time":"t2","values":{}}\n'
                '{"time":"t3","values":{"45001":270}}\n',
                encoding="utf-8",
            )
            data = alarm_observations(path)
        self.assertEqual(data["observations"], [
            {"time": "t1", "raw": 0}, {"time": "t3", "raw": 270},
        ])
