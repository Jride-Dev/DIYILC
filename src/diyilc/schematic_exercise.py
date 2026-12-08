"""Real Qt import-review and linked-editor acceptance, reused in the frozen application."""
import json
from pathlib import Path
from importlib.resources import files
from PySide6.QtCore import Qt,QTimer,QPointF,QPoint
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication,QFileDialog,QCheckBox,QPushButton,QToolButton
from .schematic_ui import ImportReview
from .schematic_layout import compare_source
from .pickup_cable_exercise import open_with_gui

def exercise(w,output):
    output=Path(output);output.parent.mkdir(parents=True,exist_ok=True)
    path=Path(str(files('diyilc')/'assets/schematics/C_primary_booster.xml'));errors=[]
    def review():
        dialog=QApplication.activeModalWidget()
        try:
            assert isinstance(dialog,ImportReview)
            row=list(dialog.ir.components).index('R1');combo=dialog.packages[row]
            combo.setCurrentIndex(combo.findData('res-4700'))
            assert combo.currentData()=='res-4700'
            dialog.table.item(row,5).setText(json.dumps({'1':'a','2':'b'}))
            QTest.mouseClick(dialog.ack,Qt.MouseButton.LeftButton,pos=QPoint(8,dialog.ack.height()//2))
            assert dialog.ack.isChecked()
            QTest.mouseClick(dialog.findChild(QPushButton,'import.generate'),Qt.MouseButton.LeftButton)
        except Exception:
            import traceback
            errors.append(traceback.format_exc())
            if dialog:dialog.reject()
    original=QFileDialog.getOpenFileName
    try:
        w.clean=w.project.model_dump_json();QFileDialog.getOpenFileName=lambda *a,**k:(str(path),'KiCad')
        menu=w.menuBar().actions()[0].menu();w.menuBar().setActiveAction(w.menuBar().actions()[0]);menu.popup(w.mapToGlobal(w.rect().center()));QApplication.processEvents()
        action=next(a for a in menu.actions() if a.text()=='Import structured schematic')
        QTimer.singleShot(0,review)
        QTest.mouseClick(menu,Qt.MouseButton.LeftButton,pos=menu.actionGeometry(action).center());QApplication.processEvents()
    finally:QFileDialog.getOpenFileName=original
    assert not errors,errors
    p=w.project;link=p.imported_schematic;assert link and len(p.components)==7
    assert compare_source(p)['connectivity_match'];assert link.ir.components['R1'].package_choice=='res-4700'
    w.modes.setCurrentText('Schematic');QApplication.processEvents()
    node=w.schematic.nodes['Q1'];pos=w.schematic.mapFromScene(node.mapToScene(QPointF(0,0)))
    QTest.mouseClick(w.schematic.viewport(),Qt.MouseButton.LeftButton,pos=pos);QApplication.processEvents()
    assert w.selection==link.component_ids['Q1']
    images=[]
    for mode in ('Schematic','2D Layout','3D Layout','Split View'):
        w.modes.setCurrentText(mode);QApplication.processEvents();w.fit();QTest.qWait(30)
        assert w.selection==link.component_ids['Q1']
        image=output.with_name(output.stem+'-'+mode.replace(' ','_')+'.png');assert w.grab().save(str(image));images.append(str(image))
        if mode=='3D Layout':
            w.viewport.fit(reset=True)
            # VTK is a native child surface; QWidget.grab does not capture its pixels.
            from vtkmodules.vtkRenderingCore import vtkWindowToImageFilter
            from vtkmodules.vtkIOImage import vtkPNGWriter
            capture=vtkWindowToImageFilter();capture.SetInput(w.viewport.GetRenderWindow());capture.ReadFrontBufferOff();capture.Update()
            lo,hi=capture.GetOutput().GetScalarRange();assert hi-lo>30,(lo,hi)
            frame=output.with_name(output.stem+'-3D-render.png');writer=vtkPNGWriter();writer.SetFileName(str(frame));writer.SetInputConnection(capture.GetOutputPort());writer.Write();images.append(str(frame))
    w.path=output.with_suffix('.diyilc')
    w.modes.setCurrentText('Schematic');QApplication.processEvents()
    for pin in ('1','2'):
        node=w.schematic.nodes['B1'];point=w.schematic.mapFromScene(node.mapToScene(*node.anchors[pin]))
        QTest.mouseClick(w.schematic.viewport(),Qt.MouseButton.LeftButton,pos=point);QApplication.processEvents()
    assert not compare_source(w.project)['connectivity_match']
    w.restore(w.history,w.future);assert compare_source(w.project)['connectivity_match']
    save_button=next(b for b in w.findChildren(QToolButton) if b.text()=='Save');QTest.mouseClick(save_button,Qt.MouseButton.LeftButton);QApplication.processEvents()
    before=w.project.model_dump();open_with_gui(w,w.path);assert w.project.model_dump()==before
    assert compare_source(w.project)['connectivity_match']
    return {'components':7,'source_nets':6,'reviewed_package':'res-4700','unresolved_packages':6,'source_net_match':True,'gui_save_reopen':True,'views':images}
