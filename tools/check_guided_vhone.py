"""Opt-in native review exercise on the private Phase 9.4 board. No original is overwritten."""
import sys
import time
from pathlib import Path
from unittest.mock import patch
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from diyilc.desktop import Window,DARK
from diyilc.guided_ui import Guided
from diyilc.model import load,save
from diyilc import readiness as rd,board
from diyilc.capture import capture_window
from diyilc.electrical import analyze
from check_vhone import EXPECTED,contact


def run(path,folder):
    folder.mkdir(parents=True,exist_ok=True)
    original=load(path)
    ir=original.imported_schematic.ir
    assert ir.source.sha256=="50f1510cd2d183ba1f1fe8d803ea31ee32623c0fde58638a6fe67c8e1011e6c1"
    assert len(rd.pending(ir.visual_review))==22
    assert rd.reference_result(original)==(True,[])
    print(rd.summary(rd.inspect(original)))
    app=QApplication.instance() or QApplication([])
    app.setStyleSheet(DARK)
    w=Window()
    w.show()
    app.processEvents()
    def click(b):
        assert b.isEnabled() and b.isVisible()
        QTest.mouseClick(b,Qt.MouseButton.LeftButton)
        app.processEvents()
    def pick(key):
        i=next(i for i,t in enumerate(ui.questions) if key in t.keys)
        item=ui.nodes[i]
        ui.tree.scrollToItem(item)
        app.processEvents()
        QTest.mouseClick(ui.tree.viewport(),Qt.MouseButton.LeftButton,pos=ui.tree.visualItemRect(item).center())
        assert ui.q==ui.questions[i]
        if ui.q.stage==1:ui.part.setCurrentIndex(ui.part.findData(key))
    def snap(name):
        QTest.qWait(160)
        if ui.view.isVisible():
            ui.viewport=ui.view
            capture_window(ui,folder/(name+".png"))
        else:assert ui.grab().save(str(folder/(name+".png")))
    try:
        w.build.selector.setCurrentIndex(0)
        w.replace(original.model_copy(deep=True))
        start=time.perf_counter()
        ui=Guided(w)
        ui.show()
        for _ in range(150):
            QTest.qWait(100)
            if hasattr(ui.crop,"region"):break
        assert ui.crop.isVisible() and len(ui.crop.scene().items())>=4
        assert [sum(q.stage==i and not q.done for q in ui.questions) for i in range(3)]==[7,7,3]
        print(ui.progress.text())
        snap("source")
        assert len(ui.q.keys)==3
        click(ui.skip)
        assert len(rd.pending(ui.v))==9
        click(ui.back)
        assert len(ui.q.keys)==3
        pick("C10")
        click(ui.board_button)
        assert ui.focus_keys==[w.project.imported_schematic.component_ids["C10"]]
        assert len(ui.signs)==2
        snap("orientation")
        click(ui.toggle)
        snap("polarity")
        pick("Gain")
        assert "10 kΩ" in ui.explain.text()
        snap("gain")
        pick("U1")
        ui.package.setCurrentIndex(ui.package.findData("LM386N-1"))
        snap("chip")
        pick("@wire")
        assert ui.overlap.count()>1
        ui.overlap.setCurrentIndex(1)
        snap("wire")
        pick("summary")
        snap("summary")
        dest=folder/"VH-ONE-guided.diyilc"
        assert dest.resolve()!=path.resolve()
        save(w.project,dest)
        assert w.project==load(dest)
        ui.reject()
        w.project=load(dest)
        w.refresh()
        ui=Guided(w)
        ui.show()
        QTest.qWait(300)
        assert ui.q.action=="summary"
        # The remaining choices are a scripted test on an unsaved copy.
        tasks=[q for q in ui.questions if q.action=="mark" and not q.done]
        for i,q in enumerate(tasks):
            pick(q.keys[0])
            for _ in range(150):
                QTest.qWait(50)
                if len(ui.crop.scene().items())>1:break
            assert ui.crop.isVisible() and len(ui.crop.scene().items())>1
            if i==3:snap("branch")
            click(ui.yes)
            assert ui.q.done,ui.notice.text()
        assert not rd.pending(ui.v)
        pick("U1")
        ui.package.setCurrentIndex(ui.package.findData("LM386N-1"))
        QTest.keyClick(ui.batch,Qt.Key.Key_Space)
        click(ui.yes)
        assert all(ui.b.packages[k]=="LM386N-1" for k in ("U1","U2"))
        pick("guide")
        assert not ui.yes.isEnabled() and not w.build.steps
        print("Scripted review seconds",round(time.perf_counter()-start,2),rd.summary(rd.inspect(w.project)))
        ui.reject()
        project=w.project
        board.validate(project)
        assert project.wires==original.wires
        assert all(c.position==original.components[k].position and c.orientation==original.components[k].orientation
                   for k,c in project.components.items())
        link=project.imported_schematic
        refs={c.reference:c for c in link.ir.visual_review.confirmed_components().values()}
        labels={(link.component_ids[r],q):contact(refs[r],t) for r,m in link.pin_maps.items() for t,q in m.items()}
        assert {frozenset(labels[k] for k in net) for net in analyze(project).nets}==EXPECTED
        QTest.keyClick(w.build.selector,Qt.Key.Key_End)
        QTest.keyClick(w.build.selector,Qt.Key.Key_Home)
        assert w.project is project
        trial=folder/"simulated-review.diyilc"
        assert trial.resolve()!=path.resolve()
        save(project,trial)
        assert load(trial)==project
        print("Contact groups, poses, routes, evidence and mode switch passed")
    finally:
        w.clean=w.project.model_dump_json()
        w.close()


if __name__=="__main__":
    with patch("diyilc.build_ui.remember"):
        run(Path(sys.argv[1]),Path(sys.argv[2]))
