"""Offline tests for the optional Genesis 12 writer."""
import pathlib
import sys
import unittest
from unittest.mock import Mock
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"tools"))
from thermia_curve_write import Client, plan, word

class WriterTests(unittest.TestCase):
    def test_scale(self):
        self.assertEqual(word("39.50"),3950)
        for value in ("NaN","-1","81","35.001"):
            with self.assertRaises(ValueError):
                word(value)

    def test_plan(self):
        curve=[2000,2500,3000,3500,4000,4500,5000]
        self.assertEqual(plan(curve,4,3500,3450,3000,4000)[3],3450)
        for args in [(4,3400,3450,3000,4000),(4,3500,3300,3000,4000),(4,3500,3450,3500,4000)]:
            with self.assertRaises(ValueError):
                plan(curve,*args)

    def test_wire_methods(self):
        c=Client(Mock())
        for method,request,response in [
            (6,"0600090d7a","0600090d7a"),
            (16,"1000090001020d7a","1000090001")]:
            c.request=Mock(return_value=bytes.fromhex(response))
            c.write_curve_point(9,3450,method)
            c.request.assert_called_once_with(bytes.fromhex(request))
        c.request=Mock()
        with self.assertRaises(ValueError):
            c.write_curve_point(0,1,6)
        c.request.assert_not_called()

    def test_bad_ack(self):
        c=Client(Mock())
        c.request=Mock(return_value=b"bad")
        with self.assertRaises(ConnectionError):
            c.write_curve_point(9,3450,6)

if __name__=="__main__":
    unittest.main()
