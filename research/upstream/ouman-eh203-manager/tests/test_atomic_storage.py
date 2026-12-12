import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from ouman_eh203.backup import atomic_json


class AtomicStorageTests(unittest.TestCase):
    def test_create_and_replace_on_actual_platform(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'journal.json'
            atomic_json(path,{'status':'running'})
            atomic_json(path,{'status':'complete'})
            self.assertEqual(json.loads(path.read_text(encoding='utf-8')),{'status':'complete'})
            self.assertEqual(list(Path(directory).iterdir()),[path])

    def test_windows_path_flushes_file_without_posix_directory_open(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'journal.json'
            actual_fsync=os.fsync
            with patch('ouman_eh203.backup.sys.platform','win32'), \
                 patch('ouman_eh203.backup.os.fsync',wraps=actual_fsync) as sync:
                atomic_json(path,{'value':1})
                self.assertEqual(sync.call_count,1)
            self.assertEqual(json.loads(path.read_text(encoding='utf-8')),{'value':1})

    def test_file_flush_failure_preserves_original_and_cleans_temp(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'journal.json'
            atomic_json(path,{'status':'running'})
            with patch('ouman_eh203.backup.os.fsync',side_effect=OSError('flush failed')):
                with self.assertRaisesRegex(OSError,'flush failed'):
                    atomic_json(path,{'status':'complete'})
            self.assertEqual(json.loads(path.read_text(encoding='utf-8')),{'status':'running'})
            self.assertEqual(list(Path(directory).iterdir()),[path])


if __name__ == '__main__':
    unittest.main()
