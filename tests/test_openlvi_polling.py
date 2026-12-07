"""Offline regression tests for grouping, quality and missing samples."""
import importlib.util
import pathlib
import sys
import unittest
from types import SimpleNamespace
from math import nan, inf

P = pathlib.Path(__file__).resolve().parents[1]/"custom_components"/"openlvi"/"polling.py"
spec = importlib.util.spec_from_file_location("openlvi_polling_test", P)
mod = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = mod
spec.loader.exec_module(mod)

def point(key, address, count=1, area="holding"):
    return SimpleNamespace(key=key,address=address,count=count,area=area)

class PollingTests(unittest.TestCase):
    def test_adjacent_and_overlapping(self):
        points=[point("a",1),point("b",2,2),point("c",3)]
        blocks=mod.read_blocks(points)
        self.assertEqual(len(blocks),1)
        self.assertEqual((blocks[0].address,blocks[0].count),(1,3))

    def test_no_gaps_or_area_crossing(self):
        blocks=mod.read_blocks([point("a",1),point("b",3),point("c",1,area="input")])
        self.assertEqual(len(blocks),3)

    def test_limit_no_split(self):
        blocks=mod.read_blocks([point("a",1,2),point("b",3,2)],max_words=3)
        self.assertEqual([b.count for b in blocks],[2,2])

    def test_invalid_ranges(self):
        for p in (point("a",0),point("b",65536,2),point("c",1,area="coil")):
            with self.assertRaises(ValueError):
                mod.read_blocks([p])

    def test_quality_retains_timestamp_not_value(self):
        q=mod.mark_quality(None,"ok","t1")
        q=mod.mark_quality(q,"read_error","t2")
        self.assertEqual(q,{"quality":"read_error","last_attempt":"t2","last_success":"t1"})
        self.assertEqual(mod.mark_quality(q,"ok","t3")["last_success"],"t3")

    def test_finite_values(self):
        for v in (0,-5,1.5):
            self.assertTrue(mod.valid_measurement(v))
        for v in (None,nan,inf,-inf,True,"12"):
            self.assertFalse(mod.valid_measurement(v))

if __name__=="__main__":
    unittest.main()
