import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("stage_hacs_candidate", ROOT / "tools/stage_hacs_candidate.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

class HacsCandidateTests(unittest.TestCase):
    def test_single_domain_package(self):
        with tempfile.TemporaryDirectory() as temp:
            path = mod.stage(Path(temp) / "candidate")
            self.assertEqual([p.name for p in (path / "custom_components").iterdir()], ["openlvi"])
            manifest = json.loads((path / "custom_components/openlvi/manifest.json").read_text())
            self.assertEqual(manifest["domain"], "openlvi")
            self.assertTrue((path / "custom_components/openlvi/ouman_usb_fallback.py").exists())
            self.assertTrue((path / "hacs.json").exists())
            a = Path(temp) / "one.zip"
            b = Path(temp) / "two.zip"
            self.assertEqual(mod.archive_tree(path, a), mod.archive_tree(path, b))
            with ZipFile(a) as z:
                self.assertFalse(any("research/" in n or "ouman_eh800/" in n for n in z.namelist()))
            with self.assertRaises(ValueError):
                mod.stage(path)
