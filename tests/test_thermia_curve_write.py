"""Offline tests for the optional Genesis 12 writer."""
import pathlib
import sys
import unittest
from unittest.mock import Mock, patch
from types import SimpleNamespace
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"tools"))
from thermia_curve_write import Client, plan, word, execute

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

    def test_invalid_unit(self):
        for unit in (0, 248):
            with self.assertRaises(ValueError):
                Client(Mock(),unit)

    def test_interrupted_write_is_uncertain(self):
        a,data,c,audit=self.fixture(apply=True)
        c.write_curve_point.side_effect=KeyboardInterrupt
        with patch("builtins.input",return_value="APPLY"),self.assertRaises(RuntimeError):
            execute(c,a,audit)
        c.write_curve_point.assert_called_once()
        self.assertEqual(audit.call_args.args[0],"outcome_uncertain")

    def test_bad_ack(self):
        c=Client(Mock())
        c.request=Mock(return_value=b"bad")
        with self.assertRaises(ConnectionError):
            c.write_curve_point(9,3450,6)

    def fixture(self, apply=False, target="35.5"):
        a=SimpleNamespace(host="test",point=4,expect="35",value=target,
                          site_min="25",site_max="50",method=6,apply=apply)
        data={(4,57,3):[12,1,10],(4,311,3):[12,1,5],
              (4,20,7):[1700,1000,500,0,(-500)&65535,(-1500)&65535,(-2500)&65535],
              (3,3,2):[4000,2500],(3,6,7):[2300,2700,3000,3500,4000,4500,5000]}
        client=Mock()
        client.read.side_effect=lambda *args: list(data[args])
        return a,data,client,Mock()

    def test_preview_never_writes(self):
        a,data,c,audit=self.fixture()
        execute(c,a,audit)
        c.write_curve_point.assert_not_called()

    def test_live_limit_rejects_target(self):
        a,data,c,audit=self.fixture(target="35.5")
        data[(3,3,2)]=[3500,2500]
        with self.assertRaises(ValueError):
            execute(c,a,audit)
        c.write_curve_point.assert_not_called()

    def test_unknown_firmware_rejects(self):
        a,data,c,audit=self.fixture()
        data[(4,57,3)]=[12,1,11]
        with self.assertRaises(ValueError):
            execute(c,a,audit)
        c.write_curve_point.assert_not_called()

    def test_changed_limits_abort_before_write(self):
        a,data,c,audit=self.fixture(apply=True)
        def confirm(*args):
            data[(3,3,2)]=[3600,2500]
            return "APPLY"
        with patch("builtins.input",side_effect=confirm),self.assertRaises(ValueError):
            execute(c,a,audit)
        c.write_curve_point.assert_not_called()

    def test_success_and_uncertain_outcome(self):
        a,data,c,audit=self.fixture(apply=True)
        def write(address,value,method):
            data[(3,6,7)][address-6]=value
        c.write_curve_point.side_effect=write
        with patch("builtins.input",return_value="APPLY"),patch("thermia_curve_write.time.sleep"):
            execute(c,a,audit)
        c.write_curve_point.assert_called_once_with(9,3550,6)
        self.assertEqual(audit.call_args.args[0],"verified")
        a,data,c,audit=self.fixture(apply=True)
        c.write_curve_point.side_effect=TimeoutError("lost ack")
        with patch("builtins.input",return_value="APPLY"),self.assertRaises(RuntimeError):
            execute(c,a,audit)
        c.write_curve_point.assert_called_once()
        self.assertEqual(audit.call_args.args[0],"outcome_uncertain")

if __name__=="__main__":
    unittest.main()
