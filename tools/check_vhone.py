"""Opt-in native regression using a local, non-redistributed source image."""
import hashlib
from pathlib import Path
import sys
import time

# Transcribed from the unscaled drawing. L/R/T/B refer to source contact sides.
NETS = """R6.T C10.+ C6.T U2.6
C10.- C11.- C4.B C6.B U1.2 U1.4 C14.R C2.- Gain.B R7.B U2.3 U2.4 C7.- C8.B
R6.B C11.+ C4.T U1.6
J1 C1.L
C1.R R1.L
R1.R C14.L U1.3
U1.1 R2.L
R2.R C12.+
C12.- U1.8
U1.7 C2.+
U1.5 C3.L
C3.R R3.L
R3.R Gain.T C15.L
Gain.W C15.R C5.L
C5.R R7.T U2.2
U2.1 R5.L
R5.R C13.+
C13.- U2.8
U2.7 C7.+
U2.5 R4.T C9.+
R4.B C8.T
C9.- J2"""
EXPECTED = {frozenset(line.split()) for line in NETS.splitlines()}
VALUES = "10nf 47uf 100nf 100nf 220nf 100nf 47uf 100nf 470uf 220uf 100uf 10uf 10uf 100pf 470pf"
RESISTORS = "1k 1k 10k 10r 100r 47r 100k"


def contact(c,p):
    ref = c.reference
    if ref.startswith("J"):
        return ref
    x,y = c.pins[p]
    if ref.startswith("U"):
        return ref+"."+p
    if ref=="Gain":
        return ref+"."+{"end_a":"T","end_b":"B","wiper":"W"}[p]
    if c.kind=="polarized_capacitor":
        positive = c.functions[p]=="positive"
        assert c.functions[p] in ("positive","negative")
        assert positive == (x==min(a for a,b in c.pins.values()) if ref=="C9" else
                            y==min(b for a,b in c.pins.values()))
        return ref+("." + ("+" if positive else "-"))
    other = next(v for k,v in c.pins.items() if k!=p)
    dx,dy = x-other[0],y-other[1]
    return ref+"."+ (("R" if dx>0 else "L") if abs(dx)>abs(dy) else ("B" if dy>0 else "T"))


def check(session):
    from diyilc.source_checks import inspect_page
    parts,nets,issues = inspect_page(session,0)
    refs = {c.reference:c for c in parts.values()}
    assert len(parts)==len(refs)==27
    for prefix,values in (("C",VALUES),("R",RESISTORS)):
        for i,value in enumerate(values.split(),1):
            c = refs[prefix+str(i)]
            assert len(c.pins)==2 and c.value.lower()==value,c
    for u in ("U1","U2"):
        assert refs[u].value=="LM386" and set(refs[u].pins)==set("12345678")
    assert refs["Gain"].value=="10KA"
    assert not any(c.net_name=="HH" or c.state=="CONFIRMED" for c in session.candidates.values())
    groups = {frozenset(contact(parts[key],p) for key,p in n.evidence["terminals"]):n.net_name for n in nets}
    print(len(parts),"parts",len(nets),"net proposals",len(issues),"clarifications",flush=True)
    assert len(groups)==len(nets) and groups.keys()==EXPECTED,(groups.keys()-EXPECTED,EXPECTED-groups.keys())
    for pins,name in groups.items():
        assert name==("+9V" if "C10.+" in pins else "GND" if "C10.-" in pins else "")
    return refs


def run(path,folder):
    from PySide6.QtWidgets import QApplication,QPushButton
    from PySide6.QtCore import Qt,QProcess,QPoint,QTimer
    from PySide6.QtTest import QTest
    from diyilc.desktop import Window
    from diyilc.visual_ui import VisualWorkspace
    from diyilc.visual_exercise import wait_loaded
    from diyilc.schematic_import import source_reference
    from diyilc.model import save,load
    raw = path.read_bytes()
    assert hashlib.sha256(raw).hexdigest()=="50f1510cd2d183ba1f1fe8d803ea31ee32623c0fde58638a6fe67c8e1011e6c1"
    app = QApplication.instance() or QApplication([])
    window = Window()
    window.show()
    app.processEvents()
    old = window.build.selector.currentIndex()
    QTest.keyClick(window.build.selector,Qt.Key.Key_Home)
    source = source_reference(path,raw,"png","manual_assisted")
    dialog = VisualWorkspace(source,window.definitions,window)
    dialog.show()
    def click(key):
        QTest.mouseClick(dialog.findChild(QPushButton,key),Qt.MouseButton.LeftButton)
        app.processEvents()
    try:
        wait_loaded(dialog)
        click("trace.auto")
        start = time.monotonic()
        while dialog.process.state()!=QProcess.ProcessState.NotRunning and time.monotonic()-start<32:
            QTest.qWait(25)
        app.processEvents()
        print(dialog.status.text(),dialog.readiness.text(),flush=True)
        refs = check(dialog.session)
        click("trace.checked")
        click("trace.questions")
        for _ in range(27):
            if not dialog.tree.topLevelItemCount():
                break
            dialog.tree.setCurrentItem(dialog.tree.topLevelItem(0))
            click("visual.confirm")
        click("trace.checked")
        assert len(dialog.session.confirmed_components())==27,dialog.status.text()
        def generate():
            modal = QApplication.activeModalWidget()
            if hasattr(modal,"ack"):
                QTest.mouseClick(modal.ack,Qt.MouseButton.LeftButton,pos=QPoint(8,modal.ack.height()//2))
                QTest.mouseClick(modal.findChild(QPushButton,"import.generate"),Qt.MouseButton.LeftButton)
                if modal.isVisible():modal.reject()
        QTimer.singleShot(0,generate)
        click("visual.generate_provisional")
        assert dialog.project,dialog.status.text()
        window.project = dialog.project
        window.refresh()
        for mode in ("Schematic","2D Layout","3D Layout"):
            window.modes.setCurrentText(mode)
            app.processEvents()
            assert not window.grab().isNull()
        destination = folder/"reviewed.diyilc"
        save(window.project,destination)
        window.project = load(destination)
        window.refresh()
        snapshot = window.project.model_dump(mode="json")
        QTest.keyClick(window.build.selector,Qt.Key.Key_End)
        app.processEvents()
        assert window.project.model_dump(mode="json")==snapshot==dialog.project.model_dump(mode="json")
        nets = window.project.imported_schematic.ir.nets
        actual = {frozenset(contact(refs[p.reference],p.pin) for p in n.pins) for n in nets}
        assert actual==EXPECTED,(actual-EXPECTED,EXPECTED-actual)
        print("Reviewed source partition, provisional layouts, save/reopen and mode switch passed")
    finally:
        dialog.reject()
        window.build.selector.setCurrentIndex(old)
        window.clean = window.project.model_dump_json()
        window.close()
        app.processEvents()


if __name__=="__main__":
    import tempfile
    with tempfile.TemporaryDirectory(dir="build") as directory:
        run(Path(sys.argv[1]),Path(directory))
