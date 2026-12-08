"""Actual packaged physical-installation and gesture smoke checks."""
import json,traceback
from pathlib import Path
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt,QPointF,QEvent
from PySide6.QtGui import QMouseEvent
from PySide6.QtTest import QTest
from .passive_demo import installation_demo
from .model import Project,Terminal,catalog,load
from .electrical import analyze,element_connections
from .validation import structural_validation


def run(window,output):
    output=Path(output);output.parent.mkdir(parents=True,exist_ok=True);checks=[]
    try:
        for kind in ('pot_case','between_pots','switch_ground'):
            window.replace(installation_demo(kind));window.modes.setCurrentText('Split View');QApplication.processEvents();window.fit();window.viewport.fit(reset=True)
            part=next(p for p in window.project.components.values() if p.passive_leads)
            if window.project.wires or not structural_validation(window.project)['valid']:raise RuntimeError('Invalid direct installation')
            pins=list(part.passive_leads);nets=analyze(window.project)
            if (part.id,pins[1]) in nets.net_for((part.id,pins[0])):raise RuntimeError('Passive bypassed by ideal wire')
            for pin,lead in part.passive_leads.items():
                if (lead.attachment.component_id,lead.attachment.terminal_id) not in nets.net_for((part.id,pin)):raise RuntimeError('Lead does not connect electrically')
            window.select(part.id);window.path=output.with_name(kind+'.diyilc');window.save()
            if load(window.path).model_dump()!=window.project.model_dump():raise RuntimeError('Installation roundtrip mismatch')
            window.export_png(output.with_name(kind+'-2d.png'))
            from vtkmodules.vtkRenderingCore import vtkWindowToImageFilter
            from vtkmodules.vtkIOImage import vtkPNGWriter
            capture=vtkWindowToImageFilter();capture.SetInput(window.viewport.GetRenderWindow());capture.ReadFrontBufferOff();window.viewport.draw();capture.Update()
            writer=vtkPNGWriter();writer.SetFileName(str(output.with_name(kind+'-3d.png')));writer.SetInputConnection(capture.GetOutputPort());writer.Write()
            checks.append(kind+': direct electrical leads, fixed body, 2D/3D and save/reload')
        for gesture in ('click_click','drag_release'):
            window.clean=window.project.model_dump_json()
            p=Project();d=catalog()['pot.standard.single_gang'];a=p.add(d.definition_id,d,0,0);b=p.add(d.definition_id,d,70,0)
            window.replace(p);window.fit();QApplication.processEvents();window.placement='capacitor.wima.mks2c022201a00';window.set_tool('passive')
            first=Terminal(component_id=a.id,terminal_id='wiper');second=Terminal(component_id=b.id,terminal_id='wiper')
            p1=window.canvas.mapFromScene(QPointF(*p.endpoint(first)[:2]));p2=window.canvas.mapFromScene(QPointF(*p.endpoint(second)[:2]));view=window.canvas.viewport()
            if gesture=='click_click':
                QTest.mouseClick(view,Qt.MouseButton.LeftButton,pos=p1)
                QApplication.sendEvent(view,QMouseEvent(QEvent.Type.MouseMove,QPointF(p2),QPointF(view.mapToGlobal(p2)),Qt.MouseButton.NoButton,Qt.MouseButton.NoButton,Qt.KeyboardModifier.NoModifier))
                if len(window.canvas.project.components)!=3:raise RuntimeError('Missing live preview')
                QTest.mouseClick(view,Qt.MouseButton.LeftButton,pos=p2)
            else:
                QTest.mousePress(view,Qt.MouseButton.LeftButton,pos=p1);QTest.mouseMove(view,p2);QTest.mouseRelease(view,Qt.MouseButton.LeftButton,pos=p2)
            part=window.project.components[window.selection]
            if [l.attachment for l in part.passive_leads.values()]!=[first,second]:raise RuntimeError('Gesture attachment failed')
            snapshot=window.project.model_dump();window.restore(window.history,window.future);window.restore(window.future,window.history)
            if window.project.model_dump()!=snapshot:raise RuntimeError('Undo/redo failed')
            checks.append(gesture+': native events, direct lead attachments and undo/redo')
        result={'success':True,'checks':checks,'schema':window.project.format_version};code=0
    except Exception:
        result={'success':False,'checks':checks,'error':traceback.format_exc()};code=1
    output.write_text(json.dumps(result,indent=2),encoding='utf-8');window.clean=window.project.model_dump_json();window.close();QApplication.processEvents();return code
