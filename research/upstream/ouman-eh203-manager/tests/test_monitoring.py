import unittest
from ouman_eh203.monitoring import OperationManager, demo_serial, temperature, decode_samples, t6_temperature_route

class MonitoringTests(unittest.TestCase):
    def test_temperature(self):
        self.assertEqual(temperature(bytes.fromhex("fe0c")), -5)
        self.assertIsNone(temperature(bytes.fromhex("865a")))
        with self.assertRaises(ValueError):
            temperature(b"\x00")

    def test_session(self):
        ser = demo_serial()
        closed = []
        ser.close = lambda: closed.append(True)
        manager = OperationManager("", True, factory=lambda: ser)
        samples = []
        identity = []
        def sample(pid, value, stamp):
            samples.append((pid, value))
            if len(samples) == 24:
                manager.stop()
        manager.run(identity.append, sample)
        self.assertEqual(identity, ["44 45 4d 4f"])
        self.assertEqual(samples[:22], [(18, -5), (20, 28), (21, 21), ('l1_target', 30), ('l2_target', 46), ('dhw_target', 58), ('l1_mode', 1), ('l2_mode', 2), ('dhw_mode', 0), ('r1', True), ('r2', False), ('dhw_valve', 26), ('l1_room_setpoint', 21.5), ('l2_room', 20), ('t6_free', None), (23, 24.2), (24, 25.1), (25, 52.5), (26, 41.5), (33, 21.4), (34, 10.3), (41, 25.2)])
        self.assertEqual([(pid, len(curve.active)) for pid, curve in samples[22:]], [(65, 5), (66, 3)])
        self.assertTrue(all(tx[1] == 0x81 for tx in ser.writes))
        self.assertEqual(closed, [True])

    def test_new_temperature_channels(self):
        for pid, raw, expected in ((34, '0406', 10.3), (41, '09d8', 25.2)):
            self.assertEqual(decode_samples(pid, bytes.fromhex(raw)), [(pid, expected)])
            self.assertEqual(decode_samples(pid, bytes.fromhex('865a')), [(pid, None)])

    def test_t6_routes(self):
        data = bytearray([12] * 31)
        self.assertIsNone(t6_temperature_route(data))
        data[8] = 5
        self.assertEqual(t6_temperature_route(data), 'l2_room')
        data[8], data[9] = 12, 5
        self.assertEqual(t6_temperature_route(data), 't6_free')
        for conflict in (8, 11, 12, 19):
            data[conflict] = 5
            self.assertIsNone(t6_temperature_route(data))
            data[conflict] = 12
        self.assertIsNone(t6_temperature_route(data[:20]))

    def test_t6_role_change_during_read(self):
        for role, changed, expected in ((8, False, (20, None)), (9, False, (None, 20)),
                                       (8, True, (None, None)), (11, False, (None, None)),
                                       (19, False, (None, None))):
            ser = demo_serial()
            routing = bytearray([12] * 31)
            routing[role] = 5
            ser.blocks[17] = bytes(routing)
            original_write = ser.write
            def write(tx):
                n = original_write(tx)
                if tx[4] == 27 and changed:
                    routing[role], routing[11] = 12, 5
                    ser.blocks[17] = bytes(routing)
                return n
            ser.write = write
            manager = OperationManager('', True, factory=lambda: ser)
            samples = {}
            def sample(key, value, stamp):
                samples[key] = value
                if key == 't6_free':
                    manager.stop()
            manager.run(lambda *_: None, sample)
            self.assertEqual((samples['l2_room'], samples['t6_free']), expected)
            self.assertTrue(all(tx[1] == 0x81 for tx in ser.writes))

    def test_failure_closes(self):
        ser = demo_serial()
        ser.fault = "checksum"
        closed = []
        ser.close = lambda: closed.append(True)
        manager = OperationManager("", True, factory=lambda: ser)
        with self.assertRaises(ValueError):
            manager.run(lambda x: None, lambda *x: None)
        self.assertEqual(closed, [True])

    def test_l2_corrected_target(self):
        data = bytearray(31)
        data[14], data[15], data[26] = 28, 46, 46
        self.assertEqual(decode_samples(15, data), [('l1_target', 28), ('l2_target', 46)])
        data[14], data[25], data[26] = 27, 5, 51
        self.assertEqual(decode_samples(15, data), [('l1_target', 27), ('l2_target', 51)])
        self.assertEqual(decode_samples(15, data[:15]), [('l1_target', 27), ('l2_target', None)])

    def test_control_decoding(self):
        self.assertEqual(decode_samples(42, bytes.fromhex("0521")), [("l1_mode", 1), ("l2_mode", 2), ("dhw_mode", 5)])
        self.assertEqual(decode_samples(45, bytes.fromhex("0010")), [("r1", False), ("r2", True)])
        self.assertEqual(decode_samples(51, bytes([100])), [("dhw_valve", 100)])
        with self.assertRaises(ValueError):
            decode_samples(51, bytes([101]))
        with self.assertRaises(ValueError):
            decode_samples(16, b"\x00")
