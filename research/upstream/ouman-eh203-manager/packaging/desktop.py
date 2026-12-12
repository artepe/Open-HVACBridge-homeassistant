"""Nuitka entry point and explicit hardware-free packaged smoke test."""
import sys
from pathlib import Path


def smoke_test(destination):
    from tempfile import TemporaryDirectory
    from PySide6.QtCore import QSettings
    from PySide6.QtGui import QPdfWriter, QPainter
    from PySide6.QtWidgets import QApplication
    from ouman_eh203 import __version__
    from ouman_eh203.gui import Window, probe
    from ouman_eh203.backup import atomic_json, load
    from ouman_eh203.manuals import ManualManager, manual_tls_context
    import ssl
    from ouman_eh203.monitoring import demo_serial, read_block
    from ouman_eh203.curves import decode_curve
    from ouman_eh203.curve_settings_gui import CurveSettingsDialog
    from ouman_eh203.bench_parameter_gui import BenchParameterDialog
    from ouman_eh203.restore_gui import RestoreDialog
    context = manual_tls_context()
    if (context.verify_mode != ssl.CERT_REQUIRED or not context.check_hostname
            or not context.get_ca_certs()):
        raise RuntimeError('HTTPS trust store unavailable or verification disabled')
    app = QApplication([])
    with TemporaryDirectory() as directory:
        root = Path(directory)
        window = Window(QSettings(str(root / 'test.ini'), QSettings.Format.IniFormat))
        if __version__ not in window.windowTitle():
            raise RuntimeError('Application version missing from window title')
        window.show()
        app.processEvents()
        if window.mode.currentData() != 'serial' or window.session is not None:
            raise RuntimeError('Unexpected startup mode')
        window.mode.setCurrentIndex(window.mode.findData('demo'))
        if window.curves.settings_button.isEnabled() or window.backup_button.isEnabled():
            raise RuntimeError('Demo permits write/backup actions')
        if probe('', True) != '44 45 4d 4f':
            raise RuntimeError('Demo probe failed')
        demo = demo_serial()
        if len(decode_curve(read_block(demo,65)).active) != 5:
            raise RuntimeError('Demo curve decode failed')
        window.language.setCurrentText('fi')
        if window.tabs.tabText(2) != 'Lämmityskäyrät':
            raise RuntimeError('Translation failed')
        path = root / 'atomic.json'
        atomic_json(path, {'value': 1})
        atomic_json(path, {'value': 2})
        if load(path) != {'value': 2}:
            raise RuntimeError('Atomic save failed')
        pdf = root / 'smoke.pdf'
        writer = QPdfWriter(str(pdf))
        painter = QPainter(writer)
        if not painter.isActive():
            raise RuntimeError('PDF writer failed')
        painter.drawText(100, 100, 'EH-203 smoke test')
        painter.end()
        del painter, writer
        manager = ManualManager(root / 'manuals')
        pages, _ = manager.install('fi', pdf.read_bytes())
        if pages != 1:
            raise RuntimeError('PDF import failed')
        # Exercise dynamically imported editor constructors without hardware.
        for dialog in (CurveSettingsDialog('', 'fi', window),
                       BenchParameterDialog('', 'fi', window),
                       RestoreDialog(None, 'fi', window, port='')):
            dialog.close()
            dialog.deleteLater()
        window.close()
        app.processEvents()
    atomic_json(destination, {'status': 'ok', 'hardware': False, 'version': __version__,
                              'checks': ['startup','demo','curve','language','atomic_save','pdf','dialogs','https_trust_store']})
    return 0


if __name__ == '__main__':
    if len(sys.argv) == 3 and sys.argv[1] == '--smoke-test':
        sys.exit(smoke_test(Path(sys.argv[2]).resolve()))
    from ouman_eh203.gui import main
    sys.exit(main())
