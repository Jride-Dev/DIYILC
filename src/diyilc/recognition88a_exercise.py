"""Actual Qt component review and provisional-layout acceptance on authored artwork."""
import json
import time
from pathlib import Path
from PySide6.QtCore import Qt,QTimer,QPoint,QProcess
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication,QPushButton
from .visual_ui import VisualWorkspace
from .schematic_import import source_reference


def exercise(window,source_path,output):
    from .visual_exercise import wait_loaded
    from .schematic_ui import ImportReview
    from .model import save,load
    output=Path(output);output.parent.mkdir(parents=True,exist_ok=True)
    source_path=Path(source_path);dialog=VisualWorkspace(source_reference(source_path,source_path.read_bytes(),source_path.suffix.lstrip('.'),'manual_assisted'),window.definitions,window)
    actions=[];dialog.show();QApplication.processEvents()
    def button(name):
        widget=dialog.findChild(QPushButton,name);assert widget,name
        QTest.mouseClick(widget,Qt.MouseButton.LeftButton);QApplication.processEvents();actions.append(name)
    try:
        wait_loaded(dialog);button('visual.recognize');started=time.monotonic()
        while dialog.process.state()!=QProcess.ProcessState.NotRunning and time.monotonic()-started<32:QTest.qWait(20)
        QApplication.processEvents();assert dialog.process.state()==QProcess.ProcessState.NotRunning,dialog.status.text()
        observed={c.reference:c for c in dialog.session.candidates.values() if c.category=='component' and c.reference}
        expected={'R5':('resistor','100R'),'C11':('polarized_capacitor','100uF'),'U1':('ic','LM386'),'U2':('ic','LM386')}
        dialog.grab().save(str(output.with_name(output.stem+'-source-overlay.png')))
        for ref,(family,value) in expected.items():
            c=observed[ref];assert c.kind==family and c.value.casefold()==value.casefold(),(ref,c.kind,c.value)
            item=next(dialog.tree.topLevelItem(i) for i in range(dialog.tree.topLevelItemCount()) if dialog.tree.topLevelItem(i).data(0,Qt.ItemDataRole.UserRole)==c.id)
            dialog.tree.scrollToItem(item);QApplication.processEvents()
            QTest.mouseClick(dialog.tree.viewport(),Qt.MouseButton.LeftButton,pos=dialog.tree.visualItemRect(item).center());QApplication.processEvents();actions.append('inspect '+ref)
            assert 'Geometry:' in dialog.evidence_summary.text()
            button('visual.confirm');assert dialog.session.candidates[c.id].state=='CONFIRMED'
        assert not any(c.category=='path' and c.state=='CONFIRMED' for c in dialog.session.candidates.values())
        errors=[]
        def packages():
            modal=QApplication.activeModalWidget()
            try:
                assert isinstance(modal,ImportReview)
                QTest.mouseClick(modal.ack,Qt.MouseButton.LeftButton,pos=QPoint(8,modal.ack.height()//2))
                QTest.mouseClick(modal.findChild(QPushButton,'import.generate'),Qt.MouseButton.LeftButton)
                actions.extend(['acknowledge provisional source review','generate physical layout'])
            except Exception as exc:
                errors.append(str(exc))
                if modal:modal.reject()
        QTimer.singleShot(0,packages);button('visual.generate_provisional');assert not errors,errors
        assert dialog.project,dialog.status.text()
        project=dialog.project;window.project=project;window.refresh();QApplication.processEvents()
        for mode in ('Schematic','2D Layout','3D Layout'):
            window.modes.setCurrentText(mode);QApplication.processEvents();window.grab().save(str(output.with_name(output.stem+'-'+mode.replace(' ','-')+'.png')))
        path=output.with_suffix('.diyilc');save(project,path);restored=load(path)
        assert restored.model_dump(mode='json')==project.model_dump(mode='json')
        return {'confirmed_components':sorted(expected),'source_pin_counts':{r:len(observed[r].pins) for r in expected},
                'actions':actions,'gui_operations':len(actions),'save_reload':True,'editable_views':['Schematic','2D Layout','3D Layout'],
                'confirmed_conductors':0,'scope':'Authored symbol/terminal review and explicitly provisional layout; not full circuit reconstruction or independent electrical correctness'}
    finally:dialog.reject();QApplication.processEvents()


def review_classification(window,source_path,candidates,expected):
    """Measure only family/value correction gestures, excluding terminals/connections."""
    from .visual_review import VisualSession,VisualCandidate
    from .visual_exercise import wait_loaded
    from .schematic_values import extract_value
    p=Path(source_path);dialog=VisualWorkspace(source_reference(p,p.read_bytes(),p.suffix.lstrip('.'),'manual_assisted'),window.definitions,window)
    dialog.show();QApplication.processEvents();actions=[];corrections=[]
    try:
        wait_loaded(dialog);dialog.session=VisualSession(candidates={c.id:c for c in [VisualCandidate.model_validate(c) for c in candidates]});dialog.refresh_tree()
        for ref in ('R5','C11','U1','U2'):
            c=next(c for c in dialog.session.candidates.values() if c.reference==ref)
            item=next(dialog.tree.topLevelItem(i) for i in range(dialog.tree.topLevelItemCount()) if dialog.tree.topLevelItem(i).data(0,Qt.ItemDataRole.UserRole)==c.id)
            dialog.tree.scrollToItem(item);QApplication.processEvents();QTest.mouseClick(dialog.tree.viewport(),Qt.MouseButton.LeftButton,pos=dialog.tree.visualItemRect(item).center());QApplication.processEvents();actions.append('inspect '+ref)
            target=expected[ref];edited=False
            if c.kind!=target['kind']:
                QTest.mouseClick(dialog.kind,Qt.MouseButton.LeftButton);QTest.keyClick(dialog.kind,Qt.Key.Key_Home)
                for _ in range(dialog.kind.findText(target['kind'])):QTest.keyClick(dialog.kind,Qt.Key.Key_Down)
                QTest.keyClick(dialog.kind,Qt.Key.Key_Return);actions.append('choose family '+ref);corrections.append('family '+ref);edited=True
            a,_=extract_value(c.value,target['kind']);b,_=extract_value(target['value'],target['kind'])
            same=a is not None and b is not None and abs(a-b)<max(abs(b)*1e-6,1e-12) or c.value.casefold()==target['value'].casefold()
            if not same:
                QTest.mouseClick(dialog.value,Qt.MouseButton.LeftButton);dialog.value.selectAll();QTest.keyClicks(dialog.value,target['value']);actions.append('replace value '+ref);corrections.append('value '+ref);edited=True
            if edited:QTest.mouseClick(dialog.findChild(QPushButton,'visual.apply'),Qt.MouseButton.LeftButton);QApplication.processEvents();actions.append('apply '+ref)
            assert dialog.session.candidates[c.id].kind==target['kind']
        return {'actions':actions,'gui_operations':len(actions),'manual_corrections':len(corrections),
                'scope':'Four component family/value inspections only. A selection, dropdown selection, whole-field replacement and Apply each count one operation. Terminal mapping, net tracing and final acceptance are excluded.'}
    finally:dialog.reject();QApplication.processEvents()
