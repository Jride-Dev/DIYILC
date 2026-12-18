"""A non-modal checklist alongside the existing VTK project."""
from pathlib import Path
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QTreeWidget,
    QTreeWidgetItem, QMessageBox, QFormLayout, QDialogButtonBox, QLineEdit, QCheckBox, QFileDialog, QPlainTextEdit)
from . import readiness as rd


class EvidenceDialog(QDialog):
    def __init__(self,p,ref,parent):
        super().__init__(parent)
        self.setWindowTitle("Review actual part • "+ref)
        self.p,self.ref=p,ref
        b=p.assembly.board
        if ref=="@board":
            description=f"{b.columns} × {b.rows} isolated pads, {b.pitch} mm pitch, {b.hole} mm holes, {b.thickness} mm thick. Check material and mounting."
        elif ref=="@wire":
            sizes=sorted({f"{w.conductor_mm:.2f} mm conductor, {w.insulation_mm:g} mm OD, {w.insulation_material}" for w in p.wires.values()})
            description="Check voltage suitability, insulation, gauge and clearance. "+", ".join(sizes)
        else:
            s=rd.SHAPES[b.packages[ref]]
            description=f"{ref} • {s.name} • {s.size} mm\n"+", ".join(f"{k} at ({x*2.54:g}, {y*2.54:g}) mm" for k,(x,y) in s.holes.items())
        form=QFormLayout(self)
        form.addRow(QLabel(description,wordWrap=True))
        self.name=QLineEdit()
        self.name.setPlaceholderText("Part number, material or stock and evidence source")
        form.addRow("Actual item",self.name)
        self.rating=QLineEdit()
        self.stress=QLineEdit()
        u=rd.unit(p,ref)
        if u:
            form.addRow("Part rating ("+u+")",self.rating)
            form.addRow("Expected maximum ("+u+")",self.stress)
        old=b.reviews.get(ref)
        if old and rd.valid_review(p,ref):
            self.name.setText(old.description)
            if u:
                self.rating.setText(str(old.rating))
                self.stress.setText(str(old.stress))
        self.fields={}
        if ref in b.packages:
            for k,title in (("manufacturer","Manufacturer"),("part_number","Part number"),
                            ("datasheet","Datasheet or reference"),("mounting","Mounting")):
                field=QLineEdit()
                if old and rd.valid_review(p,ref):field.setText(getattr(old,k))
                self.fields[k]=field
                form.addRow(title,field)
            if b.packages[ref] in rd.VARIANTS:
                for field,value in (("part_number",b.packages[ref]),("manufacturer","Texas Instruments")):
                    self.fields[field].setText(value)
                    self.fields[field].setReadOnly(True)
                if not self.fields["datasheet"].text():self.fields["datasheet"].setText(rd.TI)
            self.dimensions=QLineEdit(" × ".join(map(str,s.size)))
            form.addRow("Body W × D × H (mm)",self.dimensions)
        self.check=QCheckBox("I checked these dimensions, orientation, fit and requirements against the actual item.")
        form.addRow(self.check)
        self.error=QLabel("Leave this open if the operating conditions or part details are unknown.",wordWrap=True)
        form.addRow(self.error)
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Save|QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.submit)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    def submit(self):
        if not self.check.isChecked():
            self.error.setText("Verify the actual part before recording a review.")
            return
        try:
            values=[float(w.text()) for w in (self.rating,self.stress)] if rd.unit(self.p,self.ref) else []
            self.entry=rd.evidence(self.p,self.ref,self.name.text(),*values)
            if self.fields:
                size=tuple(float(x.strip()) for x in self.dimensions.text().replace("×","x").split("x"))
                key=self.p.assembly.board.packages[self.ref]
                if size!=rd.SHAPES[key].size:
                    raise ValueError("Dimensions differ. Choose a matching footprint before recording this part.")
                self.entry.package=key
                self.entry.dimensions=size
                for k,field in self.fields.items():setattr(self.entry,k,field.text().strip())
            self.accept()
        except ValueError as exc:self.error.setText(str(exc))


class Inspector(QDialog):
    def __init__(self,w):
        super().__init__(w)
        self.w=w
        self.setWindowTitle("Construction readiness")
        self.resize(680,740)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setObjectName("construction.readiness")
        layout=QVBoxLayout(self)
        self.head=QLabel(wordWrap=True)
        self.head.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.head)
        self.tree=QTreeWidget()
        self.tree.setHeaderLabels(["Review item","Status","Next action"])
        self.tree.setColumnWidth(0,230)
        self.tree.setColumnWidth(1,212)
        layout.addWidget(self.tree,1)
        self.details=QPlainTextEdit()
        self.details.setReadOnly(True)
        self.details.setMaximumHeight(128)
        layout.addWidget(self.details)
        for line in (("Focus issue","Show source","Show 3D location","Show technical details"),
                     ("Record part","Choose package","Compare reference","Review layout")):
            row=QHBoxLayout()
            layout.addLayout(row)
            for title in line:
                button=QPushButton(title)
                button.clicked.connect(lambda checked=False,t=title:self.action(t))
                row.addWidget(button)
        self.primary=QPushButton()
        self.primary.setStyleSheet("background:#11746f;padding:9px;color:white;font-weight:bold")
        self.primary.clicked.connect(lambda:self.action(self.current.action))
        layout.addWidget(self.primary)
        self.tree.currentItemChanged.connect(self.choose)
        self.tree.itemDoubleClicked.connect(lambda *_:self.action(self.current.action))
        self.current=None
        self.saved_colors=[]
        self.reload()

    def reload(self):
        self.p=self.w.project
        self.signature=self.p.model_dump_json()
        self.rows=rd.inspect(self.p)
        self.head.setText(rd.summary(self.rows))
        self.tree.clear()
        self.items=[]
        for group in (rd.SOURCE,rd.PARTS,rd.BOARD,rd.ROUTES,rd.MECH,rd.GUIDE):
            parent=QTreeWidgetItem(self.tree,[group])
            parent.setFlags(parent.flags() & ~Qt.ItemFlag.ItemIsSelectable)
            for idx,x in enumerate(self.rows):
                if x.section!=group:continue
                item=QTreeWidgetItem(parent,[x.item,x.status,x.action])
                item.setData(0,Qt.ItemDataRole.UserRole,idx)
                item.setToolTip(0,x.message)
                from PySide6.QtGui import QColor
                item.setForeground(0,QColor({rd.BLOCK:"#ff907e",rd.REVIEW:"#ffc36c",rd.INFO:"#75dec9"}[x.severity]))
                self.items.append((x,item))
            parent.setExpanded(True)
        self.tree.setCurrentItem(next((item for x,item in self.items if x.severity!=rd.INFO),self.items[0][1]))

    def choose(self,item,*_):
        if not item or not item.parent():return
        self.current=self.rows[item.data(0,Qt.ItemDataRole.UserRole)]
        x=self.current
        self.primary.setText(x.action+"  •  "+x.item)
        self.details.setPlainText(x.severity+" • "+x.section+"\n"+x.message+"\n"+x.evidence+
            ("\nHighlight shows related geometry only. Check the original mark." if x.section==rd.SOURCE and x.candidate else ""))
        if self.p is self.w.project and self.signature==self.p.model_dump_json():self.focus_issue(False)

    def reset_colors(self):
        for actor,color in self.saved_colors:actor.GetProperty().SetColor(*color)
        self.saved_colors=[]

    def focus_issue(self,zoom):
        x=self.current
        w=self.w
        view=w.viewport
        self.reset_colors()
        owner=x.owner
        wire=self.p.wires.get(owner)
        group=[wire.source.component_id,wire.destination.component_id] if wire else []
        w.build.camera("wire" if wire or x.section==rd.ROUTES else "iso")
        w.select(owner or None)
        if not owner and x.section in (rd.BOARD,rd.MECH):
            for actor in view.board_actors[:2]:
                self.saved_colors.append((actor,actor.GetProperty().GetColor()))
                actor.GetProperty().SetColor(.85,.48,.12)
        if zoom and owner:
            points=self.p.wire_path(wire) if wire else [self.p.components[owner].position] if owner in self.p.components else []
            if points:
                bounds=[n for axis in zip(*points) for n in (min(axis)-12,max(axis)+12)]
                view.renderer.ResetCamera(*bounds)
        view.highlight(owner or None,group)
        if not owner and x.candidate:self.details.appendPlainText("No exact physical match. Use Show source to inspect the mark.")

    def done(self,result):
        self.reset_colors()
        self.w.viewport.draw()
        super().done(result)

    def commit(self,candidate):
        self.reset_colors()
        self.w.snapshot()
        self.w.project=candidate
        self.w.refresh()
        self.reload()

    def source(self):
        ir=self.p.imported_schematic.ir
        if not ir.visual_review:
            self.w.build.details()
            return
        from .visual_ui import VisualWorkspace
        dialog=VisualWorkspace(ir.source,self.w.definitions,self.w,ir.visual_review)
        key=self.current.candidate
        def locate():
            if dialog.closed or not key:return
            if not dialog.frames:
                QTimer.singleShot(120,dialog,locate)
                return
            c=dialog.session.candidates.get(key)
            if not c:return
            if dialog.page.value()!=c.page+1:
                dialog.page.setValue(c.page+1)
                QTimer.singleShot(150,dialog,locate)
                return
            dialog.filter.setCurrentIndex(1)
            dialog.select_candidate(key)
            dialog.redraw()
        QTimer.singleShot(120,dialog,locate)
        for keyname in ("visual.generate","visual.generate_provisional","visual.perfboard"):
            dialog.findChild(QPushButton,keyname).hide()
        button=QPushButton("Apply review to existing board")
        dialog.layout().addWidget(button)
        def apply():
            p=self.p.model_copy(deep=True)
            try:rd.apply_source(p,dialog.session)
            except (ValueError,KeyError) as exc:
                QMessageBox.warning(dialog,"Review changed",str(exc))
                return
            dialog.project=p
            dialog.accept()
        button.clicked.connect(apply)
        if dialog.exec() and dialog.project:self.commit(dialog.project)

    def action(self,title):
        if self.p is not self.w.project:
            self.close()
            return
        if self.signature!=self.p.model_dump_json():
            self.reload()
            return
        x=self.current
        try:
            if title in ("Focus issue","Show 3D location","Preview layout"):
                self.focus_issue(title=="Focus issue")
                self.close()
            elif title in ("Show source","Review detection"):self.source()
            elif title=="Show technical details":
                QMessageBox.information(self,"Evidence and corrections",self.details.toPlainText()+"\n"+"\n".join(self.p.assembly.board.audit[-20:]))
            elif title=="Show comparison":self.w.build.details()
            elif title=="Compare reference":
                name,_=QFileDialog.getOpenFileName(self,"Choose a separate electrical transcription","","References (*.json *.xml *.net *.kicad_sch)")
                if not name:return
                p=self.p.model_copy(deep=True)
                rd.record(p,"@reference",rd.read_reference(p,Path(name)))
                self.commit(p)
            elif title=="Record part":
                if x.section not in (rd.PARTS,rd.MECH) or x.item=="Final inspection":
                    self.details.appendPlainText("Select a part, board stock or hookup wire first.")
                    return
                dialog=EvidenceDialog(self.p,x.item,self)
                if dialog.exec():
                    p=self.p.model_copy(deep=True)
                    rd.record(p,x.item,dialog.entry)
                    self.commit(p)
            elif title=="Preview routes":
                self.close()
                self.w.build.rebuild()
            else:
                self.close()
                self.w.build.plan_board(x.item if x.section==rd.PARTS else None)
        except (KeyError,ValueError,OSError) as exc:QMessageBox.warning(self,"Review required",str(exc))
