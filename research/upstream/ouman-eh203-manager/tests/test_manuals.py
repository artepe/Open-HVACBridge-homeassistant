import os
import ssl
from unittest.mock import patch
import tempfile
import unittest
from pathlib import Path
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
try:
    from PySide6.QtWidgets import QApplication
    from PySide6.QtGui import QPdfWriter, QPainter
    from ouman_eh203.manuals import ManualManager, validate_url, manual_tls_context, acquire
except ImportError:
    QApplication = None

@unittest.skipIf(QApplication is None, "Install optional gui extra")
class ManualTests(unittest.TestCase):
    def test_urls(self):
        self.assertEqual(validate_url("https://example.org/a.pdf"), "https://example.org/a.pdf")
        for url in ("http://example.org/a.pdf", "file:///tmp/a.pdf", "https://user@example.org"):
            with self.assertRaises(ValueError):
                validate_url(url)

    def test_linux_tls_uses_host_bundle(self):
        with tempfile.TemporaryDirectory() as directory:
            missing = Path(directory) / 'missing.pem'
            bundle = Path(directory) / 'host.pem'
            bundle.touch()
            with patch('ouman_eh203.manuals.sys.platform', 'linux'), \
                 patch.dict(os.environ, {}, clear=True), \
                 patch('ouman_eh203.manuals.LINUX_CA_BUNDLES', (missing, bundle)), \
                 patch('ouman_eh203.manuals.ssl.create_default_context') as create:
                self.assertIs(manual_tls_context(), create.return_value)
                create.assert_called_once_with(cafile=str(bundle))

    def test_explicit_ca_override_and_windows_use_default_discovery(self):
        with tempfile.TemporaryDirectory() as directory:
            bundle = Path(directory) / 'host.pem'
            bundle.touch()
            for platform, env in (('linux', {'SSL_CERT_FILE': 'custom.pem'}),
                                  ('linux', {'SSL_CERT_DIR': 'custom-dir'}),
                                  ('win32', {})):
                with self.subTest(platform=platform, env=env), \
                     patch('ouman_eh203.manuals.sys.platform', platform), \
                     patch.dict(os.environ, env, clear=True), \
                     patch('ouman_eh203.manuals.LINUX_CA_BUNDLES', (bundle,)), \
                     patch('ouman_eh203.manuals.ssl.create_default_context') as create:
                    self.assertIs(manual_tls_context(), create.return_value)
                    create.assert_called_once_with()

    def test_tls_verifies_certificates_and_hostnames(self):
        context = manual_tls_context()
        self.assertEqual(context.verify_mode, ssl.CERT_REQUIRED)
        self.assertTrue(context.check_hostname)

    def test_remote_acquisition_uses_verified_context(self):
        from urllib.request import HTTPSHandler
        with patch('ouman_eh203.manuals.build_opener') as build:
            stream = build.return_value.open.return_value.__enter__.return_value
            stream.read.return_value = b'%PDF-test'
            self.assertEqual(acquire('https://example.org/a.pdf', True), b'%PDF-test')
            handler = build.call_args.args[1]
            self.assertIsInstance(handler, HTTPSHandler)
            self.assertEqual(handler._context.verify_mode, ssl.CERT_REQUIRED)
            self.assertTrue(handler._context.check_hostname)

    def test_install_preserves_valid_copy(self):
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "source.pdf"
            writer = QPdfWriter(str(source))
            painter = QPainter(writer)
            painter.drawText(100, 100, "Test manual")
            painter.end()
            del painter, writer
            manager = ManualManager(Path(directory) / "manuals")
            data = source.read_bytes()
            pages, digest = manager.install("fi", data)
            self.assertEqual(pages, 1)
            self.assertEqual(len(digest), 64)
            with self.assertRaises(ValueError):
                manager.install("fi", b"invalid")
            self.assertEqual(manager.path("fi").read_bytes(), data)
            self.assertEqual(manager.inspect(manager.path("fi")), (pages, digest))

    def test_acquisition_worker_lifecycle(self):
        from PySide6.QtCore import QSettings, QEventLoop, QTimer, QCoreApplication, QEvent
        from ouman_eh203.manual_gui import ManualSettings
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "source.pdf"
            writer = QPdfWriter(str(source))
            painter = QPainter(writer)
            painter.drawText(100, 100, "Test manual")
            painter.end()
            del painter, writer
            settings = QSettings(str(Path(directory) / "settings.ini"), QSettings.Format.IniFormat)
            dialog = ManualSettings(settings, "en", directory=Path(directory) / "manuals")
            dialog.start("en", str(source), False)
            worker = dialog.worker
            loop = QEventLoop()
            worker.finished.connect(loop.quit)
            timer = QTimer()
            timer.setSingleShot(True)
            timer.timeout.connect(loop.quit)
            timer.start(5000)
            loop.exec()
            timer.stop()
            if dialog.worker is not None:
                worker.wait()
                app.processEvents()
            self.assertIsNone(dialog.worker)
            self.assertTrue(all(widget.isEnabled() for widget in dialog.controls))
            self.assertEqual(dialog.manager.path("en").read_bytes(), source.read_bytes())
            self.assertEqual(dialog.status.text(), "Saved.")
            dialog.close()
            dialog.deleteLater()
            del worker
            QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
            app.processEvents()
            del dialog, timer, loop
