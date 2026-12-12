"""Desktop foundation. Only canonical identity reads are exposed."""
import sys
from serial.tools.list_ports import comports
from pathlib import PurePath, Path
from . import __version__
from .offline_gui import OfflinePage
from threading import Event
from .backup import acquire, inspection_profile, firmware_version, firmware_warning, load
from .monitoring import OperationManager
from .dashboard import Dashboard
from .curve_gui import CurvePage
from PySide6.QtCore import QSettings, QThread, Signal, QCoreApplication, QEvent
from PySide6.QtGui import QPalette, QColor
from PySide6.QtWidgets import (QApplication, QWidget, QMainWindow, QVBoxLayout,
    QHBoxLayout, QLabel, QPushButton, QComboBox, QLineEdit, QTabWidget, QFileDialog, QProgressDialog, QMessageBox, QGroupBox)
from .protocol import request, classify
from .transport import open_serial, exchange
from .simulator import SimulatedSerial
from .connection_policy import SERIAL_MODES, TEST_DEVICE, mode_label, mode_notice

STRINGS = {
    "en": ("Monitoring", "Configuration", "Probe connection", "Monitoring stopped",
           "Default simulator", "Serial port", "Identity response (hex)", "Read-only foundation; configuration tools are planned."),
    "fi": ("Käytönvalvonta", "Asetusten hallinta", "Testaa yhteys", "Käytönvalvonta ei käynnissä",
           "Oletussimulaattori", "Sarjaportti", "Tunnistevastaus (hex)", "Vain luku; asetustyökalut ovat suunnitteilla."),
}

def probe(port, simulated, factory=None):
    # Synthetic identity bytes, not a claim about real firmware.
    ser = factory() if factory else (SimulatedSerial({1: b"DEMO"}) if simulated else open_serial(port))
    try:
        status, data, error = classify(exchange(ser, request(1)), 1)
        if status != "accepted" or not data:
            raise ValueError(error or status)
        return data.hex(" ")
    finally:
        if not simulated:
            ser.close()

class ProbeWorker(QThread):
    outcome = Signal(bool, str)
    def __init__(self, port, simulated, parent=None, factory=None):
        super().__init__(parent)
        self.port, self.simulated = port, simulated
        self.factory = factory
    def run(self):
        try:
            self.outcome.emit(True, probe(self.port, self.simulated, self.factory))
        except Exception as exc:
            self.outcome.emit(False, str(exc))

class MonitorWorker(QThread):
    identity = Signal(str)
    sample = Signal(object, object, str)
    failed = Signal(str)
    def __init__(self, port, simulated, parent=None, factory=None):
        super().__init__(parent)
        self.manager = OperationManager(port, simulated, factory=factory, snapshot=factory is not None)
    def run(self):
        try:
            self.manager.run(self.identity.emit, self.sample.emit)
        except Exception as exc:
            self.failed.emit(str(exc))

class BackupWorker(QThread):
    progress = Signal(int, int)
    outcome = Signal(str, str)

    def __init__(self, port, path, parent=None):
        super().__init__(parent)
        self.port, self.path = port, path
        self.cancel = Event()

    def run(self):
        try:
            ser = open_serial(self.port)
            try:
                result = acquire(ser, self.path, 0.05, progress=self.progress.emit,
                                 cancelled=self.cancel.is_set)
            finally:
                ser.close()
            if not result['complete']:
                self.outcome.emit("partial", self.path)
                return
            inspection_profile(result)
            self.outcome.emit("verified", self.path)
        except Exception as exc:
            self.outcome.emit("error", str(exc))


class Window(QMainWindow):
    def __init__(self, settings=None):
        super().__init__()
        self.settings = settings if settings is not None else QSettings("EH203Manager", "Desktop")
        self.worker = None
        self.backup_worker = None
        self.setWindowTitle(f"Ouman EH-203 Manager {__version__}")
        self.resize(1050, 640)
        root = QWidget()
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)
        bar = QHBoxLayout()
        layout.addLayout(bar)
        self.language = QComboBox()
        self.language.addItems(["en", "fi"])
        self.language.setCurrentText(self.settings.value("language", "en"))
        self.mode = QComboBox()
        self.mode.addItem(mode_label("serial"), "serial")
        self.mode.addItem(mode_label(TEST_DEVICE), TEST_DEVICE)
        self.mode.addItem("Default simulator", "demo")
        self.mode.addItem("Backup simulator", "backup")
        self.snapshot = None
        self.snapshot_sim = None
        self.snapshot_path = ""
        self.saved_blocks = None
        self.scenario_path = ""
        self.snapshot_button = QPushButton()
        self.snapshot_button.clicked.connect(self.choose_snapshot)
        self.port = QLineEdit(self.settings.value("port", "" if sys.platform == "win32" else "/dev/ttyUSB0"))
        self.port.setEnabled(False)
        self.port.setMinimumWidth(140)
        self.connect_button = QPushButton()
        self.session = None
        self.closing = False
        self.scan_button = QPushButton("↻")
        self.scan_button.clicked.connect(self.scan_ports)
        self.port_choices = QComboBox()
        self.port_choices.setMinimumContentsLength(12)
        self.port_choices.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.port_choices.activated.connect(self.select_port)
        self.port.textChanged.connect(self.sync_port_choice)
        self.live_button = QPushButton()
        self.live_button.clicked.connect(self.toggle_monitor)
        for widget in (self.language, self.mode):
            bar.addWidget(widget)
        bar.addStretch(1)
        self.manual_button = QPushButton('⚙')
        self.manual_button.clicked.connect(self.open_manual_settings)
        bar.addWidget(self.manual_button)
        connection_row = QHBoxLayout()
        layout.addLayout(connection_row)
        connection_row.addWidget(self.port, 1)
        connection_row.addWidget(self.port_choices, 1)
        connection_row.addWidget(self.scan_button)
        connection_row.addWidget(self.connect_button)
        connection_row.addWidget(self.live_button)
        self.mode_banner = QLabel()
        self.mode_banner.setWordWrap(True)
        font = self.mode_banner.font()
        font.setBold(True)
        self.mode_banner.setFont(font)
        layout.addWidget(self.mode_banner)
        self.status = QLabel()
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        layout.addWidget(self.snapshot_button)
        self.snapshot_label = QLabel()
        self.snapshot_label.setWordWrap(True)
        layout.addWidget(self.snapshot_label)
        self.save_scenario_button = QPushButton()
        self.save_scenario_button.clicked.connect(self.save_scenario)
        layout.addWidget(self.save_scenario_button)
        self.tabs = QTabWidget()
        layout.addWidget(self.tabs)
        self.monitor = Dashboard(settings=self.settings)
        self.tabs.addTab(self.monitor, '')
        self.config = QLabel()
        self.config.setWordWrap(True)
        for label in (self.config,):
            page = QWidget()
            box = QVBoxLayout(page)
            box.addWidget(label)
            self.backup_button = QPushButton()
            self.backup_button.clicked.connect(self.start_backup)
            self.backup_group = QGroupBox()
            backup_layout = QVBoxLayout(self.backup_group)
            backup_layout.addWidget(self.backup_button)
            action_row = QHBoxLayout()
            action_row.addWidget(self.backup_group, 1)
            box.addLayout(action_row)
            self.backup_result = None
            self.backup_status = QLabel()
            self.backup_status.setWordWrap(True)
            backup_layout.addWidget(self.backup_status)
            self.backup_hint = QLabel()
            self.backup_hint.setWordWrap(True)
            backup_layout.addWidget(self.backup_hint)
            self.write_group = QGroupBox()
            write_layout = QVBoxLayout(self.write_group)
            write_row = QHBoxLayout()
            write_layout.addLayout(write_row)
            action_row.addWidget(self.write_group, 2)
            self.edit_button = QPushButton()
            self.edit_button.clicked.connect(self.open_parameter_editor)
            write_row.addWidget(self.edit_button)
            self.bench_edit_button = QPushButton()
            self.bench_edit_button.clicked.connect(self.open_bench_editor)
            write_row.addWidget(self.bench_edit_button)
            self.offline = OfflinePage(self.monitor.open_help)
            self.offline.restore_callback = self.open_restore
            write_row.addWidget(self.offline.restore_button)
            self.write_hint = QLabel()
            self.write_hint.setWordWrap(True)
            write_layout.addWidget(self.write_hint)
            self.inspection_group = QGroupBox()
            inspection_layout = QVBoxLayout(self.inspection_group)
            self.use_backup_button = QPushButton()
            self.use_backup_button.clicked.connect(self.use_open_backup)
            inspection_layout.addWidget(self.use_backup_button)
            self.offline.open_button.clicked.connect(self.backup_enabled)
            self.offline.table.cellDoubleClicked.connect(self.edit_table_parameter)
            self.offline.editable_callback = self.editable_keys
            self.offline.simulation_open = self.open_configuration_path
            inspection_layout.addWidget(self.offline, 1)
            box.addWidget(self.inspection_group, 1)
            self.tabs.addTab(page, "")
        self.curves = CurvePage(self.monitor.open_help, self.open_curve_settings)
        self.tabs.addTab(self.curves, '')
        self.language.currentTextChanged.connect(self.translate)
        self.mode.currentIndexChanged.connect(self.reset_status)
        self.port.textChanged.connect(self.reset_status)
        self.connect_button.clicked.connect(self.start_probe)
        self.translate()
        self.reset_status()
        self.scan_ports()

    def choose_snapshot(self):
        if self.session is not None or self.worker is not None or self.backup_worker is not None:
            return
        path, _ = QFileDialog.getOpenFileName(self, self.snapshot_button.text(), "", "JSON (*.json)")
        if path:
            self.load_snapshot(path)

    def dirty(self):
        return self.snapshot_sim is not None and self.snapshot_sim.blocks != self.saved_blocks

    def confirm_discard(self):
        if not self.dirty():
            return True
        fi = self.language.currentText() == 'fi'
        answer = QMessageBox.question(self, self.windowTitle(),
            'Simulaatiossa on tallentamattomia muutoksia. Hylätäänkö ne?' if fi else
            'The simulation has unsaved changes. Discard them?',
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No)
        return answer == QMessageBox.StandardButton.Yes

    def open_configuration_path(self, path):
        if self.mode.currentData() == "backup":
            return self.load_snapshot(path)
        result = self.offline.open_path(path)
        self.backup_enabled()
        return result

    def use_open_backup(self):
        if self.offline.snapshot is not None and self.use_backup_button.isEnabled():
            self.load_snapshot(self.offline.path)

    def load_snapshot(self, path):
        if self.session is not None or self.worker is not None or self.backup_worker is not None:
            return False
        from .scenario import decode
        try:
            snapshot, sim, scenario = decode(load(path))
        except (OSError, ValueError, TypeError, KeyError, AttributeError, IndexError) as exc:
            self.status.setText(("Virhe: " if self.language.currentText()=="fi" else "Error: ")+str(exc))
            return False
        if not self.confirm_discard():
            return False
        self.snapshot, self.snapshot_sim = snapshot, sim
        self.snapshot_path = str(path)
        self.scenario_path = str(path) if scenario else ""
        self.saved_blocks = dict(sim.blocks)
        self.mode.setCurrentIndex(self.mode.findData("backup"))
        self.reset_status()
        return True

    def save_scenario(self):
        if not self.save_scenario_button.isEnabled():
            return
        from .scenario import encode
        from .backup import atomic_json
        fi = self.language.currentText() == 'fi'
        path, _ = QFileDialog.getSaveFileName(self, self.save_scenario_button.text(),
            'eh203-scenario.json', 'JSON (*.json)',
            options=QFileDialog.Option.DontConfirmOverwrite)
        if not path:
            return
        try:
            if Path(path).exists():
                raise FileExistsError('Choose a new filename' if not fi else 'Valitse uusi tiedostonimi')
            atomic_json(path, encode(self.snapshot, self.snapshot_sim))
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self,self.windowTitle(),str(exc))
            return
        self.saved_blocks = dict(self.snapshot_sim.blocks)
        self.scenario_path = str(path)
        self.reset_status()

    def editable_keys(self):
        from .parameter_edit import KEYS
        return KEYS if self.edit_button.isEnabled() and self.offline.snapshot == self.snapshot else ()

    def edit_table_parameter(self, row, column):
        from .parameter_edit import KEYS
        item = self.offline.table.item(row,5)
        if item and item.text() in self.editable_keys():
            self.open_parameter_editor(item.text())

    def snapshot_factory(self):
        sim = self.snapshot_sim
        return (lambda: sim) if self.mode.currentData() == "backup" and self.snapshot is not None else None

    def open_restore(self):
        if self.session is not None or self.worker is not None or self.backup_worker is not None:
            return
        from PySide6.QtWidgets import QMessageBox
        from .restore_gui import RestoreDialog
        mode = self.mode.currentData()
        if mode == "demo" or (mode in SERIAL_MODES and not self.port.text().strip()) or (mode == "backup" and self.snapshot is None):
            QMessageBox.information(self,self.windowTitle(), 'Valitse sarjaportti tai lataa simulaattorin varmuuskopio.' if self.language.currentText()=='fi' else 'Select serial port or load a simulator backup.')
            return
        dialog = RestoreDialog(None,self.language.currentText(),self,port=self.port.text().strip(),sim=self.snapshot_sim if mode == "backup" else None, mode=mode)
        dialog.exec()
        dialog.deleteLater()
        self.reset_status()

    def open_curve_settings(self):
        if not self.curves.settings_button.isEnabled() or self.session is not None or self.worker is not None or self.backup_worker is not None:
            return
        from .curve_settings_gui import CurveSettingsDialog
        mode = self.mode.currentData()
        if mode not in (*SERIAL_MODES,"backup") or (mode in SERIAL_MODES and not self.port.text().strip()) or (mode == "backup" and self.snapshot is None):
            return
        dialog=CurveSettingsDialog(self.port.text().strip(),self.language.currentText(),self,
                                   sim=self.snapshot_sim if mode == "backup" else None, mode=mode)
        dialog.exec()
        dialog.deleteLater()
        self.reset_status()

    def open_bench_editor(self):
        if (self.mode.currentData() not in SERIAL_MODES or self.session is not None or
                self.worker is not None or self.backup_worker is not None or
                not self.port.text().strip()):
            return
        from .bench_parameter_gui import BenchParameterDialog
        dialog = BenchParameterDialog(self.port.text().strip(), self.language.currentText(), self,
                                      mode=self.mode.currentData())
        dialog.exec()
        dialog.deleteLater()
        self.reset_status()

    def open_parameter_editor(self, key=None):
        if not self.edit_button.isEnabled():
            return
        from .parameter_gui import ParameterDialog
        dialog = ParameterDialog(self.snapshot_sim,self.language.currentText(),self.monitor.open_help,self)
        if isinstance(key,str):
            dialog.choice.setCurrentIndex(dialog.choice.findData(key))
        dialog.exec()
        dialog.deleteLater()
        self.reset_status()

    def accent(self, widget, role):
        # Keep native backgrounds, disabled colors and focus rendering.
        palette = QApplication.palette()
        dark = palette.color(QPalette.ColorRole.Window).lightness() < 128
        colors = {'read': ('#17568d', '#9ad0ff'),
                  'write': ('#934400', '#ffbc80'),
                  'success': ('#216b39', '#9be5ae')}
        if role in colors:
            color = QColor(colors[role][int(dark)])
            target = QPalette.ColorRole.ButtonText if isinstance(widget, QPushButton) else QPalette.ColorRole.WindowText
            for group in (QPalette.ColorGroup.Active, QPalette.ColorGroup.Inactive):
                palette.setColor(group, target, color)
        widget.setPalette(palette)

    def configuration_hint(self):
        fi = self.language.currentText() == 'fi'
        mode = self.mode.currentData()
        if self.session is not None:
            text = ('Käytönvalvonta varaa yhteyden. Pysäytä valvonta ennen asetusten hallintaa.' if fi else
                    'Monitoring owns the connection. Stop monitoring before managing settings.')
            role = None
        elif self.worker is not None or self.backup_worker is not None:
            text = 'Toiminto käynnissä. Odota sen päättymistä.' if fi else 'An operation is in progress. Wait for it to finish.'
            role = None
        elif mode in SERIAL_MODES and self.port.text().strip():
            text = ('Valvonta pysäytetty. Asetustoiminnot avaavat sarjaportin automaattisesti; valvontaa ei tarvitse käynnistää.' if fi else
                    'Monitoring stopped. Settings operations open the serial port automatically; no need to start monitoring.')
            role = 'success'
        elif mode in SERIAL_MODES:
            text = 'Valitse sarjaportti ensin.' if fi else 'Select a serial port first.'
            role = None
        elif mode == "backup":
            text = ('Simulaattoritila: muutokset eivät vaikuta fyysiseen säätimeen.' if fi else
                    'Simulator mode: changes do not affect a physical controller.') if self.snapshot is not None else ('Avaa varmuuskopio tai simulaatio ensin.' if fi else 'Open a backup or simulation first.')
            role = None
        else:
            text = ('Esittelysimulaattori: asetusten muokkaus vaatii varmuuskopion.' if fi else
                    'Demo simulator: editing settings requires a backup.')
            role = None
        if mode in SERIAL_MODES:
            text += "\n" + mode_notice(mode, fi)
            if mode == TEST_DEVICE:
                role = "write"
        self.config.setText(text)
        self.accent(self.config, role)

    def backup_enabled(self):
        idle = self.session is None and self.worker is None and self.backup_worker is None
        selected = self.mode.currentData() == "backup"
        physical = self.mode.currentData() in SERIAL_MODES
        ready = bool(self.port.text().strip()) if physical else not selected or self.snapshot is not None
        self.backup_group.setVisible(physical)
        self.write_group.setVisible(physical or selected)
        self.backup_button.setEnabled(physical and idle and ready)
        self.edit_button.setVisible(selected)
        self.edit_button.setEnabled(selected and idle and ready)
        self.bench_edit_button.setVisible(physical)
        self.bench_edit_button.setEnabled(physical and idle and ready)
        self.offline.restore_button.setEnabled((physical or selected) and idle and ready)
        self.curves.settings_button.setEnabled((physical or selected) and idle and ready)
        simulator_source = (self.offline.snapshot is not None and self.offline.simulation is None
                            and inspection_profile(self.offline.snapshot) == 'modern')
        self.use_backup_button.setVisible(not selected and simulator_source)
        self.use_backup_button.setEnabled(idle and simulator_source)
        self.offline.open_button.setEnabled(idle)
        self.save_scenario_button.setVisible(selected)
        self.save_scenario_button.setEnabled(selected and idle and self.snapshot is not None)
        fi = self.language.currentText() == 'fi'
        self.offline.mark_editable()
        self.edit_button.setToolTip(('Valitse simulaattorin varmuuskopio ja katkaise yhteys.' if fi else 'Load a simulator backup and disconnect.') if not self.edit_button.isEnabled() else '')
        self.snapshot_button.setEnabled(selected and idle)
        self.connect_button.setEnabled(idle and ready)
        self.live_button.setEnabled(self.session is not None or (idle and ready))
        self.configuration_hint()
        self.write_hint.setText(('Kirjoittaminen vaatii muutosten vahvistuksen. Kokeellisille muutoksille on erilliset turvallisuusehdot.' if fi else 'Writing requires approval. Experimental changes have separate safety requirements.') if physical else ('Muutokset kohdistuvat vain simulaattoriin.' if fi else 'Changes affect the simulator only.'))
        for widget in (self.connect_button, self.backup_button, self.offline.open_button, self.offline.compare_button):
            self.accent(widget, 'read')
        self.accent(self.bench_edit_button, 'write')
        self.accent(self.curves.settings_button, 'write' if physical else None)
        self.accent(self.offline.restore_button, 'write' if physical else None)

    def start_backup(self):
        if not self.backup_button.isEnabled():
            return
        fi = self.language.currentText() == "fi"
        path, _ = QFileDialog.getSaveFileName(self, "Varmuuskopio" if fi else "Backup",
                                              "eh203-backup.json", "JSON (*.json)", options=QFileDialog.Option.DontConfirmOverwrite)
        if not path:
            return
        if Path(path).exists():
            self.backup_outcome('exists', path)
            return
        self.backup_worker = BackupWorker(self.port.text().strip(), path, self)
        self.backup_dialog = QProgressDialog("Luetaan 256 parametria" if fi else "Reading 256 parameters",
                                            "Keskeytä" if fi else "Cancel", 0, 256, self)
        self.backup_dialog.setAutoClose(False)
        self.backup_dialog.setAutoReset(False)
        self.backup_dialog.canceled.connect(self.backup_worker.cancel.set)
        self.backup_worker.progress.connect(self.backup_progress)
        self.backup_worker.outcome.connect(self.backup_outcome)
        self.backup_worker.finished.connect(self.backup_finished)
        for widget in (self.connect_button, self.mode, self.port, self.language,
                       self.scan_button, self.port_choices, self.live_button):
            widget.setEnabled(False)
        self.backup_enabled()
        self.backup_dialog.show()
        self.backup_worker.start()

    def backup_progress(self, count, total):
        if not self.backup_worker.cancel.is_set():
            self.backup_dialog.setValue(count)

    def backup_outcome(self, state, detail):
        self.backup_result = (state, detail)
        self.translate_backup_status()

    def translate_backup_status(self):
        if self.backup_result is None:
            return
        state, detail = self.backup_result
        fi = self.language.currentText() == "fi"
        labels = {"exists": ("Tiedosto on jo olemassa; valitse uusi nimi", "File already exists; choose a new name"),
                  "verified": ("Raakakaappaus varmennettu", "Raw capture verified"),
                  "partial": ("Keskeneräinen kaappaus", "Incomplete capture"),
                  "error": ("Virhe; mahdollinen osittainen tiedosto", "Error; partial file may exist")}
        self.backup_status.setText(labels[state][0 if fi else 1] + ": " + detail)
        self.backup_status.setToolTip(detail)
        if state == 'verified':
            try:
                warning = firmware_warning(firmware_version(load(detail)), fi)
                if warning:
                    self.backup_status.setText(self.backup_status.text()+'\n'+warning)
            except (OSError, ValueError, KeyError, TypeError):
                pass
        self.accent(self.backup_status, 'success' if state == 'verified' else None)

    def backup_finished(self):
        self.backup_dialog.hide()
        self.backup_dialog.deleteLater()
        self.backup_worker.deleteLater()
        self.backup_worker = None
        for widget in (self.connect_button, self.mode, self.port, self.language,
                       self.scan_button, self.port_choices, self.live_button):
            widget.setEnabled(True)
        self.backup_enabled()

    def select_port(self, index):
        port = self.port_choices.itemData(index)
        if port:
            self.port.setText(port)

    def sync_port_choice(self, *_):
        self.port_choices.setCurrentIndex(self.port_choices.findData(self.port.text().strip()))

    def scan_ports(self):
        self.port_choices.clear()
        ports = list(comports())
        selected = self.port.text().strip()
        for item in sorted(ports, key=lambda p: (p.vid is None and not PurePath(p.device).name.startswith(("ttyUSB", "ttyACM")), p.device)):
            if (PurePath(item.device).name.startswith("ttyS") and
                    item.description in ("n/a", "", None) and item.device != selected):
                continue
            self.port_choices.addItem(f"{item.device} — {item.description}", item.device)
        if selected and self.port_choices.findData(selected) < 0:
            self.port_choices.addItem(selected, selected)
        self.sync_port_choice()

    def toggle_monitor(self):
        if self.session is not None:
            self.session.manager.stop()
            self.live_button.setEnabled(False)
            return
        if self.worker is not None or self.backup_worker is not None:
            return
        simulated = self.mode.currentData() not in SERIAL_MODES
        factory = self.snapshot_factory()
        if self.mode.currentData() == "backup" and factory is None:
            return
        port = self.port.text().strip()
        if not simulated and not port:
            return
        self.settings.setValue("port", port)
        self.monitor.begin(snapshot=factory is not None)
        self.curves.begin()
        self.status.setToolTip('')
        self.session = MonitorWorker(port, simulated, self, factory=factory)
        self.session.identity.connect(self.monitor_identity)
        self.session.sample.connect(self.monitor_sample)
        self.session.failed.connect(self.monitor_error)
        self.session.finished.connect(self.monitor_finished)
        for widget in (self.connect_button, self.mode, self.port, self.language,
                       self.scan_button, self.port_choices):
            widget.setEnabled(False)
        self.live_button.setText("Pysäytä valvonta" if self.language.currentText() == "fi" else "Stop monitoring")
        self.status.setText("…")
        self.accent(self.status, None)
        self.backup_enabled()
        self.session.start()

    def monitor_identity(self, detail):
        prefix = ("Oletussimulaattori" if self.language.currentText() == "fi" else "Default simulator") if self.mode.currentData() == "demo" else f"RS-232 · {self.port.text().strip()}"
        if self.mode.currentData() == "backup":
            prefix = "Varmuuskopiosimulaattori" if self.language.currentText()=="fi" else "Backup simulator"
        self.status.setToolTip(detail)
        self.status.setText(f"{prefix} · " + ("Käytönvalvonta käynnissä" if self.language.currentText() == "fi" else "Monitoring active"))
        if self.mode.currentData() in SERIAL_MODES:
            self.append_firmware_warning(detail)
        self.accent(self.status, 'success')

    def monitor_sample(self, pid, value, stamp):
        self.monitor.update_sample(pid, value, stamp)
        self.curves.update_sample(pid, value, stamp)

    def monitor_error(self, detail):
        self.accent(self.status, None)
        self.status.setText(("Virhe: " if self.language.currentText() == "fi" else "Error: ") + detail)

    def monitor_finished(self):
        self.session.deleteLater()
        self.session = None
        for widget in (self.connect_button, self.mode, self.language, self.scan_button,
                       self.port_choices, self.live_button):
            widget.setEnabled(True)
        self.port.setEnabled(self.mode.currentData() in SERIAL_MODES)
        fi = self.language.currentText() == "fi"
        self.live_button.setText("Käynnistä valvonta" if fi else "Start monitoring")
        self.monitor.end()
        self.curves.end()
        self.backup_enabled()
        if self.closing:
            self.close()
        if not self.status.text().startswith(("Virhe:", "Error:")):
            self.status.setText(STRINGS[self.language.currentText()][3])
        self.accent(self.status, None)

    def open_manual_settings(self):
        from .manual_gui import ManualSettings
        ManualSettings(self.settings, self.language.currentText(), self).exec()

    def translate(self):
        lang = self.language.currentText()
        self.settings.setValue("language", lang)
        s = STRINGS[lang]
        self.tabs.setTabText(0, s[0])
        self.tabs.setTabText(1, s[1])
        self.connect_button.setText(s[2])
        self.live_button.setText('Käynnistä valvonta' if lang == 'fi' else 'Start monitoring')
        self.live_button.setToolTip('Käynnistää jatkuvan käytönvalvonnan, ei asetusten muokkausta.' if lang == 'fi' else 'Starts continuous monitoring, not settings editing.')
        self.manual_button.setToolTip('Dokumentaatio' if lang == 'fi' else 'Documentation')
        self.manual_button.setAccessibleName(self.manual_button.toolTip())
        self.scan_button.setToolTip('Päivitä sarjaporttilista' if lang == 'fi' else 'Refresh serial port list')
        self.scan_button.setAccessibleName(self.scan_button.toolTip())
        self.port.setAccessibleName('Sarjaportti' if lang == 'fi' else 'Serial port')
        self.port_choices.setAccessibleName('Havaitut sarjaportit' if lang == 'fi' else 'Detected serial ports')
        self.mode.setAccessibleName('Yhteystila' if lang == 'fi' else 'Connection mode')
        self.language.setAccessibleName('Kieli' if lang == 'fi' else 'Language')
        self.mode.setItemText(self.mode.findData("demo"), s[4])
        for physical_mode in SERIAL_MODES:
            self.mode.setItemText(self.mode.findData(physical_mode), mode_label(physical_mode, lang=="fi"))
        self.mode.setItemText(self.mode.findData("backup"), "Simulaattori varmuuskopiosta" if lang=="fi" else "Backup simulator")
        self.snapshot_button.setText("Avaa varmuuskopio tai simulaatio" if lang=="fi" else "Open backup or simulation")
        self.monitor.translate(lang)
        self.curves.translate(lang)
        self.tabs.setTabText(2, 'Lämmityskäyrät' if lang == 'fi' else 'Heating curves')
        self.backup_group.setTitle('Varmuuskopiointi' if lang == 'fi' else 'Backup')
        self.write_group.setTitle('Asetusten muuttaminen' if lang == 'fi' else 'Edit settings')
        self.inspection_group.setTitle('Varmuuskopioiden tarkastelu' if lang == 'fi' else 'Inspect backups')
        self.backup_hint.setText('Raakakaappaus ei takaa kaikkien asetusten palautettavuutta.' if lang == 'fi' else 'Raw capture does not guarantee restoration of every setting.')
        self.backup_button.setToolTip(self.backup_hint.text())
        self.edit_button.setText('Muokkaa simulaattorin asetuksia' if lang=='fi' else 'Edit simulator settings')
        self.bench_edit_button.setText('Laitteen asetukset' if lang=='fi' else 'Controller settings')
        self.use_backup_button.setText('Siirry simulaattoriin avatulla varmuuskopiolla' if lang=='fi' else 'Switch to simulator with opened backup')
        self.save_scenario_button.setText('Tallenna simulaatio nimellä' if lang=='fi' else 'Save simulation as')
        self.offline.translate(lang)
        self.translate_backup_status()
        self.backup_button.setText('Ota varmuuskopio' if lang == 'fi' else 'Create backup')
        self.reset_status()
        if self.worker is None:
            self.status.setText(s[3])

    def reset_status(self, *_):
        selected = self.mode.currentData() == "backup"
        fi = self.language.currentText() == 'fi'
        self.snapshot_button.setVisible(selected)
        self.snapshot_label.setVisible(selected)
        mode = self.mode.currentData()
        self.mode_banner.setText(mode_notice(mode, fi) if mode in SERIAL_MODES else
                                 ('SIMULAATTORI – ei fyysisiä kirjoituksia' if fi else 'SIMULATOR – no physical writes'))
        self.accent(self.mode_banner, 'write' if mode == TEST_DEVICE else None)
        suffix = (" – TESTILAITE" if fi else " – TEST CONTROLLER") if mode == TEST_DEVICE else ""
        self.setWindowTitle(f"Ouman EH-203 Manager {__version__}" + suffix + (" *" if self.dirty() else ""))
        if self.snapshot is None:
            label = 'Valitse varmuuskopio tai simulaatio' if fi else 'Choose backup or simulation'
        elif self.dirty():
            label = 'Tallentamattomia muutoksia' if fi else 'Unsaved changes'
        elif self.scenario_path:
            label = 'Simulaatio tallennettu' if fi else 'Simulation saved'
        else:
            label = 'Simulaatio ladattu' if fi else 'Simulation loaded'
        self.snapshot_label.setText(label + (' · ' + (self.scenario_path or self.snapshot_path) if self.snapshot else ''))
        self.snapshot_label.setToolTip(self.snapshot_label.text())
        self.snapshot_label.setStyleSheet('font-weight: bold;' if self.dirty() else '')
        self.offline.open_button.setText(('Avaa varmuuskopio tai simulaatio' if fi else 'Open backup or simulation') if selected else ('Avaa varmuuskopio' if fi else 'Open backup'))
        if selected and self.snapshot is not None:
            self.offline.show_simulation(self.snapshot, self.snapshot_sim, self.scenario_path or self.snapshot_path)
        elif self.offline.simulation is not None:
            self.offline.simulation = None
            self.offline.snapshot = None
            self.offline.fields = {}
            self.offline.path = ''
            self.offline.populate()
        self.backup_enabled()
        self.port.setEnabled(self.mode.currentData() in SERIAL_MODES and self.worker is None and self.session is None and self.backup_worker is None)
        self.status.setToolTip('')
        self.status.setText(STRINGS[self.language.currentText()][3])
        self.accent(self.status, None)

    def start_probe(self):
        if self.worker is not None or self.session is not None or self.backup_worker is not None:
            return
        simulated = self.mode.currentData() not in SERIAL_MODES
        factory = self.snapshot_factory()
        if self.mode.currentData() == "backup" and factory is None:
            return
        port = self.port.text().strip()
        if not simulated and not port:
            return
        self.settings.setValue("port", port)
        self.worker = ProbeWorker(port, simulated, self, factory=factory)
        self.worker.outcome.connect(self.show_outcome)
        self.worker.finished.connect(self.finish_probe)
        for widget in (self.connect_button, self.mode, self.port, self.language):
            widget.setEnabled(False)
        self.status.setText("…" )
        self.accent(self.status, None)
        self.live_button.setEnabled(False)
        self.scan_button.setEnabled(False)
        self.port_choices.setEnabled(False)
        self.backup_enabled()
        self.worker.start()

    def show_outcome(self, ok, detail):
        fi = self.language.currentText() == "fi"
        prefix = ("Oletussimulaattori" if fi else "Default simulator") if self.mode.currentData() == "demo" else "RS-232"
        if self.mode.currentData() == "backup":
            prefix = "Varmuuskopiosimulaattori" if fi else "Backup simulator"
        label = ("Testi onnistui" if fi else "Probe succeeded") if ok else ("Virhe" if fi else "Error")
        self.status.setText(f"{prefix}: {label}: {detail}")
        if ok and self.mode.currentData() in SERIAL_MODES:
            self.append_firmware_warning(detail)
        self.accent(self.status, 'success' if ok else None)

    def append_firmware_warning(self, detail):
        try:
            data = bytes.fromhex(detail)
        except ValueError:
            return
        if len(data) >= 9 and data[4:7] == b'203':
            firmware = f'{data[8]//100}.{data[8]%100:02d}'
            warning = firmware_warning(firmware, self.language.currentText() == 'fi')
            if warning:
                self.status.setText(self.status.text()+'\n'+warning)

    def finish_probe(self):
        self.worker.deleteLater()
        self.worker = None
        self.scan_button.setEnabled(True)
        self.port_choices.setEnabled(True)
        for widget in (self.connect_button, self.mode, self.language):
            widget.setEnabled(True)
        self.port.setEnabled(self.mode.currentData() in SERIAL_MODES)
        self.backup_enabled()

    def closeEvent(self, event):
        if self.backup_worker is not None:
            self.backup_worker.cancel.set()
            event.ignore()
            return
        if self.session is not None:
            self.closing = True
            self.session.manager.stop()
            event.ignore()
            return
        if self.worker is not None:
            event.ignore()
        elif self.confirm_discard():
            super().closeEvent(event)
        else:
            self.closing = False
            event.ignore()

def main():
    app = QApplication(sys.argv)
    app.setApplicationVersion(__version__)
    window = Window()
    window.show()
    result = app.exec()
    # Normal close waits for owned operations in closeEvent. Destroy the
    # window and its children while QApplication is still alive, rather
    # than leaving the widget tree to PySide's interpreter-exit cleanup.
    # After exec() deferred deletions need to be dispatched explicitly.
    window.settings.sync()
    window.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    return result

if __name__ == "__main__":
    sys.exit(main())
