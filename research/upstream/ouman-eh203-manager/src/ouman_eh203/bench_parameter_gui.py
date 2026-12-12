"""Modal, exclusively owned physical bench editor."""
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

from PySide6.QtCore import QThread, Signal, QStandardPaths
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QLabel,
    QPushButton, QInputDialog, QTableWidget, QTableWidgetItem,
    QAbstractItemView, QHeaderView, QMessageBox, QHBoxLayout, QLineEdit, QCheckBox)
from .backup import acquire, inspection_profile, inspection_fields, firmware_version, firmware_warning, observed_profile
from .bench_parameter import FIELD_MAP, expanded_draft_preview as draft_preview, execute_draft
from .metadata import PARAMETERS
from .transport import open_serial
from .write_confirmation import confirm_write
from .incident_gui import show_incident
from .connection_policy import PRODUCTION, TEST_DEVICE, SERIAL_MODES, mode_notice, production_profile, draft_allowed
from .experimental_parameters import KEYS as EXPERIMENTAL_KEYS, limits as experimental_limits, production_limits, values_from_capture, warnings_for
from .connection_policy import validate_production_draft


class BenchWorker(QThread):
    outcome = Signal(object, str)
    progress = Signal(int, int)
    phase = Signal(str, int)

    def __init__(self, port, path, parent, snapshot=None, approved=None, journal=None, confirmation=None, *, mode=PRODUCTION):
        super().__init__(parent)
        self.port, self.path = port, path
        self.snapshot, self.approved, self.journal = snapshot, approved, journal
        self.confirmation = confirmation
        self.mode = mode

    def run(self):
        try:
            if self.approved is None:
                self.phase.emit('initial_capture', 0)
                with open_serial(self.port) as ser:
                    observed = observed_profile(self.snapshot) if self.snapshot is not None else None
                    result = acquire(ser, self.path, 0.05, progress=self.progress.emit, observed=observed)
                inspection_profile(result)
                self.outcome.emit(result, str(self.path))
            else:
                result = execute_draft(self.port, self.snapshot, self.approved,
                    self.path, self.journal, confirmation=self.confirmation, progress=self.progress.emit,
                    phase=self.phase.emit, mode=self.mode)
                self.outcome.emit(result, str(self.journal))
        except Exception as exc:
            self.outcome.emit(None, str(exc) + (' | ' + str(self.journal) if self.journal else ''))


class BenchParameterDialog(QDialog):
    def __init__(self, port, lang, parent=None, *, mode=PRODUCTION):
        super().__init__(parent)
        if mode not in SERIAL_MODES:
            raise ValueError('Physical controller mode required')
        self.mode = mode
        self.port, self.lang = port, lang
        self.worker = self.snapshot = None
        self.write_supported = False
        self.partial_layout = False
        self.capture_error = ''
        self.phase_text = ''
        self.original = {}
        self.observed = {}
        self.values = {}
        self.approved = None
        self.directory = Path(QStandardPaths.writableLocation(
            QStandardPaths.StandardLocation.AppDataLocation)) / 'bench-edits'
        self.setWindowTitle(self.t('Laitteen asetukset', 'Controller settings'))
        self.resize(940, 620)
        layout = QVBoxLayout(self)
        notice = QLabel(mode_notice(mode, lang=='fi'))
        notice.setWordWrap(True)
        font = notice.font()
        font.setBold(True)
        notice.setFont(font)
        layout.addWidget(notice)
        warning = QLabel(self.t('Kynä muuttaa vain paikallista luonnosta. Kirjoitus edellyttää muutosten hyväksymistä.',
                                'Pencil edits only the local draft. Writing requires approval.'))
        warning.setWordWrap(True)
        layout.addWidget(warning)
        self.read_button = QPushButton(self.t('Lue laitteen asetukset', 'Read controller settings'))
        self.read_button.clicked.connect(self.capture)
        read_row = QHBoxLayout()
        read_row.addWidget(self.read_button, 1)
        self.full_scan = QCheckBox(self.t('Täysi kartoitus (256 ID:tä)', 'Full discovery (256 IDs)'))
        self.full_scan.setChecked(True)
        self.full_scan.setToolTip(self.t(
            'Ensimmäinen luku vaatii täyden kartoituksen. Sen jälkeen voit valita täyden kartoituksen tai käyttää havaittuja ID:itä. Valinta palautuu nopeaan lukuun onnistuneen kartoituksen jälkeen.',
            'The first read requires full discovery. After that, choose full discovery or use the observed IDs. The selection returns to fast reading after successful discovery.'))
        read_row.addWidget(self.full_scan)
        layout.addLayout(read_row)
        filter_row = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText(self.t('Hae asetuksia', 'Search settings'))
        self.search.textChanged.connect(self.filter_rows)
        filter_row.addWidget(self.search)
        self.only_editable = QCheckBox(self.t('Vain ohjelmallisesti muokattavat','Only software-editable'))
        self.only_editable.setChecked(True)
        self.only_editable.toggled.connect(self.filter_rows)
        filter_row.addWidget(self.only_editable)
        layout.addLayout(filter_row)
        self.keys = sorted(FIELD_MAP, key=lambda k: (self.group_order(k), PARAMETERS[k]['label'][lang] or k))
        self.table = QTableWidget(len(self.keys), 6)
        self.table.setHorizontalHeaderLabels(self.t(
            ['Ryhmä', 'Parametri', 'Nykyinen', 'Luonnos', 'Kirjoitusalue / tila', 'Muokkaa'],
            ['Group', 'Parameter', 'Current', 'Draft', 'Write range / status', 'Edit']))
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        for column in (2, 3, 4, 5):
            self.table.horizontalHeader().setSectionResizeMode(column, QHeaderView.ResizeMode.ResizeToContents)
        layout.addWidget(self.table)
        self.validation = QLabel()
        self.validation.setWordWrap(True)
        layout.addWidget(self.validation)
        buttons = QHBoxLayout()
        self.discard_button = QPushButton(self.t('Hylkää muutokset', 'Discard changes'))
        self.discard_button.clicked.connect(self.discard)
        buttons.addWidget(self.discard_button)
        self.apply_button = QPushButton(self.t('Esikatsele ja kirjoita', 'Preview and write'))
        self.apply_button.clicked.connect(self.commit)
        buttons.addWidget(self.apply_button)
        layout.addLayout(buttons)
        self.status = QLabel(self.t('Lue ensin laitteen asetukset.', 'Read controller settings first.'))
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.close_button = QPushButton(self.t('Sulje', 'Close'))
        self.close_button.clicked.connect(self.reject)
        layout.addWidget(self.close_button)
        self.pencils = {}
        for row, key in enumerate(self.keys):
            self.table.setItem(row, 0, QTableWidgetItem(self.circuit(key)))
            self.table.setItem(row, 1, QTableWidgetItem(PARAMETERS[key]['label'][lang] or key))
            factor, unit = FIELD_MAP[key][-2:]
            limits = self.limits(key)
            if limits is None:
                bounds = self.t('Vain luku / käsin', 'Read only / manual')
            elif self.mode == TEST_DEVICE:
                manual = PARAMETERS[key]['manual_range']
                bounds = (f'{manual[0]}…{manual[1]} {unit}' if manual else self.t('Ei tunnettua rajaa', 'No known limits'))
                bounds = self.t('Kokeellinen: ', 'Experimental: ') + bounds
            else:
                lo, hi = limits
                meta = PARAMETERS[key]
                if meta.get('choices'):
                    bounds = self.t('Tunnetut valinnat', 'Known choices')
                elif meta.get('manual_range'):
                    bounds = f'{lo}…{hi} {unit}'
                else:
                    bounds = self.t('Tarkista LCD:n rajat', 'Check LCD limits')
            item = QTableWidgetItem(bounds.rstrip())
            item.setToolTip(self.manual_hint(key))
            self.table.setItem(row, 4, item)
            pencil = QPushButton('✎' if limits is not None else 'ⓘ')
            pencil.setAccessibleName(self.t('Muokkaa ', 'Edit ') + self.label(key)
                if limits is not None else self.t('Käsin: ', 'Manual: ') + self.label(key))
            pencil.setToolTip(pencil.accessibleName() + '\n' + self.manual_hint(key))
            self.table.item(row, 1).setToolTip(self.label(key) + '\n' + self.manual_hint(key))
            pencil.setMinimumHeight(pencil.sizeHint().height())
            self.table.setRowHeight(row, max(self.table.rowHeight(row), pencil.sizeHint().height()+4))
            if limits is not None:
                pencil.clicked.connect(lambda checked=False, k=key: self.edit(k))
                self.pencils[key] = pencil
            else:
                pencil.clicked.connect(lambda checked=False, k=key: self.show_manual(k))
            self.table.setCellWidget(row, 5, pencil)
        self.filter_rows()
        self.refresh()

    def limits(self, key):
        if self.mode == TEST_DEVICE:
            return experimental_limits(key)
        return production_limits(key)

    def t(self, fi, en):
        return fi if self.lang == 'fi' else en

    def group_order(self,key):
        if '_curve_' in key:
            return 5
        if key.startswith('l1_'):
            return 0
        if key.startswith('l2_'):
            return 1
        if key.startswith('dhw_'):
            return 2
        if key.startswith(('r1_','r2_','pump_')):
            return 3
        return 4

    def circuit(self, key):
        return (self.t('L1','H1'),self.t('L2','H2'),self.t('LV','DHW'),
                self.t('Releet / pumput','Relays / pumps'),self.t('Muut','Other'),
                self.t('Lämmityskäyrät','Heating curves'))[self.group_order(key)]

    def label(self, key):
        return self.circuit(key) + ' · ' + (PARAMETERS[key]['label'][self.lang] or key)

    def manual_hint(self,key):
        meta=PARAMETERS[key]
        path=list(meta.get('menu_path',{}).get(self.lang) or [])
        label=meta.get('lcd_label',{}).get(self.lang)
        if label and label not in path:
            path.append(label)
        hint=' → '.join(path) or self.t('Tarkista säätimen käyttöohje ja LCD-valikot.',
                                        'Consult the controller manual and LCD menus.')
        page=meta.get('manual_page',{}).get(self.lang)
        if page is not None:
            hint += '\n'+self.t('Ohjekirjan sivu ', 'Manual page ')+str(page)
        return hint

    def show_manual(self,key):
        QMessageBox.information(self,self.label(key),self.t(
            'Ohjelmallista kirjoitusta ei ole hyväksytty. Tarkista asetus säätimestä.',
            'Software writing is not authorized. Check the setting on the controller.')
            +'\n'+self.manual_hint(key))

    def filter_rows(self,*_):
        query=self.search.text().strip().casefold()
        for row,key in enumerate(self.keys):
            matches=query in (self.label(key)+' '+key).casefold()
            self.table.setRowHidden(row,not matches or
                (self.only_editable.isChecked() and key not in (
                    self.original if self.snapshot is not None else EXPERIMENTAL_KEYS)))

    def display_value(self,key,value):
        if value is None:
            return '—'
        unit=FIELD_MAP[key][-1]
        choice=PARAMETERS[key].get('choices',{}).get(int(value)) if unit=='enum' else None
        if choice and value==int(value):
            return f"{choice[self.lang]} ({value})"
        return f'{value} {unit}'.rstrip()

    def dirty(self):
        return self.values != self.original

    def confirm_discard(self):
        return not self.dirty() or QMessageBox.question(self, self.windowTitle(),
            self.t('Hylätäänkö kirjoittamattomat muutokset?', 'Discard unwritten changes?'),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes

    def controls(self):
        idle = self.worker is None
        self.read_button.setEnabled(idle)
        self.full_scan.setEnabled(idle and self.snapshot is not None and not self.capture_error)
        self.close_button.setEnabled(idle)
        for key, pencil in self.pencils.items():
            pencil.setEnabled(idle and self.snapshot is not None and key in self.original and self.write_supported)
        self.discard_button.setEnabled(idle and self.dirty())
        self.apply_button.setEnabled(idle and self.approved is not None and bool(self.approved.steps))

    def refresh(self):
        self.approved = None
        for row, key in enumerate(self.keys):
            old = self.observed.get(key)
            new = self.values.get(key,old)
            for column, value in ((2, old), (3, new)):
                item = QTableWidgetItem(self.display_value(key,value))
                if column == 3 and new != old:
                    font = item.font()
                    font.setBold(True)
                    item.setFont(font)
                self.table.setItem(row, column, item)
        if self.snapshot is None:
            self.validation.clear()
        elif self.capture_error:
            self.validation.setText(self.t('Asetusten tulkinta epäonnistui: ', 'Settings interpretation failed: ') + self.capture_error)
        elif not self.write_supported:
            self.validation.setText(self.t('Firmware '+firmware_version(self.snapshot)+': vain luku; näkyvät arvot alustavia, tarkista LCD. Puuttuvat arvot eivät ole tulkittavissa.',
                'Firmware '+firmware_version(self.snapshot)+': read only; displayed values provisional, check LCD. Missing values cannot be interpreted.'))
        else:
            try:
                experimental=self.partial_layout or firmware_version(self.snapshot)!='2.15'
                self.approved = draft_preview(self.snapshot, self.values, experimental_firmware=experimental,
                                              experimental_settings=True)
                if self.approved.steps and self.mode == PRODUCTION:
                    validate_production_draft(self.approved)
                self.validation.setText(self.t('Tarkistusehdot täyttyvät', 'Validation passed') +
                    f' · {len(self.approved.changes)} ' + self.t('muutosta', 'changes') +
                    f' · {len(self.approved.steps)} ' + self.t('lohkokirjoitusta', 'block writes'))
                if self.partial_layout:
                    self.validation.setText(self.validation.text()+'\n'+self.t(
                        'Osittainen rakenne: vertaa asetusarvo LCD-näyttöön. Vain eristetty testilaite.',
                        'Partial layout: compare the setting with the LCD. Isolated test controller only.'))
                if self.mode==TEST_DEVICE:
                    self.validation.setText(self.validation.text()+'\n'+self.t(
                        'Kokeellinen kirjoitus: tarkista arvot LCD:ltä.', 'Experimental write: check values on LCD.'))
                    warnings=warnings_for(self.approved.changes,fi=self.lang=='fi')
                    if warnings:
                        self.validation.setText(self.validation.text()+'\n'+'; '.join(warnings))
                elif self.mode==PRODUCTION:
                    warnings=warnings_for(self.approved.changes,fi=self.lang=='fi')
                    if warnings:
                        self.validation.setText(self.validation.text()+'\n'+'; '.join(warnings))
            except (ValueError, ArithmeticError, OverflowError) as exc:
                self.approved = None
                self.validation.setText(self.t('Tarkista luonnos tai tee estetty muutos käsin: ', 'Check draft or make the blocked change manually: ') + str(exc))
        if self.snapshot is not None:
            warning = firmware_warning(firmware_version(self.snapshot), self.lang == 'fi')
            if warning:
                self.validation.setText(self.validation.text()+'\n'+warning)
        self.controls()

    def edit(self, key):
        if self.worker is not None or self.snapshot is None or not self.write_supported or key not in self.original:
            return
        factor, unit = FIELD_MAP[key][-2:]
        low, high = self.limits(key)
        if unit=='enum' and PARAMETERS[key].get('choices'):
            choices=sorted(set(map(Decimal,PARAMETERS[key]['choices'])) | {self.original[key]})
            labels=[self.display_value(key,v) for v in choices]
            selected,ok=QInputDialog.getItem(self,self.windowTitle(),self.label(key)+'\n'+self.manual_hint(key),
                labels,choices.index(self.values[key]) if self.values[key] in choices else 0,False)
            if ok:
                self.values[key]=choices[labels.index(selected)]
                self.refresh()
            return
        value, ok = QInputDialog.getText(self, self.windowTitle(),
            self.label(key) + (f' ({unit})' if unit else '') + '\n' +
            self.t('Kirjoitusalue', 'Write range') + f': {low}…{high}\n' +
            self.t('Askel', 'Step') + f': {factor}\n'+self.manual_hint(key),
            text=str(self.values[key]))
        if not ok:
            return
        try:
            number = Decimal(value.strip().replace(',', '.'))
            if not number.is_finite():
                raise ValueError('Non-finite value')
        except (ValueError, ArithmeticError) as exc:
            self.status.setText(str(exc))
            return
        self.values[key] = number
        self.refresh()

    def discard(self):
        if self.worker is None:
            self.values = dict(self.original)
            self.refresh()

    def set_snapshot(self, snapshot):
        self.capture_error = ''
        self.snapshot = snapshot
        profile = inspection_profile(snapshot) if snapshot is not None else None
        self.partial_layout = profile in ('legacy', 'raw')
        fields = {} if snapshot is None else inspection_fields(snapshot)
        self.observed = {key: Decimal(field['value']) for key,field in fields.items()}
        if snapshot is not None and (self.mode == TEST_DEVICE or production_profile(snapshot)):
            try:
                self.original = values_from_capture(snapshot)
                if not self.original:
                    self.capture_error = self.t('Yksikään tunnistettu asetuslohko ei vastaa parametrikarttaa.',
                                                'No recognized setting block matches the parameter map.')
            except (ValueError, KeyError, TypeError) as exc:
                self.original = {}
                self.capture_error = str(exc)
            self.observed.update(self.original)
        else:
            self.original = {}
        self.write_supported = bool(self.original)
        self.values = dict(self.original)
        self.full_scan.setChecked(snapshot is None or bool(self.capture_error))
        self.refresh()
        self.filter_rows()

    def capture(self):
        if self.worker is not None or not self.confirm_discard():
            return
        previous = None if self.full_scan.isChecked() or self.capture_error else self.snapshot
        self.set_snapshot(None)
        self.full_scan.setChecked(previous is None)
        self.start(BenchWorker(self.port, self.directory/(uuid4().hex+'-preview.json'), self,
                               snapshot=previous, mode=self.mode),
                   self.capture_done)

    def start(self, worker, callback):
        self.worker = worker
        self.controls()
        worker.phase.connect(self.show_phase)
        worker.progress.connect(self.show_progress)
        worker.outcome.connect(callback)
        worker.finished.connect(self.finished_worker)
        worker.start()

    def show_phase(self, phase, pid):
        labels = {
            'initial_capture': ('Luetaan kohdelaitteen asetuksia', 'Reading controller settings'),
            'check': ('Tarkistetaan laitteen nykytila', 'Checking current controller state'),
            'backup': ('Otetaan turvavarmuuskopio', 'Creating safety backup'),
            'check_step': (f'Tarkistetaan nykytila ennen ID {pid}:n kirjoitusta', f'Checking state before writing ID {pid}'),
            'write': (f'Kirjoitetaan ID {pid}', f'Writing ID {pid}'),
            'settle': (f'Odotetaan ID {pid}:n muutoksen asettumista', f'Waiting for ID {pid} to settle'),
            'readback': (f'Luetaan takaisin ID {pid} ja tarkistetaan muut lohkot', f'Reading back ID {pid} and checking other blocks'),
            'verified': (f'ID {pid} varmennettu', f'ID {pid} verified'),
            'not_applied': (f'ID {pid}: arvo ei muuttunut', f'ID {pid}: value unchanged'),
            'final_check': ('Varmennetaan lopputila', 'Verifying final state'),
            'final_capture': ('Luetaan lopulliset asetukset', 'Reading final settings'),
        }
        self.phase_text = self.t(*labels[phase])
        self.status.setText(self.phase_text + '…')

    def show_progress(self, count, total):
        self.status.setText(f'{self.phase_text} · {count}/{total}')

    def capture_done(self, result, detail):
        self.set_snapshot(result)
        self.status.setToolTip(detail)
        if self.capture_error:
            self.status.setText(self.t('Luettu, mutta asetusten tulkinta epäonnistui: ',
                                       'Read completed, but settings interpretation failed: ') + detail)
            return
        self.status.setText((self.t('Luettu: ', 'Read: ') if result is not None else
                             self.t('Luku epäonnistui; seuraava luku tekee täyden kartoituksen: ', 'Read failed; the next read performs full discovery: ')) + detail)

    def commit(self):
        if self.worker is not None or self.approved is None or not self.approved.steps:
            return
        approved = self.approved
        lines = [f'{self.label(k)}: {old} → {new} {FIELD_MAP[k][-1]}'.rstrip()
                 for k, old, new in approved.changes]
        lines.append(f"EH-203 {firmware_version(self.snapshot)} | {approved.identity.hex()}")
        if not draft_allowed(self.mode, approved):
            return
        confirmation=confirm_write(self,approved,lines,self.lang,mode=self.mode)
        if confirmation is None:
            return
        snapshot = self.snapshot
        self.set_snapshot(None)
        self.full_scan.setChecked(False)
        token = uuid4().hex
        self.start(BenchWorker(self.port, self.directory/(token+'-before.json'), self,
                   snapshot, approved, self.directory/(token+'-journal.json'), confirmation, mode=self.mode), self.write_done)

    def write_done(self, result, detail):
        worker = self.worker
        self.status.setToolTip(detail)
        incident = result is None
        self.set_snapshot(result)
        message = self.t('Takaisinluku varmennettu. Pysyvyys vaatii uudelleenkäynnistyksen. ',
                         'Readback verified. Persistence requires restart verification. ') if result else self.t(
            'Keskeytetty; lue nykytila ja tarkista journalointi (varmennettu / epävarma / aloittamaton) ennen uutta kirjoitusta. ',
            'Interrupted; read current state and inspect journal (verified / uncertain / not started) before another write. ')
        if result is None:
            # Show per-step outcome directly, when the durable journal is available.
            from .backup import load
            try:
                journal = load(self.worker.journal)
                message += '\n' + '\n'.join(
                    f"ID {e['id']}: " + {'verified': self.t('Varmennettu','Verified'),
                    'write_outcome_unknown': self.t('Epävarma','Uncertain'),
                    'not_applied': self.t('Ei muuttunut','Not applied'),
                    'not_started': self.t('Aloittamaton','Not started')}.get(e['status'],e['status'])
                    for e in journal['entries']) + '\n'
            except (OSError, ValueError, KeyError, TypeError):
                pass
        if result is not None:
            from .backup import load
            try:
                journal=load(self.worker.journal)
                if journal.get('status')=='not_applied':
                    incident = True
                    message=self.t('Muutos ei onnistunut. Todellinen tila luettu; tee muutos käsin, jos tarpeen.',
                                   'Change was not applied. Actual state read; make the change manually if needed.')
                    for change in journal['changes']:
                        key=change['key']
                        message+='\n'+self.label(key)+': '+str(change['old'])+' → '+str(change['new'])+'\n'+self.manual_hint(key)
                    message+='\n'
            except (OSError,ValueError,KeyError,TypeError):
                message=self.t('Nykytila luettu; tarkista kirjoituksen tulos journalista. ',
                               'Current state read; inspect the journal for the write outcome. ')
        self.status.setText(message + detail)
        if incident:
            show_incident(self, 'parameter_write', message + detail,
                          snapshot=getattr(worker, 'snapshot', None),
                          journal_path=getattr(worker, 'journal', None),
                          safety_path=getattr(worker, 'path', None), fi=self.lang=='fi')

    def finished_worker(self):
        self.worker.deleteLater()
        self.worker = None
        self.controls()

    def reject(self):
        if self.worker is None and self.confirm_discard():
            super().reject()

    def closeEvent(self, event):
        if self.worker is not None or not self.confirm_discard():
            event.ignore()
        else:
            event.accept()
