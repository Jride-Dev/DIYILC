"""Self-contained installed/portable acceptance: no checkout or Python environment."""
import json,time,traceback,tempfile,zipfile,os
from pathlib import Path
from importlib.resources import files
from PySide6.QtWidgets import QApplication,QFileDialog,QPushButton,QDialog,QToolButton
from PySide6.QtCore import Qt,QTimer
from PySide6.QtTest import QTest
from .release_info import build_info

def support_exercise(w,folder):
    from . import beta_ui
    errors=[];diagnostics=folder/'diagnostics.zip';feedback=folder/'feedback.zip';original=QFileDialog.getSaveFileName
    previous_local=os.environ.get('LOCALAPPDATA');os.environ['LOCALAPPDATA']=str(folder/'support-profile')
    from .user_data import log_dir
    log_dir().mkdir(parents=True,exist_ok=True);(log_dir()/'application.log').write_text('Installer QA diagnostic fixture; no user project contents.\n')
    def export():
        try:
            modal=QApplication.activeModalWidget();assert modal.objectName()=='beta.diagnostics'
            QTest.mouseClick(modal.findChild(QPushButton,'beta.diagnostics.save'),Qt.MouseButton.LeftButton)
        except Exception:errors.append(traceback.format_exc());QApplication.activeModalWidget().reject()
    try:
        QFileDialog.getSaveFileName=lambda *a,**k:(str(diagnostics),'ZIP');QTimer.singleShot(0,export);beta_ui.diagnostics(w);assert not errors,errors
        dialog=beta_ui.Feedback(w);dialog.show();QApplication.processEvents()
        for key,field in dialog.fields.items():QTest.mouseClick(field,Qt.MouseButton.LeftButton);QTest.keyClicks(field,'Installer QA '+key)
        QFileDialog.getSaveFileName=lambda *a,**k:(str(feedback),'ZIP');QTest.mouseClick(dialog.findChild(QPushButton,'feedback.save'),Qt.MouseButton.LeftButton);assert dialog.result()==QDialog.DialogCode.Accepted,dialog.status.text()
    finally:
        QFileDialog.getSaveFileName=original
        if previous_local is None:os.environ.pop('LOCALAPPDATA',None)
        else:os.environ['LOCALAPPDATA']=previous_local
    for path in (diagnostics,feedback):
        with zipfile.ZipFile(path) as archive:assert not any(n.endswith('.diyilc') for n in archive.namelist())
    return {'diagnostics_zip':str(diagnostics),'feedback_zip':str(feedback),'real_qt_controls':True,'no_project_attachment':True,'no_upload':True}

def run(w,output):
    output=Path(output);output.parent.mkdir(parents=True,exist_ok=True);started=time.monotonic();results=[]
    try:
        info=build_info();assert info['build_version_matches']
        assert all(v!='unavailable' for v in info['dependencies'].values()),info
        from .beta_ui import document_path
        for name in ('README.md','INSTALLATION.md','QUICK_START.md','KNOWN_LIMITATIONS.md','REPORTING_BUGS.md','RELEASE_NOTES.md','UNINSTALLATION.md'):assert document_path(name).is_file()
        asset_root=Path(str(files('diyilc')/'assets/production'));verified={}
        import hashlib
        for registry in ('registry.json','phase82_registry.json','phase83_registry.json','phase84_registry.json'):
            for asset in json.loads((asset_root/registry).read_text())['assets']:
                path=asset_root/asset['file'];assert path.is_file()
                if asset.get('sha256'):assert hashlib.sha256(path.read_bytes()).hexdigest().lower()==asset['sha256'].lower()
                verified[asset['file']]=True
        assert len(verified)==46,len(verified)
        # Do not retain hundreds of MB of temporary embedded-source fixtures.
        with tempfile.TemporaryDirectory(prefix='DIYILC-beta-smoke-',dir=output.parent) as temporary:
            folder=Path(temporary)
            from .pickup_cable_exercise import exercise as cables
            results.append(cables(w,'series',folder/'cable.diyilc'))
            from .schematic_exercise import exercise as structured
            results.append(structured(w,folder/'structured.json'))
            from .net_exercise import exercise as visual
            for name in ('pedal','amplifier','guitar'):results.append(visual(w,name,folder/name))
            from .recognition_ocr import offline_ocr
            from .visual_document import analyze
            raw=(Path(str(files('diyilc')/'assets/visual_corpus/pedal.png'))).read_bytes();ocr=offline_ocr(analyze(raw,'.png',0,{}));assert ocr['available'] and ocr['engine'].startswith('RapidOCR'),ocr
            support=support_exercise(w,folder)
            # Retain shareable support evidence outside scratch, never projects automatically.
            import shutil
            for key in ('diagnostics_zip','feedback_zip'):
                destination=output.with_name(output.stem+'-'+Path(support[key]).name);shutil.copyfile(support[key],destination);support[key]=str(destination)
        from .model import Project,save,load
        probe=output.with_name(output.stem+' project with spaces.diyilc');project=Project(name='DIYILC Installer QA');save(project,probe);assert load(probe)==project
        result={'success':True,'build':info,'accepted_assets_hash_verified':len(verified),'acceptance':results,'support':support,'ocr':{k:v for k,v in ocr.items() if k!='words'},'project_with_spaces':str(probe),'project_title':'DIYILC Installer QA','source_checkout_required':False,'elapsed_seconds':round(time.monotonic()-started,3)};code=0
    except Exception:result={'success':False,'acceptance':results,'error':traceback.format_exc()};code=1
    output.write_text(json.dumps(result,indent=2)+'\n');return code
