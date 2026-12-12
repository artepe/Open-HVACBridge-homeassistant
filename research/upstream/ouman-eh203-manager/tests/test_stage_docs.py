"""Regression tests for staging dependency metadata without email serialization."""
from importlib.metadata import PathDistribution
from pathlib import Path
import runpy
import tempfile
import unittest


stage_package_metadata = runpy.run_path(
    str(Path(__file__).resolve().parents[1] / 'packaging' / 'stage_docs.py')
)['stage_package_metadata']


class StageDocsTests(unittest.TestCase):
    def test_multiline_metadata_is_preserved(self):
        metadata = ('Metadata-Version: 2.1\nName: Example\nVersion: 1.0\n'
                    'License: LGPL-3.0\n\n# Introduction\n'
                    '**Important:** a Markdown heading-like line\n'
                    'Non-ASCII: lämpötila\n')
        for filename, dirname in (('METADATA', 'example-1.0.dist-info'),
                                  ('PKG-INFO', 'example-1.0.egg-info')):
            with self.subTest(filename=filename), tempfile.TemporaryDirectory() as d:
                source = Path(d) / dirname
                source.mkdir()
                (source / filename).write_text(metadata, encoding='utf-8')
                target = Path(d) / 'notices'
                target.mkdir()
                stage_package_metadata(PathDistribution(source), target)
                self.assertEqual((target / 'metadata.txt').read_text(encoding='utf-8'),
                                 metadata)

    def test_missing_metadata_fails_closed(self):
        with tempfile.TemporaryDirectory() as d:
            source = Path(d) / 'example-1.0.dist-info'
            source.mkdir()
            target = Path(d) / 'notices'
            target.mkdir()
            with self.assertRaisesRegex(RuntimeError, 'Missing distribution metadata'):
                stage_package_metadata(PathDistribution(source), target)
            self.assertFalse((target / 'metadata.txt').exists())
