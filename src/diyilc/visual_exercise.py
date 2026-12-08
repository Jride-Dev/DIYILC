"""Offline human-equivalent Qt acceptance: no circuit IR is injected into the workspace."""
import json,time,traceback
from pathlib import Path
from importlib.resources import files
from PySide6.QtCore import Qt,QPointF,QPoint,QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication,QPushButton,QFileDialog,QDialog
from .visual_ui import VisualWorkspace
from .schematic_ui import ImportReview
from .schematic_layout import compare_source
from .model import load
from .pickup_cable_exercise import open_with_gui

def corpus():return Path(str(files('diyilc')/'assets/visual_corpus'))

def wait_loaded(dialog,timeout=10000):
    start=time.monotonic()
    while dialog.page.value()-1 not in dialog.frames and (time.monotonic()-start)*1000<timeout:QTest.qWait(20)
    assert dialog.page.value()-1 in dialog.frames,dialog.status.text()
    assert dialog.frames[dialog.page.value()-1].get('preview_latin_font_coverage') is True,'Worker preview font coverage was not verified'

def workflow(dialog,name,output):
    guide=json.loads((corpus()/(name+'.manual.json')).read_text());actions=[];refs={}
    def button(name):
        widget=dialog.findChild(QPushButton,name);assert widget,name;QTest.mouseClick(widget,Qt.MouseButton.LeftButton);QApplication.processEvents();actions.append(name)
    def text(widget,value):
        QTest.mouseClick(widget,Qt.MouseButton.LeftButton);widget.selectAll();QTest.keyClicks(widget,value);QApplication.processEvents();actions.append('edit '+widget.objectName())
    def click(point):QTest.mouseClick(dialog.view.viewport(),Qt.MouseButton.LeftButton,pos=dialog.view.mapFromScene(QPointF(*point)));QApplication.processEvents();actions.append('source click')
    wait_loaded(dialog);document=dialog.frames[0];assert document['original_png']
    # View transforms must preserve source coordinates; this changes the common view transform only.
    point=QPointF(125,130);dialog.angle.setValue(90);screen=dialog.view.mapFromScene(point);restored=dialog.view.mapToScene(screen);assert abs(restored.x()-point.x())<3 and abs(restored.y()-point.y())<3;dialog.angle.setValue(0)
    reject=next(b for b in dialog.findChildren(QPushButton) if b.text()=='Reject remaining proposals');QTest.mouseClick(reject,Qt.MouseButton.LeftButton);QApplication.processEvents();actions.append('reject unrelated proposals')
    for item in guide['components']:
        button('visual.tool.component');x,y,w,h=item['bounds'];click((x,y));click((x+w,y+h));candidate=dialog.session.candidates[dialog.selected];refs[item['reference']]=candidate.id
        text(dialog.reference,item['reference']);dialog.kind.setCurrentText(item['kind']);text(dialog.value,item['value']);text(dialog.pins,', '.join(p+':'+f for p,f in item['functions'].items()));button('visual.apply')
        button('visual.tool.pin')
        for pin,position in item['pins'].items():dialog.pin.setCurrentText(pin);click(position)
        button('visual.confirm');assert candidate.state=='CONFIRMED',(item['reference'],dialog.status.text())
    for route in guide['routes']:
        text(dialog.net,route['name']);dialog.domain.setCurrentText(route['domain']);button('visual.tool.trace')
        for endpoint in route['endpoints']:
            ref,pin=endpoint.split(':');click(dialog.session.candidates[refs[ref]].pins[pin])
        candidate=dialog.session.candidates[dialog.selected];assert candidate.category=='path';button('visual.confirm');assert candidate.state=='CONFIRMED',dialog.status.text()
    # Explicit unconnected crossing decision between two reconstructed overlay routes.
    routes=[c for c in dialog.session.candidates.values() if c.category=='path' and c.state=='CONFIRMED'];crossing=None
    for i,a in enumerate(routes):
        for b in routes[i+1:]:
            if set(a.endpoints)&set(b.endpoints):continue
            p,q=a.points[0],a.points[-1];r,s=b.points[0],b.points[-1];dx=q[0]-p[0];dy=q[1]-p[1];ex=s[0]-r[0];ey=s[1]-r[1];det=dx*ey-dy*ex
            if not det:continue
            t=((r[0]-p[0])*ey-(r[1]-p[1])*ex)/det;u=((r[0]-p[0])*dy-(r[1]-p[1])*dx)/det
            if .05<t<.95 and .05<u<.95:crossing=(a,b,(p[0]+t*dx,p[1]+t*dy));break
        if crossing:break
    if crossing:
        a,b,point=crossing;dialog.tree.clearSelection()
        for key in (a.id,b.id):
            for i in range(dialog.tree.topLevelItemCount()):
                item=dialog.tree.topLevelItem(i)
                if item.data(0,Qt.ItemDataRole.UserRole)==key:item.setSelected(True)
        dialog.decision.setCurrentText('unconnected');button('visual.tool.junction');click(point);button('visual.confirm');assert dialog.session.candidates[dialog.selected].state=='CONFIRMED',dialog.status.text();actions.append('confirmed unconnected crossing')
    assert dialog.session.unresolved_count()==0
    output=Path(output);output.parent.mkdir(parents=True,exist_ok=True);assert dialog.grab().save(str(output.with_suffix('.png')))
    errors=[]
    def packages():
        modal=QApplication.activeModalWidget()
        try:
            assert isinstance(modal,ImportReview)
            modal.preset.setCurrentText('pedal' if name=='pedal' else name)
            for row,(ref,c) in enumerate(modal.ir.components.items()):
                item=next(p for p in guide['components'] if p['reference']==ref)
                if item['package']:
                    combo=modal.packages[row];index=combo.findData(item['package']);assert index>=0,item['package'];combo.setCurrentIndex(index);modal.table.item(row,5).setText(json.dumps(item['pin_map']))
            QTest.mouseClick(modal.ack,Qt.MouseButton.LeftButton,pos=QPoint(8,modal.ack.height()//2));QTest.mouseClick(modal.findChild(QPushButton,'import.generate'),Qt.MouseButton.LeftButton)
        except Exception:errors.append(traceback.format_exc());modal.reject()
    QTimer.singleShot(0,packages);button('visual.generate');assert not errors,errors;assert dialog.project,dialog.status.text()
    oracle=json.loads((corpus()/(name+'.oracle.json')).read_text());ir=dialog.project.imported_schematic.ir
    actual={frozenset(p.reference+':'+p.pin for p in n.pins) for n in ir.nets};assert actual=={frozenset(n) for n in oracle['nets']},(actual,oracle['nets'])
    assert compare_source(dialog.project)['connectivity_match']
    return {'name':name,'components':len(ir.components),'nets':len(ir.nets),'manual_actions':len(actions),'manual_action_log':actions,'junction_decisions':int(bool(crossing)),'independent_oracle_match':True,'automatic_electrical_reconstruction':False}

def exercise(w,name,output):
    suffix={'pedal':'.png','amplifier':'.pdf','guitar':'.svg'}[name];source=corpus()/(name+suffix);errors=[];result=[]
    def operate():
        dialog=QApplication.activeModalWidget()
        try:
            assert isinstance(dialog,VisualWorkspace);result.append(workflow(dialog,name,Path(output).with_name(Path(output).stem+'-workspace')))
        except Exception:
            errors.append(traceback.format_exc())
            if dialog:dialog.reject()
    original=QFileDialog.getOpenFileName
    try:
        QFileDialog.getOpenFileName=lambda *a,**k:(str(source),'Schematics');w.clean=w.project.model_dump_json()
        menu=w.menuBar().actions()[0].menu();menu.popup(w.mapToGlobal(w.rect().center()));QApplication.processEvents();action=next(a for a in menu.actions() if a.text()=='Import schematic image/PDF');QTimer.singleShot(0,operate);QTest.mouseClick(menu,Qt.MouseButton.LeftButton,pos=menu.actionGeometry(action).center());QApplication.processEvents()
    finally:QFileDialog.getOpenFileName=original
    assert not errors,errors;assert result
    from .model import save
    path=Path(output).with_suffix('.diyilc');w.path=path;w.save();before=w.project.model_dump();open_with_gui(w,path);assert w.project.model_dump()==before
    for mode in ('Schematic','2D Layout','3D Layout'):
        w.modes.setCurrentText(mode);QApplication.processEvents();w.fit();w.viewport.fit(reset=True);QTest.qWait(20)
    assert compare_source(w.project)['connectivity_match'];assert w.project.imported_schematic.ir.visual_review
    from vtkmodules.vtkRenderingCore import vtkWindowToImageFilter
    from vtkmodules.vtkIOImage import vtkPNGWriter
    capture=vtkWindowToImageFilter();capture.SetInput(w.viewport.GetRenderWindow());capture.ReadFrontBufferOff();capture.Update();writer=vtkPNGWriter();writer.SetFileName(str(Path(output).with_name(Path(output).stem+'-3d.png')));writer.SetInputConnection(capture.GetOutputPort());writer.Write()
    result[0].update(save_reopen=True,source_sha256=w.project.imported_schematic.ir.source.sha256,source_reviewed_not_independently_proven=True)
    return result[0]
