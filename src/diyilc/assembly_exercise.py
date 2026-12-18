"""Native interaction exercise shared by pytest and the frozen acceptance gate."""
import json
import time
import traceback
from pathlib import Path
from importlib.resources import files
from unittest.mock import patch
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QApplication, QPushButton, QCheckBox, QFileDialog, QMessageBox, QTableWidget
from PySide6.QtTest import QTest
from .build_ui import welcome
from .capture import capture_window
from .electrical import analyze
from .assembly import plan


def exercise(w, folder):
    folder = Path(folder)
    folder.mkdir(exist_ok=True)
    start = time.monotonic()
    app = QApplication.instance()
    actions, errors = [], []
    ui = w.build
    def click(widget, name):
        assert widget and widget.isEnabled() and widget.isVisible(), name
        QTest.mouseClick(widget, Qt.MouseButton.LeftButton)
        actions.append(name)
        app.processEvents()

    def modal(callback):
        def invoke():
            dialog = app.activeModalWidget()
            try:
                callback(dialog)
            except Exception:
                errors.append(traceback.format_exc())
                if dialog:
                    dialog.reject()
        QTimer.singleShot(100,invoke)

    def wizard(dialog):
        assert dialog.grab().save(str(folder/'wizard.png'))
        table = dialog.findChild(QTableWidget)
        assert table.rowCount() == 2 and table.item(0,1).text() == '2'
        click(dialog.findChild(QCheckBox),'confirm fit')
        click(dialog.findChild(QPushButton,'build.Generate build'),'generate')

    def launch(dialog):
        assert dialog.objectName() == 'beta.welcome'
        assert dialog.grab().save(str(folder/'welcome.png'))
        modal(wizard)
        click(dialog.findChild(QPushButton,'build.Build from a schematic'),'build')

    def mode(key):
        QTest.keyClick(ui.selector,key)
        app.processEvents()
        actions.append(ui.selector.currentText())

    def capture(name):
        app.processEvents()
        capture_window(w,folder/(name+'.png'))

    path = folder/'audio.diyilc'
    source = str(files('diyilc')/'assets/schematics/audio-pad.xml')
    with patch('diyilc.build_ui.remember'), patch('diyilc.build_ui.setting',side_effect=lambda k,d:d), \
            patch.object(QFileDialog,'getOpenFileName',return_value=(source,'')), \
            patch.object(QFileDialog,'getSaveFileName',return_value=(str(path),'')):
        w.clean = w.project.model_dump_json()
        w.resize(1380,830)
        ui.selector.setCurrentIndex(0)
        modal(launch)
        welcome(w,True)
        app.processEvents()
        assert not errors, errors
        assert len(ui.steps) == 10 and w.viewport.isVisible() and len(w.viewport.board_actors) == 24
        graph = analyze(w.project)
        refs = {c.id:c.name for c in w.project.components.values()}
        assert {tuple(sorted(refs[c]+t for c,t in net)) for net in graph.nets} == {
            ('R1a','R2a'),('R2b','R3a'),('R1b','R3b')}
        for i in range(10):
            assert w.project.assembly.index == i
            if i == 1: capture('diy')
            if i == 4: capture('guide')
            click(ui.mark,'mark')
            if i < 9: click(ui.next,'next')
        assert len(w.project.assembly.completed) == 10
        click(ui.dock.findChild(QPushButton,'build.Save project'),'save')
        before = w.project.model_copy(deep=True)
        with patch.object(QFileDialog,'getOpenFileName',return_value=(str(path),'')):
            w.open()
        assert w.project == before and len(ui.steps) == 10 and '10 marked' in ui.count.text()
        mode(Qt.Key.Key_End)
        assert ui.selector.currentIndex() == 1 and analyze(w.project) == graph
        w.select(next(c.id for c in w.project.components.values() if c.name == 'R2'))
        w.modes.setCurrentText('Split View')
        w.fit()
        capture('expert')
        part = next(c for c in w.project.components.values() if c.name=='R1')
        w.select(part.id)
        from PySide6.QtWidgets import QLineEdit
        field = w.findChild(QLineEdit,'inspector.Y (mm)')
        field.selectAll()
        QTest.keyClicks(field,'2.54')
        QTest.keyClick(field,Qt.Key.Key_Return)
        app.processEvents()
        actions.append('edit Y and commit')
        assert w.project.components[part.id].position[1] == 2.54
        mode(Qt.Key.Key_Home)
        assert not ui.steps
        modal(lambda d:click(d.button(QMessageBox.StandardButton.Yes),'approve reroute'))
        click(ui.dock.findChild(QPushButton,'build.Preview new jumper routes'),'preview')
        assert not errors,errors
        assert len(ui.steps)==10 and 0 < len(w.project.assembly.completed) < 10
        assert analyze(w.project) == graph
        w.restore(w.history,w.future)
        assert not ui.steps
        w.restore(w.future,w.history)
        assert plan(w.project) == ui.steps
        w.clean = w.project.model_dump_json()
        return dict(steps=10,routes=3,unresolved=0,actions=len(actions),events=actions,
                    seconds=round(time.monotonic()-start,2))


def run(w, output):
    from .smoke_phase88a import run as baseline
    output = Path(output)
    result_path = output.with_name(output.stem+'-recognition.json')
    code = baseline(w,result_path)
    result = json.loads(result_path.read_text())
    if code == 0:
        try:
            result['assembly'] = exercise(w,output.with_suffix(''))
            from .compensation_exercise import exercise as networks
            result['output_networks'] = networks(w,output.with_suffix(''))
            from .board_exercise import exercise as physical
            result['perfboard'] = physical(w,output.with_suffix(''))
        except Exception:
            result.update(success=False,error=traceback.format_exc())
            code = 1
    output.write_text(json.dumps(result,indent=2)+'\n')
    return code
