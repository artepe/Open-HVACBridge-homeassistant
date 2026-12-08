import unittest

from nibe_service_tool import compare, dashboard, report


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
        entry = {"address": 1, "name": "<script>", "unit": "C", "scale_divisor": 10,
                 "usb_read_status": "zero_only_in_capture"}
        sample = {"values": {"1": 0}}
        data = report({"registers": [entry]}, sample)
        self.assertIsNone(data["registers"][0]["scaled"])
        self.assertIn("&lt;script&gt;", dashboard(data))
        verified = {**entry, "usb_read_status": "observed_nonzero"}
        data = report({"registers": [verified]}, {"values": {"1": 17}})
        self.assertEqual(data["registers"][0]["scaled"], 1.7)
