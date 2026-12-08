from pathlib import Path
import pytest
from PySide6.QtWidgets import QApplication
from diyilc.desktop import Window,DARK
from diyilc.schematic_exercise import exercise

@pytest.mark.parametrize('stylesheet',['',DARK],ids=['default','release-style'])
def test_import_review_linked_views_save_open(tmp_path,stylesheet):
    app=QApplication.instance() or QApplication([]);old_style=app.styleSheet();app.setStyleSheet(stylesheet);w=Window();w.show();app.processEvents()
    try:assert exercise(w,tmp_path/'primary.json')['source_net_match']
    finally:w.clean=w.project.model_dump_json();w.close();app.processEvents();app.setStyleSheet(old_style)
