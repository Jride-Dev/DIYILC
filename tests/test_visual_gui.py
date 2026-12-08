import pytest
from PySide6.QtWidgets import QApplication
from diyilc.desktop import Window,DARK
from diyilc.visual_exercise import exercise

def test_page_range_crop_preprocessing_and_cancel(tmp_path):
    import time
    from PySide6.QtCore import QProcess,QPointF,Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QPushButton
    from diyilc.visual_ui import VisualWorkspace
    from diyilc.visual_exercise import corpus,wait_loaded
    from diyilc.schematic_import import source_reference
    from diyilc.model import catalog
    path=corpus()/'pedal.pdf';source=source_reference(path,path.read_bytes(),'pdf','manual_assisted');app=QApplication.instance() or QApplication([]);dialog=VisualWorkspace(source,catalog());dialog.show();app.processEvents()
    try:
        wait_loaded(dialog);assert dialog.page.maximum()==2
        dialog.range.setText('1-2');QTest.mouseClick(dialog.findChild(QPushButton,'visual.range'),Qt.MouseButton.LeftButton)
        start=time.monotonic()
        while (len(dialog.frames)<2 or dialog.process.state()!=QProcess.ProcessState.NotRunning) and time.monotonic()-start<15:QTest.qWait(20)
        assert set(dialog.session.pages)=={0,1}
        dialog.page.setValue(1);app.processEvents();dialog.angle.setValue(90);dialog.set_tool('crop')
        for point in ((100,100),(500,400)):QTest.mouseClick(dialog.view.viewport(),Qt.MouseButton.LeftButton,pos=dialog.view.mapFromScene(QPointF(*point)))
        crop=dialog.session.display[0]['crop'];assert abs(crop[0]-100)<3 and abs(crop[2]-400)<3
        dialog.clear_crop();dialog.angle.setValue(0);dialog.threshold.setChecked(True);dialog.original.setChecked(False);dialog.analyze_page(0)
        start=time.monotonic()
        while dialog.process.state()!=QProcess.ProcessState.NotRunning and time.monotonic()-start<10:QTest.qWait(20)
        app.processEvents();assert dialog.frames[0]['original_png']!=dialog.frames[0]['processed_png'];assert dialog.source.sha256==source.sha256
        dialog.analyze_page(1);QTest.mouseClick(dialog.findChild(QPushButton,'visual.cancel'),Qt.MouseButton.LeftButton);assert dialog.process.state()==QProcess.ProcessState.NotRunning
    finally:dialog.reject();app.processEvents()

def test_dense_terminal_click_selects_nearest_and_refuses_ties():
    from PySide6.QtCore import Qt,QPointF
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QPushButton
    from diyilc.visual_ui import VisualWorkspace
    from diyilc.visual_exercise import corpus,wait_loaded
    from diyilc.schematic_import import source_reference
    from diyilc.model import catalog
    path=corpus()/'pedal.png';source=source_reference(path,path.read_bytes(),'png','manual_assisted');app=QApplication.instance() or QApplication([]);dialog=VisualWorkspace(source,catalog());dialog.show();app.processEvents()
    try:
        wait_loaded(dialog);dialog.set_tool('component')
        for p in ((100,100),(160,160)):QTest.mouseClick(dialog.view.viewport(),Qt.MouseButton.LeftButton,pos=dialog.view.mapFromScene(QPointF(*p)))
        dialog.reference.setText('U99');dialog.pins.setText('1:a, 2:b, 3:c');QTest.mouseClick(dialog.findChild(QPushButton,'visual.apply'),Qt.MouseButton.LeftButton);dialog.set_tool('pin')
        for pin,point in [('1',(125,125)),('2',(125,129)),('3',(125,133))]:
            dialog.pin.setCurrentText(pin);QTest.mouseClick(dialog.view.viewport(),Qt.MouseButton.LeftButton,pos=dialog.view.mapFromScene(QPointF(*point)))
        QTest.mouseClick(dialog.findChild(QPushButton,'visual.confirm'),Qt.MouseButton.LeftButton);c=dialog.session.candidates[dialog.selected];assert c.state=='CONFIRMED'
        dialog.set_tool('select');QTest.mouseClick(dialog.view.viewport(),Qt.MouseButton.LeftButton,pos=dialog.view.mapFromScene(QPointF(*c.pins['3'])));assert dialog.pin.currentText()=='3'
        dialog.set_tool('pin');dialog.pin.setCurrentText('2');QTest.mouseClick(dialog.view.viewport(),Qt.MouseButton.LeftButton,pos=dialog.view.mapFromScene(QPointF(*c.pins['3'])));QTest.mouseClick(dialog.findChild(QPushButton,'visual.confirm'),Qt.MouseButton.LeftButton)
        dialog.set_tool('trace');QTest.mouseClick(dialog.view.viewport(),Qt.MouseButton.LeftButton,pos=dialog.view.mapFromScene(QPointF(*c.pins['3'])));assert dialog.trace_endpoints==[];assert 'Overlapping terminal' in dialog.status.text()
    finally:dialog.reject();app.processEvents()

def test_close_before_initial_decode_does_not_start_an_orphan_worker():
    from diyilc.visual_ui import VisualWorkspace
    from diyilc.visual_exercise import corpus
    from diyilc.schematic_import import source_reference
    path=corpus()/'pedal.png';app=QApplication.instance() or QApplication([]);dialog=VisualWorkspace(source_reference(path,path.read_bytes(),'png','manual_assisted'),{})
    dialog.reject();app.processEvents();assert dialog.process is None

@pytest.mark.parametrize('name',['pedal','amplifier','guitar'])
def test_visual_reconstruction_real_mouse_and_keyboard(name,tmp_path):
    app=QApplication.instance() or QApplication([]);old=app.styleSheet();app.setStyleSheet(DARK);w=Window();w.show();app.processEvents()
    try:
        result=exercise(w,name,tmp_path/name);assert result['independent_oracle_match'];assert result['manual_actions']>20
    finally:w.clean=w.project.model_dump_json();w.close();app.processEvents();app.setStyleSheet(old)
