import unittest
from ouman_eh203.protocol import request, classify, write_frame, decode
from ouman_eh203.registry import FIELDS, QUICK_IDS

class CoreProtocolTests(unittest.TestCase):
    def test_request(self):
        self.assertEqual(request(16),bytes.fromhex('02 81 02 00 10 93'))
    def test_rejection(self):
        self.assertEqual(classify(bytes.fromhex('02 01 02 00 ff 02'),95)[0],'rejected')
    def test_ack(self):
        self.assertEqual(decode(bytes.fromhex('02 02 02 00 0c 10'),12,0),b'')
    def test_corrupt(self):
        with self.assertRaises(ValueError):
            decode(bytes.fromhex('02 02 02 00 0c 11'),12,0)
    def test_write(self):
        self.assertEqual(write_frame(43,b'\x04\x00'),bytes.fromhex('02 82 04 00 2b 04 00 b5'))
    def test_registry(self):
        self.assertEqual(len(FIELDS),87)
        self.assertEqual(len(set(QUICK_IDS)),72)
        self.assertEqual(len({f[0] for f in FIELDS}),87)


    def test_relay_field_offsets(self):
        fields={row[0]:row[1:] for row in FIELDS}
        for key,pid,offset,unit in (
            ('l2_summer_valve_close',14,18,'enum'),
            ('r2_pump_type',47,5,'enum'),
            ('r2_heater_threshold',14,27,'°C'),
            ('r2_heater_hysteresis',14,28,'°C'),
        ):
            self.assertEqual(fields[key],(pid,offset,1,False,'1',unit))
