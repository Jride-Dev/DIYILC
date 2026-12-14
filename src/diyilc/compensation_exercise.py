"""Exercise the same inspection window in both modes on the frozen example."""
from importlib.resources import files
from pathlib import Path
from unittest.mock import patch
from PySide6.QtCore import Qt, QPoint
from PySide6.QtWidgets import QApplication, QPushButton
from PySide6.QtTest import QTest
from .compensation_ui import NetworkReview
from .schematic_import import read_source
from .schematic_layout import generate_project
from .capture import capture_window


def exercise(w,folder):
    app = QApplication.instance()
    source = Path(str(files('diyilc')/'assets/schematics/rc-output.xml'))
    project = generate_project(read_source(source),acknowledged=True,preset='amplifier')
    before = project.model_dump_json()
    w.clean = w.project.model_dump_json()
    w.replace(project)
    with patch('diyilc.build_ui.remember'):
        for index in (0,1):
            w.build.selector.setCurrentIndex(index)
            dialog = NetworkReview(w)
            dialog.show()
            app.processEvents()
            assert dialog.review.groups[0].location == 'T1 secondary'
            assert dialog.expert.isChecked() == bool(index)
            assert dialog.grab().save(str(folder/f'rc-{index}.png'))
            if not index:
                QTest.mouseClick(dialog.expert,Qt.MouseButton.LeftButton,pos=QPoint(8,dialog.expert.height()//2))
            assert '4375+1250j' in dialog.info.toPlainText(),dialog.info.toPlainText()
            dialog.frequency.setValue(500)
            assert '4375+1250j' not in dialog.info.toPlainText()
            if index:
                assert len(dialog.steps)==7
                for i in range(1,8):
                    QTest.keyClick(dialog.step,Qt.Key.Key_Down)
                    app.processEvents()
                    assert dialog.step.currentIndex()==i and dialog.viewport.isVisible()
                    assert dialog.caption.text()==dialog.steps[i-1].text
            action = 'Inspect capacitor' if index else 'Highlight group in 3D'
            button = next(b for b in dialog.findChildren(QPushButton) if b.text()==action)
            QTest.mouseClick(button,Qt.MouseButton.LeftButton)
            app.processEvents()
            assert not dialog.isVisible()
            assert w.selection == dialog.review.groups[0].ids[index]
            if not index:
                assert len(w.viewport.trace_wires)==5
                capture_window(w,folder/'rc-layout.png')
            assert w.project.model_dump_json()==before
    return dict(group=['R1','C1'],winding='secondary',routes=5,inspection_steps=7,project_unchanged=True)
