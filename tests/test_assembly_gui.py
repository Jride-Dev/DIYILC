from PySide6.QtWidgets import QApplication
from diyilc.desktop import Window, DARK
from diyilc.assembly_exercise import exercise


def test_native_guide(tmp_path):
    app = QApplication.instance() or QApplication([])
    old = app.styleSheet()
    app.setStyleSheet(DARK)
    w = Window()
    w.show()
    app.processEvents()
    try:
        print(exercise(w,tmp_path))
    finally:
        w.clean = w.project.model_dump_json()
        w.close()
        app.processEvents()
        app.setStyleSheet(old)
