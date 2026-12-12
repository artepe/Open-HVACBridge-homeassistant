from PySide6.QtWidgets import (QDialog,QVBoxLayout,QPushButton,QLabel,QFileDialog,
    QTableWidget,QTableWidgetItem,QAbstractItemView,QHeaderView,QMessageBox,QCheckBox,QInputDialog,QProgressBar)
from .backup import load, acquire, verify_file, observed_profile
from .restore import (adaptive_plan as plan, execute_adaptive_simulated as execute_simulated,
    execute_adaptive_bench as execute_bench, block_identity, verify_restore_capture)
from .transport import open_serial
from .incident_gui import show_incident
from .connection_policy import PRODUCTION, TEST_DEVICE, mode_notice
from PySide6.QtCore import QThread, Signal, QStandardPaths
from pathlib import Path
from uuid import uuid4
from threading import Event

class RestoreWorker(QThread):
    outcome = Signal(object, str)
    progress = Signal(int, int)
    restore_progress = Signal(str, int, int, int)
    def __init__(self, port, sim, path, source=None, target=None, steps=None, parent=None, *, mode=PRODUCTION):
        super().__init__(parent)
        self.port, self.sim, self.path = port, sim, path
        self.mode = mode
        self.source, self.target, self.steps = source, target, steps
        self.cancel = Event()
        self.safety_path = None
        self.bench_confirmation = None
        self.firmware_approved = False
    def run(self):
        try:
            if self.steps is not None:
                self.restore_progress.emit('check',0,len(self.steps),0)
                if self.sim is None:
                    if self.mode not in (PRODUCTION,TEST_DEVICE):
                        raise ValueError('Physical restore requires a serial controller mode')
                    current = load(self.safety_path)
                    verify_restore_capture(current)
                    if current != self.target or plan(self.source,current,allow_device_mismatch=True,allow_firmware_mismatch=self.firmware_approved,mode=self.mode) != self.steps:
                        raise ValueError('Safety backup or approved plan changed')
                    report = execute_bench(self.port,self.source,current,[],journal_path=self.path,confirmation=self.bench_confirmation,allow_device_mismatch=True,allow_firmware_mismatch=self.firmware_approved,progress=self.restore_progress.emit,mode=self.mode)
                else:
                    report = execute_simulated(self.sim, self.source, self.steps, [], target_identity=block_identity(self.target), allow_device_mismatch=True, allow_firmware_mismatch=self.firmware_approved, journal_path=self.path,progress=self.restore_progress.emit,mode='backup')
                self.outcome.emit(report, str(self.path))
                return
            ser = self.sim if self.sim is not None else open_serial(self.port)
            try:
                observed = observed_profile(self.target) if self.target is not None else None
                result = acquire(ser, self.path, 0 if self.sim is not None else 0.05, progress=self.progress.emit, cancelled=self.cancel.is_set, observed=observed)
                verify_file(result, structural_only=True)
            finally:
                if self.sim is None:
                    ser.close()
            self.outcome.emit(result, str(self.path))
        except Exception as exc:
            self.outcome.emit(None, str(exc) + (' | Journal: ' + str(self.path) if self.steps is not None else ''))
from .restore_preview import adaptive_preview as preview
from .metadata import PARAMETERS
from .experimental_parameters import warnings_for, MAP
from decimal import Decimal

class RestoreDialog(QDialog):
    def __init__(self, source, lang, parent=None, *, port='', sim=None, mode=PRODUCTION):
        super().__init__(parent)
        self.source = source
        self.port, self.sim = port, sim
        self.mode = 'backup' if sim is not None else mode
        self.worker = None
        self.processing_capture = False
        self.target = None
        self.approved_steps = None
        self.safety_path = None
        self.firmware_approved = False
        self.directory = Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppDataLocation)) / 'restore-safety'
        self.directory.mkdir(parents=True, exist_ok=True)
        self.source_path = ''
        self.status = QLabel()
        self.lang = lang
        self.setWindowTitle(self.tr2("Palautussuunnitelma","Restore preview"))
        self.resize(850,600)
        layout = QVBoxLayout(self)
        notice = QLabel(mode_notice(self.mode,lang=='fi'))
        notice.setWordWrap(True)
        font = notice.font()
        font.setBold(True)
        notice.setFont(font)
        layout.addWidget(notice)
        self.source_button = QPushButton(self.tr2('Valitse palautettava varmuuskopio (lähde)','Choose backup to restore (source)'))
        self.source_button.clicked.connect(self.select_source)
        layout.addWidget(self.source_button)
        self.source_label = QLabel(self.tr2('Ei valittua lähdettä','No source selected'))
        self.source_label.setWordWrap(True)
        layout.addWidget(self.source_label)
        self.choose = QPushButton(self.tr2("Lue kohdelaitteen nykyiset asetukset","Read current target settings"))
        self.choose.clicked.connect(self.select)
        self.choose.setEnabled(source is not None)
        layout.addWidget(self.choose)
        self.status.setText(self.tr2("Valitse lähde ja lue kohde. Korvaavalle säätimelle suositellaan tehdasasetuksia.",
                                    "Choose source and read target. Factory defaults are recommended for a replacement controller."))
        self.target_label = QLabel(self.tr2('Ei valittua kohdetta','No target selected'))
        self.target_label.setWordWrap(True)
        layout.addWidget(self.target_label)
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.restore_bar = QProgressBar()
        self.restore_bar.setVisible(False)
        layout.addWidget(self.restore_bar)
        self.fields = []
        self.manual_keys = set()
        self.technical = QPushButton(self.tr2('Tekniset tiedot','Technical details'))
        self.technical.setEnabled(False)
        self.technical.clicked.connect(self.show_technical)
        self.technical_text = ''
        layout.addWidget(self.technical)
        self.only_changes = QCheckBox(self.tr2('Näytä vain muuttuvat asetukset','Show changed settings only'))
        self.only_changes.setChecked(True)
        self.only_changes.toggled.connect(self.populate_fields)
        layout.addWidget(self.only_changes)
        self.table = QTableWidget(0,5)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setHorizontalHeaderLabels(self.tr2(
            ["Parametri","Kohde nyt","Palautettava","Yksikkö","Tila"],
            ["Parameter","Target now","Desired","Unit","Status"]))
        self.table.verticalHeader().setVisible(False)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for column in range(1,5):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.ResizeToContents)
        layout.addWidget(self.table, 1)
        self.apply_button = QPushButton((self.tr2('Palauta simulaattoriin','Restore to simulator') if sim is not None else self.tr2('Palauta kohdelaitteeseen','Restore to target controller')))
        self.apply_button.setEnabled(False)
        self.apply_button.clicked.connect(self.apply_restore)
        layout.addWidget(self.apply_button)
        self.close_button = QPushButton(self.tr2("Sulje","Close"))
        self.close_button.clicked.connect(self.reject)
        layout.addWidget(self.close_button)

    def tr2(self,fi,en):
        return fi if self.lang == "fi" else en

    def select_source(self):
        path,_ = QFileDialog.getOpenFileName(self,self.source_button.text(),"","JSON (*.json)")
        if path:
            self.open_source(path)

    def open_source(self,path):
        from .backup import verify_file
        self.source = None
        self.target = None
        self.approved_steps = None
        self.firmware_approved = False
        self.apply_button.setEnabled(False)
        self.source_path = ""
        self.choose.setEnabled(False)
        self.clear_preview()
        self.status.setToolTip("")
        self.target_label.setText(self.tr2("Ei valittua kohdetta","No target selected"))
        self.source_label.setText(self.tr2("Ei valittua lähdettä","No source selected"))
        try:
            source = load(path)
            verify_file(source, structural_only=True)
        except (OSError,ValueError,KeyError,TypeError,AttributeError,IndexError) as exc:
            self.status.setText(self.tr2("Lähde hylätty: ","Source rejected: ")+str(exc))
            return False
        self.source,self.source_path = source,str(path)
        self.source_label.setText(self.tr2("Lähde: ","Source: ")+self.source_path)
        self.source_label.setToolTip(self.source_path)
        self.choose.setEnabled(True)
        self.status.setText(self.tr2("Lue kohdelaitteen nykyiset asetukset.","Read current target settings."))
        return True

    def select(self):
        if self.worker is not None or self.processing_capture or self.source is None:
            return
        self.apply_button.setEnabled(False)
        self.approved_steps = None
        self.clear_preview()
        path = self.directory / (uuid4().hex + "-before.json")
        previous = self.target
        self.target = None
        self.start_worker(RestoreWorker(self.port,self.sim,path,target=previous,parent=self,mode=self.mode), self.capture_done)

    def start_worker(self, worker, callback):
        self.worker = worker
        self.refresh_actions()
        self.restore_bar.setVisible(worker.steps is not None)
        if worker.steps is not None:
            self.show_restore_progress('check',0,len(worker.steps),0)
        worker.outcome.connect(callback)
        worker.progress.connect(self.show_progress)
        worker.restore_progress.connect(self.show_restore_progress)
        worker.finished.connect(self.worker_done)
        worker.start()

    def show_progress(self, count, total):
        self.status.setText(f"{count}/{total}")

    def show_restore_progress(self, phase, step, total, pid):
        labels = {
            'check': self.tr2('Tarkistetaan kohde ja hyväksytty suunnitelma','Checking target and approved plan'),
            'check_step': self.tr2('Tarkistetaan lähtötila','Checking initial state'),
            'write': self.tr2('Kirjoitetaan asetukset','Writing settings'),
            'settle': self.tr2('Odotetaan säätimen päivitystä','Waiting for controller update'),
            'readback': self.tr2('Luetaan asetukset takaisin','Reading settings back'),
            'stabilize': self.tr2('Odotetaan säätökäyrän vakautumista','Waiting for curve stabilization'),
            'verified': self.tr2('Kirjoitus varmennettu','Write verified'),
            'not_applied': self.tr2('Asetus ei muuttunut; jatketaan riippumattomiin asetuksiin','Setting unchanged; continuing with independent settings'),
            'final_check': self.tr2('Tarkistetaan lopputila','Checking final state'),
            'complete': self.tr2('Lopputila varmennettu','Final state verified'),
        }
        count = step if phase in ('verified','not_applied','final_check','complete') else max(0,step-1)
        self.restore_bar.setRange(0,total or 1)
        self.restore_bar.setValue(count if total else int(phase == 'complete'))
        detail = f" ({step}/{total}, ID {pid})" if pid else ""
        self.status.setText(labels[phase]+detail+'\n'+self.tr2(
            'Palautus käynnissä. Älä irrota kaapelia tai katkaise virtaa.',
            'Restore in progress. Do not disconnect the cable or power.'))

    def worker_done(self):
        self.worker.deleteLater()
        self.worker = None
        self.refresh_actions()

    def refresh_actions(self):
        idle = self.worker is None and not self.processing_capture
        self.source_button.setEnabled(idle)
        self.choose.setEnabled(idle and self.source is not None)
        self.apply_button.setEnabled(idle and bool(self.approved_steps) and self.target is not None)
        self.close_button.setEnabled(idle)

    def capture_done(self, result, detail):
        # QMessageBox runs a nested Qt event loop. finished can arrive
        # while the user is still answering the compatibility questions.
        self.processing_capture = True
        self.approved_steps = None
        self.refresh_actions()
        try:
            if result is None:
                self.target = None
                self.status.setText(self.tr2("Luku epäonnistui; seuraava luku tekee täyden kartoituksen: ","Read failed; the next read performs full discovery: ")+detail)
                return
            self.target = result
            self.safety_path = detail
            if self.open_target(detail):
                report = preview(self.source,result,mode=self.mode)
                if report["status"] == "preview_only" and report["steps"]:
                    self.approved_steps = plan(self.source,result,allow_device_mismatch=True,allow_firmware_mismatch=self.firmware_approved,mode=self.mode)
        except (OSError,ValueError,KeyError,TypeError,AttributeError,IndexError) as exc:
            self.approved_steps = None
            self.status.setText(self.tr2("Suunnitelma hylätty: ","Preview rejected: ")+str(exc))
        finally:
            self.processing_capture = False
            self.refresh_actions()

    def apply_restore(self):
        if self.worker is not None or self.processing_capture or not self.approved_steps or self.target is None:
            return
        confirmation = None
        if self.sim is None:
            identity = block_identity(self.target)
            target_info = f'EH-203 {identity[8]//100}.{identity[8]%100:02d} | {identity.hex()} | {self.port}\n\n'
            required = 'APPLY' if self.mode==PRODUCTION else 'BENCH'
            confirmation, ok = QInputDialog.getText(self,self.windowTitle(),target_info+self.tr2(
                'Palautus voi muuttaa useita asetuksia ja lähtöjen toimintaa. Varmista turvallinen käyttötila ja irrota kuormat ennen palautusta. Tarkista LCD, anturit ja toiminta ennen käyttöönottoa. Vahvista kirjoittamalla ',
                'Restore can change multiple settings and outputs. Ensure a safe state and disconnect loads before restoration. Check LCD, sensors and operation before commissioning. Type to confirm: ')+required)
            if not ok or confirmation != required:
                return
        elif QMessageBox.question(self,self.windowTitle(),self.tr2("Palautetaanko asetukset simulaattoriin?","Restore settings to simulator?"),QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)!=QMessageBox.StandardButton.Yes:
            return
        steps,self.approved_steps = self.approved_steps,None
        worker = RestoreWorker(self.port,self.sim,self.directory/(uuid4().hex+"-journal.json"),self.source,self.target,steps,self)
        worker.mode = self.mode
        worker.safety_path = self.safety_path
        worker.bench_confirmation = confirmation
        worker.firmware_approved = self.firmware_approved
        self.start_worker(worker,self.restore_done)

    def restore_done(self, result, detail):
        worker = self.worker
        self.restore_bar.setVisible(False)
        self.status.setText((self.tr2("Palautus varmennettu takaisinluvulla: ","Restore verified by readback: ") if result else self.tr2("Palautus keskeytyi; tarkista nykytila: ","Restore interrupted; inspect current state: "))+detail)
        if result and self.sim is None:
            self.status.setText(self.status.text()+'\n'+self.tr2('Pysyvyyttä uudelleenkäynnistyksen jälkeen ei ole varmennettu.','Persistence after restart has not been verified.'))
        if isinstance(result,dict):
            self.show_result(result,detail)
        else:
            self.target = None
            self.clear_preview()
        if result is None or (isinstance(result,dict) and result.get('not_applied_ids')):
            show_incident(self, 'restore', self.status.text(), snapshot=self.target,
                          source=self.source, journal_path=getattr(worker, 'path', None),
                          simulated=self.sim is not None, fi=self.lang=='fi')

    def manual_hint(self,key):
        meta = PARAMETERS[key]
        path = meta.get('menu_path',{}).get(self.lang)
        label = meta.get('lcd_label',{}).get(self.lang)
        parts = list(path or [])
        if label and label not in parts:
            parts.append(label)
        return ' → '.join(parts) or self.tr2(
            'Tarkista säätimen käyttöohje ja LCD-valikot.',
            'Consult the controller manual and LCD menus.')

    def dependency_text(self,report):
        labels = {
            'schedules': self.tr2('Aikaohjelmat: tarkista säätimen kello-ohjelmat.',
                                  'Schedules: check the controller clock programs.'),
            'digital_inputs': self.tr2('Digitaalitulot: tarkista erikoishuollon asetukset.',
                                       'Digital inputs: check special maintenance settings.'),
            'measurement_routing': self.tr2(
                'Mittausreititys: tarkista anturikytkennät ja Starttitoiminta.',
                'Measurement routing: check sensor wiring and startup function.'),
        }
        return '\n'.join(labels.get(key,key) for key in report.get('unresolved',[]))

    def show_result(self,report,detail):
        self.clear_preview()
        self.fields = report['fields']
        self.manual_keys = {key for key,a,b,_ in self.fields if a!=b}
        heading = (self.tr2('Palautus varmennettu tunnetuille asetuksille.',
                            'Restore verified for known settings.') if report['complete']
                   else self.tr2('Palautus osittain onnistunut. Tarkista jäljellä olevat asetukset.',
                                 'Partial restore. Check remaining settings.'))
        status = heading+'\n'+self.tr2('Tavoitetta vastaavat asetukset: ',
                   'Settings matching target: ')+f"{len(self.fields)-report['remaining']}/{len(self.fields)}"
        status += '\n'+self.tr2('Käsin tarkistettavat asetukset: ',
                                'Settings requiring manual review: ')+str(report['remaining'])
        dependencies = self.dependency_text(report)
        if dependencies:
            status += '\n'+dependencies
        if self.sim is None:
            status += '\n'+self.tr2('Pysyvyyttä uudelleenkäynnistyksen jälkeen ei ole varmennettu.',
                                     'Persistence after restart has not been verified.')
        self.status.setText(status+'\n'+self.tr2('Journal: ','Journal: ')+detail)
        self.status.setToolTip(detail)
        self.technical_text = self.tr2('Poikkeavat raakalohkot (myös tuntemattomat tavut): ',
             'Different raw blocks (including unknown bytes): ')+str(report['raw_differences'])
        self.technical_text += '\n'+self.tr2('Kirjoitettu mutta muuttumaton ID: ',
             'Acknowledged but unchanged IDs: ')+str(report.get('not_applied_ids',[]))
        self.technical_text += '\n'+self.coverage_text(report['excluded_ids'])
        self.technical_text += '\n'+self.tr2('Tarkista säätimen LCD-valikot ennen käyttöönottoa.',
             'Check controller LCD menus before commissioning.')
        self.technical.setEnabled(True)
        self.populate_fields()

    def reject(self):
        if self.worker is None and not self.processing_capture:
            super().reject()

    def closeEvent(self,event):
        if self.worker is not None or self.processing_capture:
            event.ignore()
        else:
            super().closeEvent(event)

    def open_target(self,path):
        self.firmware_approved = False
        self.clear_preview()
        self.status.setToolTip('')
        self.target_label.setText(self.tr2('Turvavarmuuskopio: ','Safety backup: ')+str(path))
        self.target_label.setToolTip(str(path))
        if self.source is None:
            return False
        try:
            report = preview(self.source,load(path),mode=self.mode)
        except (OSError,ValueError,KeyError,TypeError,AttributeError,IndexError) as exc:
            self.status.setText(self.tr2("Suunnitelma hylätty: ","Preview rejected: ")+str(exc))
            return False
        firmware = lambda n: f"{n//100}.{n%100:02d}"
        identity = firmware(report["source_firmware"])+" → "+firmware(report["target_firmware"])
        if not report["compatible"]:
            warning = self.tr2(
                "Lohkorakenne ei vastaa palautusmoottorin tukemaa profiilia. Kirjoituksia ei sallita. Jatketaanko yhteensopivuusanalyysiin?",
                "The block layout does not match the restore engine's supported profile. Writes are not allowed. Continue to compatibility assessment?")
            if QMessageBox.warning(self,self.windowTitle(),identity+"\n"+warning,
                QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No)!=QMessageBox.StandardButton.Yes:
                self.status.setText(self.tr2("Peruutettu","Cancelled"))
                return False
        if report['compatible'] and report['experimental']:
            warning = self.tr2(
                'Rakenteet vastaavat samaa protokollaprofiilia. Firmwarea ei ole kattavasti testattu; toiminta voi olla epävakaata. Palautus vain eristetyllä kohdelaitteella. Jatketaanko suunnitteluun?',
                'Structures match a common protocol profile. Firmware has not been fully tested; operation may be unstable. Restore only on an isolated target controller. Continue preview?')
            if QMessageBox.warning(self,self.windowTitle(),identity+"\n"+warning,
                QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No)!=QMessageBox.StandardButton.Yes:
                self.status.setText(self.tr2('Peruutettu','Cancelled'))
                return False
            self.firmware_approved = True
        if report["device_mismatch"] and report["compatible"]:
            if QMessageBox.question(self,self.windowTitle(),self.tr2(
                "Eri säädin. Jatketaanko suunnitteluun?","Different controller. Continue preview?"),
                QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No)!=QMessageBox.StandardButton.Yes:
                self.status.setText(self.tr2("Peruutettu","Cancelled"))
                return False
        self.status.setText(identity+" · "+self.tr2("Vain suunnittelu","Preview only")+"\n"+
            (self.tr2("Lohkorakenne ei ole tuettu; kaikki kirjoitukset estetty.","Unsupported block layout; all writes blocked.") if not report["compatible"] else
            self.tr2("Suunnitellut kirjoitusoperaatiot: ","Planned write operations: ")+str(len(report["steps"]))+"\n"+
            self.tr2("Havaitut ID:t palautusmoottorin ulkopuolella: ","Observed IDs outside restore engine: ")+str(sum(r['status']=='accepted' and int(k) in report['excluded_ids'] for k,r in (self.target or {}).get('records',{}).items()))))
        self.technical_text = self.tr2('Protokollaprofiili: ','Protocol profile: ')+report['profile']+'\n'+self.tr2("Suunnitellut kirjoitus-ID:t: ","Planned write IDs: ")+str(report["steps"])+"\n"+self.coverage_text(report["excluded_ids"])
        if 'projected' in report:
            projected = {key:a for key,a,b,_ in report['projected']['fields']}
            changes = [(key,Decimal(a),Decimal(projected[key]))
                       for key,a,b,_ in report['fields']
                       if key in MAP and key in projected and Decimal(a)!=Decimal(projected[key])]
            warnings = warnings_for(changes,fi=self.lang=='fi')
            if warnings:
                self.technical_text += '\n'+self.tr2('Asetusvaroitukset:','Setting warnings:')+'\n'+'\n'.join(warnings)
                self.status.setText(self.status.text()+'\n'+self.tr2(
                    'Asetusvaroituksia: tarkista tekniset tiedot.',
                    'Setting warnings: check technical details.'))
        self.technical.setEnabled(True)
        if report["status"] == "blocked":
            self.status.setText(identity+"\n"+self.tr2("Palautus estetty – ei hyväksyttyä kirjoitussuunnitelmaa: ","Restore blocked – no approved write plan: ")+report["reason"])
        elif report["status"] == "manual_only":
            self.status.setText(identity+"\n"+self.tr2(
                "Ei turvallisesti suunniteltavia kirjoituksia. Tarkista erot säätimen LCD-valikoista.",
                "No safely plannable writes. Check differences in controller LCD menus."))
        elif report["status"] == "no_changes":
            self.status.setText(identity+"\n"+self.tr2("Palautusmoottorin lohkot ovat samat. Ei kirjoitustarvetta; tämä ei takaa koko konfiguraation yhtäläisyyttä.","Restore engine blocks match. No writes needed; this does not prove complete configuration equality."))
        self.fields = report["fields"]
        if 'projected' in report:
            projected = report['projected']
            self.manual_keys = {key for key,a,b,_ in projected['fields'] if a!=b}
            self.status.setText(self.status.text()+'\n'+self.tr2(
                'Arvio: käsin tarkistettavia asetuksia: ',
                'Estimated settings requiring manual review: ')+str(projected['remaining']))
            dependencies = self.dependency_text(projected)
            if dependencies:
                self.status.setText(self.status.text()+'\n'+dependencies)
        if report["compatible"]:
            count = sum(before != after for _,before,after,_ in self.fields)
            self.status.setText(self.status.text()+"\n"+self.tr2("Tunnettujen asetusten erot: ","Known setting differences: ")+str(count))
        self.populate_fields()
        return True

    def coverage_text(self,excluded_ids):
        records=(self.target or {}).get('records',{})
        accepted={int(k) for k,r in records.items() if r['status']=='accepted'}
        rejected={int(k) for k,r in records.items() if r['status']=='rejected'}
        excluded=set(excluded_ids)
        return '\n'.join((
            self.tr2('Havaitut ID:t: ','Observed IDs: ')+str(len(accepted)),
            self.tr2('Palautusmoottorin kattamat ID:t: ','IDs covered by restore engine: ')+str(len(accepted-excluded)),
            self.tr2('Muut havaitut ID:t: ','Other observed IDs: ')+str(sorted(accepted & excluded)),
            self.tr2('Hylätyt ID:t: ','Rejected IDs: ')+str(len(rejected)),
            self.tr2('Ei kysytty: ','Not queried: ')+str(256-len(records))))

    def clear_preview(self):
        self.fields = []
        self.manual_keys = set()
        self.technical_text = ""
        self.technical.setEnabled(False)
        self.table.setRowCount(0)

    def show_technical(self):
        QMessageBox.information(self,self.technical.text(),self.technical_text)

    def populate_fields(self, *_):
        fields = [field for field in self.fields if not self.only_changes.isChecked() or field[1] != field[2]]
        self.table.setRowCount(len(fields))
        for row,(key,before,after,unit) in enumerate(fields):
            for col,value in enumerate((PARAMETERS[key]["label"].get(self.lang) or key,before,after,unit,
                self.tr2("Tarkista käsin","Manual review") if key in self.manual_keys else
                self.tr2("Muutos","Change") if before!=after else self.tr2("Sama","Same"))):
                item = QTableWidgetItem(str(value))
                if col==0 or key in self.manual_keys:
                    item.setToolTip((PARAMETERS[key]['label'].get(self.lang) or key)+'\n'+self.manual_hint(key))
                self.table.setItem(row,col,item)
        return True
