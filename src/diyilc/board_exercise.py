"""Native dry run only. The checkbox simulates review on an unpowered test fixture."""
from importlib.resources import files
from unittest.mock import patch
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QApplication
from PySide6.QtTest import QTest
from .assembly import plan
from .board import validate
from .board_ui import Planner
from .capture import capture_window
from .electrical import analyze
from .model import load, save


def exercise(w,folder):
    app=QApplication.instance()
    ui=w.build
    failures=[]
    def click(widget):
        assert widget.isEnabled() and widget.isVisible(),widget.objectName()
        QTest.mouseClick(widget,Qt.MouseButton.LeftButton)
        app.processEvents()

    def review():
        dialog=app.activeModalWidget()
        try:
            assert isinstance(dialog,Planner)
            assert not dialog.method.model().item(1).isEnabled()
            assert dialog.choices["U1"].currentData()=="LM386N-1"
            dialog.review.setFocus()
            QTest.keyClick(dialog.review,Qt.Key.Key_Space)
            click(dialog.preview)
            def finish():
                if dialog.worker:
                    QTimer.singleShot(50,finish)
                elif dialog.candidate and not dialog.candidate.assembly.instructions:
                    click(dialog.apply)
                else:
                    failures.append(dialog.status.text())
                    dialog.reject()
            finish()
        except Exception as exc:
            failures.append(repr(exc))
            if dialog:dialog.reject()

    with patch("diyilc.build_ui.remember"):
        w.clean=w.project.model_dump_json()
        ui.selector.setCurrentIndex(0)
        execute=Planner.exec
        def enter(dialog):
            QTimer.singleShot(150,review)
            QTimer.singleShot(60000,dialog,dialog.reject)
            return execute(dialog)
        with patch.object(Planner,"exec",enter):
            ui.import_file(str(files("diyilc")/"assets/schematics/board_audio.xml"))
        assert not failures,failures
        from .readiness_ui import Inspector,EvidenceDialog
        assert not ui.steps
        ui.readiness()
        app.processEvents()
        panel=w.findChild(Inspector,"construction.readiness")
        assert panel and panel.isVisible()
        from .guided_ui import Guided
        refs=list(w.project.imported_schematic.ir.components)
        for index,ref in enumerate([*refs,"@board","@wire"]):
            if index==0:
                issue,item=next((x,t) for x,t in panel.items if x.item==ref and x.action=="Record part")
                panel.tree.setCurrentItem(item)
                if issue.owner:assert w.selection==issue.owner
                action=panel.primary
            else:
                if index==1:
                    panel.close()
                    guided=Guided(w)
                    guided.show()
                    QTest.qWait(200)
                    assert guided.q.action!="guide" and not ui.steps
                row=next(i for i,q in enumerate(guided.questions) if ref in q.keys)
                node=guided.nodes[row]
                guided.tree.scrollToItem(node)
                app.processEvents()
                QTest.mouseClick(guided.tree.viewport(),Qt.MouseButton.LeftButton,
                                 pos=guided.tree.visualItemRect(node).center())
                assert ref in guided.q.keys
                if ref in refs:
                    guided.part.setCurrentIndex(guided.part.findData(ref))
                    action=guided.record
                else:action=guided.yes
            def supply():
                d=app.activeModalWidget()
                if not isinstance(d,EvidenceDialog):
                    if d:d.reject()
                    return
                QTest.keyClicks(d.name,"Simulated test data only")
                if d.rating.isVisible():
                    QTest.keyClicks(d.rating,"16" if ref.startswith("C") else "2")
                    QTest.keyClicks(d.stress,"5" if ref.startswith("C") else "1")
                QTest.keyClick(d.check,Qt.Key.Key_Space)
                d.submit()
                if d.isVisible():d.reject()
            QTimer.singleShot(60,supply)
            click(action)
            assert ref in w.project.assembly.board.reviews
        guided.tree.setCurrentItem(guided.nodes[-1])
        assert guided.yes.isEnabled()
        click(guided.yes)
        project=w.project
        assert len(ui.steps)==30 and len(analyze(project).nets)==8
        assert len(w.viewport.board_actors)==70
        for i in range(30):
            assert project.assembly.index==i
            step=ui.steps[i]
            if step.owner:assert w.selection==step.owner
            if i in (3,13):capture_window(w,folder/f"audio-step-{i+1}.png")
            click(ui.mark)
            if i<29:click(ui.next)
        click(ui.prev)
        click(ui.replay)
        assert len(project.assembly.completed)==30
        path=folder/"audio-board.diyilc"
        save(project,path)
        saved=load(path)
        assert saved==project and plan(saved)==ui.steps
        QTest.keyClick(ui.selector,Qt.Key.Key_End)
        w.modes.setCurrentText("Split View")
        app.processEvents()
        assert w.canvas.project is project is w.viewport.project
        QTest.keyClick(ui.selector,Qt.Key.Key_Home)
        assert project==saved and len(ui.steps)==30
        validate(saved)
        w.clean=project.model_dump_json()
        return dict(parts=len(project.components),jumpers=len(project.wires),
                    nets=len(analyze(project).nets),steps=len(ui.steps),marked=len(project.assembly.completed))
