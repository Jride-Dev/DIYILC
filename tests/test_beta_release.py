"""Beta contracts: user-data preservation and explicitly selected offline exports."""
import json,sys,zipfile
from pathlib import Path
import pytest
from diyilc import VERSION,PEP440_VERSION,release_info,user_data
from diyilc.support import export_diagnostics,export_feedback

@pytest.fixture
def profile(tmp_path,monkeypatch):
 monkeypatch.setenv('APPDATA',str(tmp_path/'roaming'));monkeypatch.setenv('LOCALAPPDATA',str(tmp_path/'local'));return tmp_path

def test_single_authoritative_version():
 import tomllib
 config=tomllib.loads((Path(__file__).parents[1]/'pyproject.toml').read_text())
 assert config['tool']['setuptools']['dynamic']['version']['attr']=='diyilc.PEP440_VERSION'
 assert 'version' not in config['project'];assert release_info.version_fields()['version']==VERSION
 assert PEP440_VERSION==VERSION.replace('-beta.','b')

@pytest.mark.parametrize('old,new',[('0.9.0-alpha.1','0.9.0-beta.1'),('0.9.0-beta.1','0.9.0-beta.2'),('0.9.0-beta.99','0.9.0-rc.1'),('0.9.0-rc.1','0.9.0'),('0.9.0','0.9.1-alpha.1')])
def test_downgrade_order(monkeypatch,old,new):
 monkeypatch.setattr(release_info,'VERSION',old);a=release_info.version_fields()['release_order'];monkeypatch.setattr(release_info,'VERSION',new);assert a<release_info.version_fields()['release_order']

def test_preferences_preserve_unknown_fields_and_bom(profile):
 folder=user_data.config_dir();folder.mkdir(parents=True);path=folder/'preferences.json';path.write_text('\ufeff'+json.dumps({'custom_library':'user path'}),encoding='utf-8')
 user_data.set_preference('welcome_dismissed',True);assert user_data.preferences()=={'custom_library':'user path','welcome_dismissed':True}

def test_oversized_updated_preferences_preserve_original(profile):
 path=user_data.config_dir()/'preferences.json';path.parent.mkdir(parents=True);original=json.dumps({'data':'x'*63980});path.write_text(original)
 with pytest.raises(ValueError):user_data.set_preference('welcome_dismissed',True)
 assert path.read_text()==original

def test_feedback_rejects_disguised_svg_screenshot(profile):
 from PySide6.QtWidgets import QApplication
 app=QApplication.instance() or QApplication([])
 image=profile/'fake.png';image.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="20" height="20"/>')
 with pytest.raises(ValueError):export_feedback(profile/'invalid.zip',dict(summary='a',steps='b',expected='c',actual='d'),screenshot=image)

@pytest.mark.parametrize('value',['invalid','[]','x'*65000])
def test_bad_settings_never_overwritten(profile,value):
 path=user_data.config_dir()/'preferences.json';path.parent.mkdir(parents=True);path.write_text(value)
 with pytest.raises(ValueError):user_data.set_preference('welcome_dismissed',True)
 assert path.read_text()==value

def test_project_cannot_be_saved_in_runtime_or_program_files(profile,monkeypatch):
 from diyilc.model import Project,save
 root=profile/'Program Files';root.mkdir();monkeypatch.setenv('ProgramFiles',str(root))
 with pytest.raises(ValueError):save(Project(),root/'project.diyilc')
 monkeypatch.setattr(sys,'frozen',True,raising=False);monkeypatch.setattr(sys,'executable',str(profile/'portable/DIYILC.exe'))
 with pytest.raises(ValueError):save(Project(),profile/'portable/project.diyilc')
 save(Project(),profile/'project with spaces.diyilc');assert (profile/'project with spaces.diyilc').exists()

def test_diagnostics_only_explicit_logs_and_no_projects(profile):
 folder=user_data.log_dir();folder.mkdir(parents=True);(folder/'application.log').write_text('test diagnostic');(folder/'private.diyilc').write_text('private project')
 destination=profile/'diagnostics.zip';export_diagnostics(destination,['application.log'])
 with zipfile.ZipFile(destination) as archive:assert set(archive.namelist())=={'system.json','logs/application.log'};assert json.loads(archive.read('system.json'))['application_version']==VERSION

@pytest.mark.parametrize('name',['../private.log','private.diyilc','folder/fatal.log'])
def test_diagnostics_rejects_unselected_content(profile,name):
 with pytest.raises(ValueError):export_diagnostics(profile/'bad.zip',[name])
 assert not (profile/'bad.zip').exists()

def test_feedback_is_offline_explicit_package(profile):
 destination=profile/'feedback.zip';export_feedback(destination,dict(summary='Title',steps='Steps',expected='Expected',actual='Actual'))
 with zipfile.ZipFile(destination) as archive:assert archive.namelist()==['feedback.json']
 with pytest.raises(ValueError):export_feedback(profile/'empty.zip',{})

def test_installer_user_data_and_association_contract():
 source=(Path(__file__).parents[1]/'installer/DIYILC.iss').read_text()
 assert '[UninstallDelete]' not in source;assert 'PrivilegesRequired=admin' in source
 assert 'DIYILC.Beta.Project' in source and '""%1""' in source
 assert 'InstalledOrder > {#ReleaseOrder}' in source
 assert 'function PrepareToInstall' in source and 'ewWaitUntilTerminated' in source
 assert 'Removing previous installer-managed program files' in source
 assert '[InstallDelete]' not in source

def test_real_qt_feedback_welcome_and_about(profile,monkeypatch):
 from PySide6.QtWidgets import QApplication,QFileDialog,QPushButton,QTextBrowser
 from PySide6.QtCore import Qt,QTimer
 from PySide6.QtTest import QTest
 from diyilc.beta_ui import Feedback,welcome,about
 from diyilc.desktop import Window
 app=QApplication.instance() or QApplication([]);w=Window();w.show();app.processEvents();errors=[]
 try:
  monkeypatch.setattr(QFileDialog,'getSaveFileName',lambda *a,**k:(str(profile/'gui-feedback.zip'),'ZIP'))
  dialog=Feedback(w);dialog.show();app.processEvents()
  for field in dialog.fields.values():QTest.mouseClick(field,Qt.MouseButton.LeftButton);QTest.keyClicks(field,'User-entered reproduction')
  QTest.mouseClick(dialog.findChild(QPushButton,'feedback.save'),Qt.MouseButton.LeftButton);assert (profile/'gui-feedback.zip').is_file()
  def close_welcome():
   modal=QApplication.activeModalWidget();button=next(b for b in modal.findChildren(QPushButton) if b.text()=='Continue');QTest.mouseClick(button,Qt.MouseButton.LeftButton)
  QTimer.singleShot(0,close_welcome);welcome(w);assert user_data.preferences()['welcome_dismissed']
  def inspect_about():
   modal=QApplication.activeModalWidget()
   if VERSION not in modal.findChild(QTextBrowser).toPlainText():errors.append('Wrong About version')
   modal.accept()
  QTimer.singleShot(0,inspect_about);about(w);assert not errors
 finally:w.clean=w.project.model_dump_json();w.close();app.processEvents()
