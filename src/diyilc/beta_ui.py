"""Local beta help, welcome and user-directed support tools."""
import json,sys
from pathlib import Path
from PySide6.QtCore import Qt,QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QFormLayout,QHBoxLayout,QLabel,QPushButton,QTextBrowser,QLineEdit,QPlainTextEdit,QCheckBox,QFileDialog,QMessageBox)
from .release_info import build_info
from .user_data import log_dir,preferences,set_preference
from .support import export_diagnostics,export_feedback

def document_path(name):
    if name not in ('README.md','QUICK_START.md','KNOWN_LIMITATIONS.md','INSTALLATION.md','REPORTING_BUGS.md','RELEASE_NOTES.md','UNINSTALLATION.md'):raise ValueError('Unknown help document')
    if getattr(sys,'frozen',False):return Path(sys._MEIPASS)/'docs/beta'/name
    return Path(__file__).resolve().parents[2]/'docs/beta'/name
def show_document(parent,name):
    dialog=QDialog(parent);dialog.setWindowTitle('DIYILC — '+name);dialog.resize(760,650);layout=QVBoxLayout(dialog);browser=QTextBrowser();browser.setOpenExternalLinks(False);browser.setMarkdown(document_path(name).read_text(encoding='utf-8'));layout.addWidget(browser);dialog.exec()
def about(parent):
    dialog=QDialog(parent);dialog.setWindowTitle('About DIYILC');dialog.setObjectName('beta.about');layout=QVBoxLayout(dialog);text=QTextBrowser();text.setPlainText(json.dumps(build_info(),indent=2));layout.addWidget(text);layout.addWidget(QLabel('Beta: raster reconstruction is experimental. No simulation, PCB fabrication or amplifier safety certification.'));dialog.resize(700,430);dialog.exec()
def open_logs():
    folder=log_dir();folder.mkdir(parents=True,exist_ok=True);QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))
def diagnostics(parent):
    dialog=QDialog(parent);dialog.setObjectName('beta.diagnostics');dialog.setWindowTitle('Export diagnostics');layout=QVBoxLayout(dialog);layout.addWidget(QLabel('Select logs to include. Stack traces can contain local file paths. Project contents are not attached. Nothing is uploaded.',wordWrap=True));checks=[]
    for path in sorted(log_dir().glob('*')):
        if path.is_file() and (path.name.endswith('.log') or path.name.startswith('application.log.')):
            check=QCheckBox(path.name);check.setChecked(path.name=='application.log');layout.addWidget(check);checks.append(check)
    status=QLabel();layout.addWidget(status);button=QPushButton('Save diagnostics ZIP');button.setObjectName('beta.diagnostics.save');layout.addWidget(button)
    def save():
        filename,_=QFileDialog.getSaveFileName(dialog,'Save diagnostics','DIYILC-diagnostics.zip','ZIP (*.zip)')
        if filename:
            try:export_diagnostics(filename,[c.text() for c in checks if c.isChecked()]);dialog.accept()
            except (ValueError,OSError) as exc:status.setText(str(exc))
    button.clicked.connect(save);dialog.exec()
class Feedback(QDialog):
    def __init__(self,parent=None):
        super().__init__(parent);self.setObjectName('beta.feedback');self.setWindowTitle('Report a problem — offline');self.resize(700,650);layout=QVBoxLayout(self);layout.addWidget(QLabel('Save a package to share yourself. Nothing is uploaded. Optional attachments can contain local paths or personal information.',wordWrap=True));form=QFormLayout();layout.addLayout(form);self.fields={}
        for key,label in [('summary','Issue summary'),('steps','Steps to reproduce'),('expected','Expected behavior'),('actual','Actual behavior')]:
            field=QLineEdit() if key=='summary' else QPlainTextEdit();field.setObjectName('feedback.'+key);self.fields[key]=field;form.addRow(label,field)
        form.addRow('Version',QLabel(build_info()['application_version']));self.attachments={}
        for key,title,filter in [('screenshot','Optional screenshot','Images (*.png *.jpg *.jpeg)'),('diagnostics','Optional diagnostics archive','ZIP (*.zip)')]:
            row=QHBoxLayout();field=QLineEdit();field.setReadOnly(True);button=QPushButton('Choose');button.clicked.connect(lambda checked=False,k=key,f=field,t=title,fil=filter:self.choose(k,f,t,fil));row.addWidget(field);row.addWidget(button);form.addRow(title,row)
        self.status=QLabel();layout.addWidget(self.status);save=QPushButton('Save feedback package');save.setObjectName('feedback.save');save.clicked.connect(self.save);layout.addWidget(save)
    def choose(self,key,field,title,filter):
        filename,_=QFileDialog.getOpenFileName(self,title,'',filter)
        if filename:self.attachments[key]=filename;field.setText(filename)
    def save(self):
        fields={key:(field.text() if isinstance(field,QLineEdit) else field.toPlainText()) for key,field in self.fields.items()}
        if any(not v.strip() for v in fields.values()):self.status.setText('Complete all four fields first');return
        filename,_=QFileDialog.getSaveFileName(self,'Save feedback package','DIYILC-feedback.zip','ZIP (*.zip)')
        if filename:
            try:export_feedback(filename,fields,**self.attachments);self.accept()
            except (ValueError,OSError) as exc:self.status.setText(str(exc))
def welcome(window):
    try:
        if preferences().get('welcome_dismissed',False):return
    except (ValueError,OSError):pass
    dialog=QDialog(window);dialog.setObjectName('beta.welcome');dialog.setWindowTitle('Welcome to DIYILC Beta');layout=QVBoxLayout(dialog);layout.addWidget(QLabel('Offline instrument electronics layout. Recognition proposals require review.'))
    from .model import Project,load
    from importlib.resources import files
    for title,callback in [('New Project',lambda:window.replace(Project())),('Open Project',window.open),('Open Example',lambda:window.replace(load(Path(str(files('diyilc')/'assets/schematics/C_primary_booster.diyilc'))))),('Quick Start Guide',lambda:show_document(dialog,'QUICK_START.md')),('Known Limitations',lambda:show_document(dialog,'KNOWN_LIMITATIONS.md'))]:
        button=QPushButton(title);button.setObjectName('welcome.'+title.split()[0].lower());layout.addWidget(button)
        def activate(checked=False,cb=callback,t=title):
            cb()
            if t in ('New Project','Open Project','Open Example'):dialog.accept()
        button.clicked.connect(activate)
    remember=QCheckBox('Do not show this welcome again');remember.setChecked(True);layout.addWidget(remember);close=QPushButton('Continue');close.clicked.connect(dialog.accept);layout.addWidget(close);dialog.exec()
    if remember.isChecked():
        try:set_preference('welcome_dismissed',True)
        except (ValueError,OSError):pass
