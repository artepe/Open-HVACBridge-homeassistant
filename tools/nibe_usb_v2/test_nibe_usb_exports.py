import unittest

from nibe_usb_exports import decode_measurements, decode_settings


class ExportTests(unittest.TestCase):
    def test_settings_keeps_unknown_and_variable_fields(self):
        data = b"[NIBS;20000101]\r\n12345 -4 99\r\n12346 1 2 3\r\n"
        parsed = decode_settings(data)
        self.assertEqual(parsed["date"], "2000-01-01")
        self.assertEqual([x["fields"] for x in parsed["rows"]], [[-4, 99], [1, 2, 3]])
        with self.assertRaises(ValueError):
            decode_settings(b"[OTHER;20000101]\r\n")

    def test_log_keeps_duplicate_ids_and_reports_short_row(self):
        data = (b"Divisors\t\t10\t1\r\nDate\tTime\tA(12345)\tB(12345)\r\n"
                b"2000-01-01\t00:00:00\t-12\t7\r\n2000-01-01\t00:00:01\t")
        result = decode_measurements(data)
        self.assertEqual([x["id"] for x in result["channels"]], [12345, 12345])
        self.assertEqual(result["rows"][0]["scaled"], [-1.2, 7])
        self.assertEqual(result["rejected"][0]["line"], 4)

    def test_log_rejects_bad_divisor(self):
        with self.assertRaises(ValueError):
            decode_measurements(b"Divisors\t\t0\nDate\tTime\tA(12345)\n")


if __name__ == "__main__":
    unittest.main()
