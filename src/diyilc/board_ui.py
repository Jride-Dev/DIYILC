"""Shared package and perfboard review. The original project stays untouched until Apply."""
from PySide6.QtCore import Qt,QThread,Signal
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QComboBox,QPushButton,
    QLabel,QTableWidget,QTableWidgetItem,QCheckBox,QAbstractItemView)
from . import board
from .board_parts import SHAPES,definition,mapping,options,VARIANTS
from .model import Project
from .viewport import Viewport


def show_bom(window):
    dialog=QDialog(window)
    dialog.setWindowTitle("Parts and board materials")
    dialog.resize(1050,550)
    layout=QVBoxLayout(dialog)
    p=window.project
    state=p.assembly.board
    count=len(state.packages)
    changed=board.fingerprint(p)!=state.fingerprint
    from .readiness import valid_review
    remaining=sum(not valid_review(p,r) for r in state.packages)
    layout.addWidget(QLabel(f"{count} electrically identified  •  {count} package selections  •  "+
        ("Review changed layout" if changed else f"{remaining} require fit and rating checks")))
    table=QTableWidget(0,6)
    table.setHorizontalHeaderLabels(["References","Family","Value / length","Qty","Selected package","Evidence and open checks"])
    table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    for i,row in enumerate(board.bom(p)):
        table.insertRow(i)
        for j,text in enumerate(row):
            item=QTableWidgetItem(text)
            item.setToolTip(text)
            table.setItem(i,j,item)
    table.resizeColumnsToContents()
    table.setColumnWidth(5,370)
    table.resizeRowsToContents()
    layout.addWidget(table)
    layout.addWidget(QLabel("Wire lengths follow the actual paths. Allow for preparation and verify ratings before purchase."))
    dialog.exec()


class Worker(QThread):
    message=Signal(str)

    def __init__(self,parent,fn):
        super().__init__(parent)
        self.fn=fn
        self.result=None
        self.error=""

    def progress(self,text,i,total):
        if self.isInterruptionRequested():
            raise InterruptedError("Planning cancelled. Original layout retained.")
        if total:self.message.emit(f"{text}  {i+1}/{total}")

    def run(self):
        try:
            self.result=self.fn(self.progress)
        except Exception as exc:
            self.error=str(exc)


class Planner(QDialog):
    def __init__(self,ir,parent=None,original=None):
        super().__init__(parent)
        self.ir=ir
        self.original=original
        self.project=self.candidate=self.worker=None
        self.setWindowTitle("How do you want to build this?")
        self.resize(1130,720)
        layout=QVBoxLayout(self)
        bar=QHBoxLayout()
        layout.addLayout(bar)
        bar.addWidget(QLabel("Construction method"))
        self.method=QComboBox()
        self.method.addItem("Isolated perfboard")
        for other in ("Stripboard","Turret board","Eyelet board","Point-to-point","PCB"):
            self.method.addItem(other+" • unavailable")
            self.method.model().item(self.method.count()-1).setEnabled(False)
        bar.addWidget(self.method)
        self.stock=QComboBox()
        for w,h in ((42,26),(24,16),(54,26),(64,26)):
            self.stock.addItem(f"{w} × {h} holes   {2.54*w:.2f} × {2.54*h:.2f} mm",(w,h))
        bar.addWidget(self.stock)
        bar.addWidget(QLabel("2.54 mm pitch   •   1 mm drill   •   1.6 mm board"))
        split=QHBoxLayout()
        layout.addLayout(split,1)
        self.parts=QTableWidget(len(ir.components),3)
        self.parts.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.parts.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.parts.setHorizontalHeaderLabels(["Ref","Source value","Choose the part you intend to use"])
        self.parts.setColumnWidth(0,70)
        self.parts.setColumnWidth(1,100)
        self.parts.horizontalHeader().setStretchLastSection(True)
        split.addWidget(self.parts,5)
        self.view=Viewport()
        split.addWidget(self.view,6)
        self.info=QLabel(wordWrap=True)
        self.info.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.info)
        self.review=QCheckBox("I checked the source, polarity, pin order, mounting, thermal spacing and wire clearances. Record ratings in Construction readiness.")
        self.review.setEnabled(not ir.issues and (ir.source.recognition=="structured" or bool(ir.visual_review and not ir.visual_review.unresolved_count())))
        layout.addWidget(self.review)
        self.keep=QCheckBox("Keep existing placements and routes. Clear to preview a complete replacement of manual edits.")
        self.keep.setVisible(bool(original))
        self.keep.setChecked(bool(original))
        layout.addWidget(self.keep)
        self.status=QLabel("Preview only. Unresolved sources and device choices cannot unlock instructions.",wordWrap=True)
        layout.addWidget(self.status)
        actions=QHBoxLayout()
        layout.addLayout(actions)
        self.preview=QPushButton("Plan and preview board")
        self.preview.setObjectName("board.preview")
        self.apply=QPushButton("Use this layout")
        self.apply.setObjectName("board.apply")
        self.apply.setEnabled(False)
        self.cancel=QPushButton("Cancel")
        for b in (self.preview,self.apply,self.cancel):actions.addWidget(b)
        self.preview.clicked.connect(self.start)
        self.apply.clicked.connect(self.commit)
        self.cancel.clicked.connect(self.reject)
        self.choices={}
        old=original.assembly.board if original else None
        if old:
            self.stock.setCurrentText(next((self.stock.itemText(i) for i in range(self.stock.count())
                if tuple(self.stock.itemData(i))==(old.columns,old.rows)),""))
        for row,(ref,c) in enumerate(ir.components.items()):
            self.parts.setItem(row,0,QTableWidgetItem(ref))
            self.parts.setItem(row,1,QTableWidgetItem(c.value_text or c.kind))
            combo=QComboBox()
            self.choices[ref]=combo
            keys=options(c)
            if not keys or len(c.pins)==8 and keys[0] not in VARIANTS:
                combo.addItem("Choose chip version…" if keys else "Unsupported footprint",None)
            for k in keys:combo.addItem(SHAPES[k].name,k)
            if old:combo.setCurrentIndex(combo.findData(old.packages.get(ref)))
            self.parts.setCellWidget(row,2,combo)
            combo.currentIndexChanged.connect(lambda i,r=row:self.changed(r))
        self.parts.currentCellChanged.connect(lambda r,*_:self.show_part(r))
        self.stock.currentIndexChanged.connect(self.reset_review)
        self.keep.toggled.connect(self.reset_review)
        self.review.toggled.connect(self.invalidate)
        self.parts.selectRow(0)

    def invalidate(self,*args):
        self.candidate=None
        self.apply.setEnabled(False)

    def reset_review(self,*args):
        self.review.setChecked(False)
        self.invalidate()

    def changed(self,row):
        self.reset_review()
        self.parts.selectRow(row)
        self.show_part(row)

    def show_part(self,row):
        if row<0:return
        self.invalidate()
        ref=self.parts.item(row,0).text()
        c=self.ir.components[ref]
        key=self.choices[ref].currentData()
        if not key:
            self.info.setText(ref+" • Choose the physical version of the chip. DIP is an assumption until checked." if options(c)
                              else ref+" • No supported footprint. Use Expert review for a conceptual layout.")
            self.view.sync(Project(),None)
            return
        try:
            d=definition(c,key)
            sample=Project()
            part=sample.add(ref,d,0,0)
            if c.kind=="resistor":part.properties["resistance_ohms"]=c.normalized_value or 0
            self.view.sync(sample,None)
            self.view.fit(True)
            pins=", ".join(f"{p} → {q}" for p,q in mapping(c,key).items())
            size=" × ".join(f"{x:g}" for x in d.dimensions)
            holes=", ".join(f"{q} ({x:g}, {y:g})" for q,(x,y,z) in d.terminals.items())
            self.info.setText(f"{ref}  •  {d.name}  •  {size} mm  •  {len(d.terminals)} pins  •  {pins}\nLocal holes in mm  {holes}\n{d.dimension_source}")
        except ValueError as exc:self.info.setText(str(exc))

    def start(self):
        if self.worker:return
        self.invalidate()
        choices={ref:combo.currentData() for ref,combo in self.choices.items()}
        for ref,key in choices.items():
            if not key:
                self.status.setText(ref+" needs a supported package selection.")
                return
        cols,rows=self.stock.currentData()
        reviewed=self.review.isChecked()
        keep=self.original if self.keep.isChecked() else None
        def task(progress):
            if getattr(self,"rerouting",False):
                return board.reroute(self.original,progress)
            if keep:
                return board.refit(keep,choices,cols,rows,reviewed,progress)
            return board.build(self.ir,choices,cols,rows,reviewed,progress)
        self.controls(False)
        self.worker=Worker(self,task)
        self.worker.message.connect(self.status.setText)
        self.worker.finished.connect(self.finished_plan)
        self.worker.start()

    def controls(self,enabled):
        self.preview.setEnabled(enabled)
        if getattr(self,"rerouting",False):
            self.apply.setText("Replace existing jumper bends")
            enabled=False
        for widget in (self.parts,self.stock,self.keep):widget.setEnabled(enabled)
        self.review.setEnabled(enabled and not self.ir.issues and (self.ir.source.recognition=="structured" or bool(self.ir.visual_review and not self.ir.visual_review.unresolved_count())))

    def finished_plan(self):
        job=self.worker
        self.worker=None
        self.controls(True)
        job.deleteLater()
        if job.error or job.isInterruptionRequested():
            self.status.setText(job.error or "Cancelled")
            return
        self.candidate=job.result
        self.view.sync(job.result,None)
        self.view.fit(True)
        a=job.result.assembly
        self.info.setText("  •  ".join(a.board.checks))
        from .readiness import summary,inspect
        self.status.setText(("Provisional • "+summary(inspect(job.result))+" Open Construction readiness after applying.") if a.warnings else
            f"{len(a.instructions)} unpowered steps. Check real hardware independently.")
        self.apply.setEnabled(True)

    def commit(self):
        if self.candidate:
            self.project=self.candidate
            self.accept()

    def reject(self):
        if self.worker:
            self.worker.requestInterruption()
            self.status.setText("Stopping planning…")
            return
        super().reject()

    def done(self,result):
        if self.worker:
            self.worker.requestInterruption()
            return
        self.view.Finalize()
        super().done(result)
