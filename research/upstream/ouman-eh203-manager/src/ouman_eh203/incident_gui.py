"""Non-blocking local incident dialog shared by the write workflows."""
from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QApplication, QDialog, QFileDialog, QHBoxLayout,
                               QLabel, QPlainTextEdit, QPushButton, QVBoxLayout)
from pathlib import Path

from .incident_report import ISSUES_URL, incident_report, read_local


def show_incident(parent, operation, detail, *, snapshot=None, source=None,
                  journal_path=None, safety_path=None, simulated=False, fi=False):
    def t(en, su):
        return su if fi else en

    dialog = QDialog(parent)
    dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
    dialog.setWindowTitle(t('Report a compatibility incident', 'Raportoi yhteensopivuusongelma'))
    dialog.resize(720, 570)
    layout = QVBoxLayout(dialog)
    notice = QLabel(t(
        'The operation did not complete as expected. Check the actual controller state and journal before another write. You can help by reporting the incident on GitHub.',
        'Toiminto ei onnistunut odotetusti. Tarkista säätimen todellinen tila ja journali ennen uutta kirjoitusta. Voit auttaa raportoimalla ongelman GitHubissa.'))
    notice.setWordWrap(True)
    layout.addWidget(notice)
    layout.addWidget(QLabel(t('Local details (not copied automatically):',
                              'Paikalliset tiedot (ei kopioida automaattisesti):')))
    local = QPlainTextEdit(str(detail))
    local.setReadOnly(True)
    local.setMaximumHeight(100)
    layout.addWidget(local)
    layout.addWidget(QLabel(t('Review and edit the shareable report:',
                              'Tarkista ja muokkaa jaettavaa raporttia:')))
    report = QPlainTextEdit(incident_report(
        operation, snapshot, source=source, journal=read_local(journal_path),
        safety=read_local(safety_path), simulated=simulated, fi=fi))
    report.setObjectName('incidentReport')
    layout.addWidget(report, 1)
    privacy = QLabel(t('Nothing is uploaded automatically. GitHub issues are public.',
                       'Mitään ei lähetetä automaattisesti. GitHubin ilmoitukset ovat julkisia.'))
    privacy.setWordWrap(True)
    layout.addWidget(privacy)
    row = QHBoxLayout()
    copy = QPushButton(t('Copy report', 'Kopioi raportti'))
    copy.clicked.connect(lambda: QApplication.clipboard().setText(report.toPlainText()))
    row.addWidget(copy)
    save = QPushButton(t('Save report', 'Tallenna raportti'))
    status = QLabel()
    status.setWordWrap(True)
    def save_report():
        path, _ = QFileDialog.getSaveFileName(dialog, t('Save report', 'Tallenna raportti'),
                                               'eh203-incident.txt', 'Text (*.txt);;Markdown (*.md)')
        if path:
            try:
                Path(path).write_text(report.toPlainText(), encoding='utf-8')
                status.setText(t('Report saved.', 'Raportti tallennettu.'))
            except OSError:
                status.setText(t('Could not save report.', 'Raportin tallennus epäonnistui.'))
    save.clicked.connect(save_report)
    row.addWidget(save)
    github = QPushButton(t('Open GitHub Issues', 'Avaa GitHub Issues'))
    def open_issues():
        if not QDesktopServices.openUrl(QUrl(ISSUES_URL)):
            status.setText(ISSUES_URL)
    github.clicked.connect(open_issues)
    row.addWidget(github)
    close = QPushButton(t('Close', 'Sulje'))
    close.clicked.connect(dialog.reject)
    close.setAutoDefault(False)
    row.addWidget(close)
    layout.addLayout(row)
    layout.addWidget(status)
    # No nested event loop: the worker's finished signal may still be pending.
    dialog.open()
    return dialog
