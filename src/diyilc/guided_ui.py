"""Guided presentation over the shared inspector, board and visual evidence."""
import base64
from PySide6.QtCore import Qt,QRectF,QTimer
from PySide6.QtGui import QColor,QPen,QPainterPath,QPixmap,QTransform
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QComboBox,
    QTreeWidget,QTreeWidgetItem,QMessageBox,QStackedWidget,QWidget,QGraphicsView,QCheckBox)
from . import guided as g,readiness as rd,board
from .board_parts import SHAPES,VARIANTS,definition
from .assembly import address
from .model import Project
from .readiness_ui import EvidenceDialog
from .viewport import Viewport
from .visual_ui import SourceView,VisualWorkspace

ACCENT="color:#75e2ce;font-weight:600"
PRIMARY="background:#11746f;color:white;font-weight:600;padding:8px"


def label(layout,style=""):
    w=QLabel(wordWrap=True)
    w.setTextFormat(Qt.TextFormat.PlainText)
    w.setStyleSheet(style)
    layout.addWidget(w)
    return w


def button(row,title,callback,primary=False):
    b=QPushButton(title)
    b.setAutoDefault(False)
    if primary:b.setStyleSheet(PRIMARY)
    b.clicked.connect(lambda:callback())
    row.addWidget(b)
    return b


def line(box):
    row=QHBoxLayout()
    box.addLayout(row)
    return row


class Crop(SourceView):
    def mousePressEvent(self,event):
        QGraphicsView.mousePressEvent(self,event)

    def show_mark(self,frame,marks):
        scene=self.scene()
        scene.clear()
        pix=QPixmap()
        if not pix.loadFromData(base64.b64decode(frame["original_png"])):return
        item=scene.addPixmap(pix)
        item.setTransform(QTransform.fromScale(frame["width"]/pix.width(),frame["height"]/pix.height()))
        scene.setSceneRect(item.sceneBoundingRect())
        c=marks[0]
        x,y,w,h=c.bounds
        point=c.points[0] if c.points else (x+w/2,y+h/2)
        radius=max(7,c.evidence.get("line_thickness_pixels",2)*5)
        self.region=QRectF(point[0]-radius,point[1]-radius,radius*2,radius*2)
        if c.category=="component":self.region=QRectF(x,y,w,h)
        colors=("#1674eb","#d86214","#8b41bd")
        for mark in marks:
            paths=mark.evidence.get("incident_source_segments") or mark.evidence.get("source_segments") or [mark.points]
            for i,pts in enumerate(paths):
                if not pts:continue
                path=QPainterPath()
                path.moveTo(*pts[0])
                for pt in pts[1:]:path.lineTo(*pt)
                color=QColor(colors[i%3])
                color.setAlpha(152)
                scene.addPath(path,QPen(color,2.3))
                if mark.category=="path":self.region=self.region.united(path.boundingRect().adjusted(-1,-1,1,1))
        scene.addEllipse(self.region,QPen(QColor("#ed3864"),1.8))
        margin=max(60,6*radius)
        self.region=self.region.adjusted(-margin,-margin,margin,margin)
        self.fitInView(self.region,Qt.AspectRatioMode.KeepAspectRatio)


class Guided(QDialog):
    def __init__(self,w):
        super().__init__(w)
        self.w=w
        self.setWindowTitle("Resolve build questions")
        self.resize(1140,780)
        self.setObjectName("guided.review")
        self.reader=None
        self.finished_view=False
        self.marker=None
        root=QVBoxLayout(self)
        root.setContentsMargins(18,16,18,16)
        self.progress=label(root,ACCENT+";font-size:12pt")
        row=line(root)
        self.tree=QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setFixedWidth(308)
        self.tree.setIndentation(15)
        self.tree.setStyleSheet("QTreeWidget::item {padding:5px} QTreeWidget::item:selected {background:#166360}")
        row.addWidget(self.tree)
        body=QVBoxLayout()
        row.addLayout(body,1)
        self.title=label(body,"font-size:16pt;font-weight:600")
        self.explain=label(body)
        controls=line(body)
        self.part=QComboBox()
        self.package=QComboBox()
        self.overlap=QComboBox()
        for combo in (self.part,self.package,self.overlap):controls.addWidget(combo)
        self.stack=QStackedWidget(self)
        self.stack.setMinimumHeight(285)
        self.view=Viewport()
        self.crop=Crop()
        self.stack.addWidget(self.view)
        self.stack.addWidget(self.crop)
        body.addWidget(self.stack,1)
        tools=line(body)
        self.toggle=button(tools,"Source",self.toggle_source)
        self.board_button=button(tools,"On the board",self.placed)
        button(tools,"−",lambda:self.zoom(.8))
        button(tools,"+",lambda:self.zoom(1.25))
        button(tools,"Fit",self.fit)
        self.detail=label(body,ACCENT)
        self.notice=label(body,"color:#ffc774")
        self.actions=line(body)
        self.yes=button(self.actions,"Choose this package",self.accept_choice,True)
        self.record=button(self.actions,"Record actual part",self.record_part)
        self.no=button(self.actions,"Different connection",lambda:self.technical(edit=True))
        self.skip=button(self.actions,"Not sure",self.defer)
        self.batch=QCheckBox("Use this footprint for the entire group. Check actual ratings individually.")
        body.addWidget(self.batch)
        nav=line(root)
        self.back=button(nav,"Previous",lambda:self.move_by(-1))
        self.forward=button(nav,"Next",lambda:self.move_by(1))
        self.all_marks=QCheckBox("Show automatic decisions")
        self.all_marks.toggled.connect(self.filter_marks)
        nav.addWidget(self.all_marks)
        nav.addStretch()
        button(nav,"Technical details",self.technical)
        button(nav,"Save progress",self.save)
        button(nav,"Close",self.reject)
        self.tree.currentItemChanged.connect(self.selected)
        self.part.currentIndexChanged.connect(self.part_changed)
        self.package.currentIndexChanged.connect(self.preview)
        self.overlap.currentIndexChanged.connect(self.placed)
        self.initial=True
        QTimer.singleShot(0,self,self.start)

    def start(self):
        self.resize(1140,780)
        try:
            candidate=g.auto_review(self.w.project)
            if candidate is not self.w.project:self.commit(candidate,False)
        except (ValueError,KeyError) as exc:self.notice.setText(str(exc))
        self.refresh(self.w.project.assembly.board.review_position)
        self.initial=False

    def commit(self,candidate,refresh=True):
        if candidate is not self.w.project:
            self.w.snapshot()
            self.w.project=candidate
            self.w.refresh()
        if refresh:self.refresh(self.q.token)

    def refresh(self,token=""):
        self.p=self.w.project
        self.b=self.p.assembly.board
        self.ir=self.p.imported_schematic.ir
        self.v=self.ir.visual_review
        self.rows=rd.inspect(self.p)
        self.questions=g.questions(self.p,self.rows)
        auto=sum(bool(c.evidence.get("guided_review",{}).get("automatic")) for c in self.v.candidates.values()) if self.v else 0
        self.tree.blockSignals(True)
        self.tree.clear()
        self.nodes=[]
        remaining=[sum(x.stage==i and not x.done for x in self.questions) for i in range(3)]
        self.progress.setText(f"{sum(remaining)} review tasks left    •    {auto} marks explained by existing evidence    •    {len(self.p.components)} parts")
        for index,stage in enumerate(g.STAGES):
            parent=QTreeWidgetItem(self.tree,[str(index+1)+"   "+stage+(f"  ({remaining[index]})" if index<3 else "")])
            parent.setFlags(parent.flags() & ~Qt.ItemFlag.ItemIsSelectable)
            parent.setForeground(0,QColor("#75e2ce"))
            for i,q in enumerate(self.questions):
                if q.stage!=index:continue
                text=q.title
                if q.action=="mark":text+=f"  ·  {i+1}"
                if q.action=="part":text+=f"  ·  {len(q.keys)}"
                item=QTreeWidgetItem(parent,[("✓  " if q.done else "•  ")+text])
                item.setData(0,Qt.ItemDataRole.UserRole,i)
                self.nodes.append(item)
            parent.setExpanded(True)
        self.tree.blockSignals(False)
        first=next(i for i,q in enumerate(self.questions) if not q.done)
        selected=next((i for i,q in enumerate(self.questions) if q.token==token),first)
        self.tree.setCurrentItem(self.nodes[selected])
        self.filter_marks()

    def filter_marks(self,*_):
        for item,q in zip(self.nodes,self.questions):
            automatic=q.action=="mark" and q.done and all(
                self.v.candidates[k].evidence.get("guided_review",{}).get("automatic") for k in q.keys)
            item.setHidden(bool(automatic and not self.all_marks.isChecked() and q!=self.q))
        self.back.setEnabled(any(not n.isHidden() for n in self.nodes[:self.i]))

    def selected(self,item,*_):
        if not item or not item.parent():return
        self.i=item.data(0,Qt.ItemDataRole.UserRole)
        self.q=q=self.questions[self.i]
        if not self.initial:self.b.review_position=q.token
        self.filter_marks()
        self.forward.setEnabled(self.i+1<len(self.questions))
        self.notice.clear()
        self.detail.clear()
        self.batch.setChecked(False)
        self.clear_signs()
        self.focus_keys=[]
        self.marks=[]
        self.title.setText(q.title)
        self.stack.setCurrentWidget(self.view)
        self.yes.setEnabled(True)
        self.yes.show()
        self.toggle.hide()
        self.board_button.hide()
        for w in (self.no,self.skip,self.batch,self.record,self.part,self.package,self.overlap):w.hide()
        if q.action=="mark":self.source_question()
        elif q.action=="part":
            self.part.show()
            self.package.show()
            self.part.blockSignals(True)
            self.part.clear()
            for ref in q.keys:
                c=self.ir.components[ref]
                self.part.addItem(("✓ " if rd.valid_review(self.p,ref) else "")+ref+"  "+c.value_text,ref)
            if self.b.review_part in q.keys:
                self.part.setCurrentIndex(self.part.findData(self.b.review_part))
            self.part.blockSignals(False)
            self.part_changed()
        else:self.physical()

    def source_question(self):
        self.marks=[self.v.candidates[k] for k in self.q.keys]
        c=self.marks[0]
        nearby=sorted((dist2(c,part),part.reference) for part in self.v.confirmed_components().values() if part.page==c.page)
        self.detail.setText("Nearby   "+"   ·   ".join(ref for _,ref in nearby[:4])+"    •    Drag to pan or scroll to zoom")
        self.skip.setText("Not sure")
        self.skip.show()
        self.no.show()
        self.no.setText("Review another interpretation")
        if len(self.marks)>1:
            self.title.setText("Is this the supply arrow?")
            self.explain.setText("The tip and two short strokes may be one symbol. Check whether they mark the supply or lead to other wires.")
            self.yes.setText("Yes, one supply symbol")
            self.choice="Symbol only"
        elif c.category=="path" and g.symbol_at(self.v,c):
            a=g.symbol_at(self.v,c)
            label="ground" if a["domain"]=="signal_ground" else "the labeled supply"
            self.title.setText("Does this line end at "+label+"?")
            self.explain.setText("Check the short line and symbol below the part. Confirm only if this is the existing connection and no wire continues.")
            self.yes.setText("Yes, existing symbol")
            self.choice="Symbol only"
        elif c.category in ("junction","crossing"):
            self.title.setText("Do these wires connect here?")
            self.explain.setText("The ring marks the meeting point. A dot can mean these wires share a connection. Changing the wiring requires the source editor.")
            self.yes.setText("Yes, existing connection")
            self.no.setText("No or different • edit paths")
            self.choice="Existing branch"
        else:
            self.title.setText("What does this mark represent?")
            self.explain.setText("Check the surrounding drawing. Use the source editor to change parts or wires.")
            self.yes.hide()
        record=c.evidence.get("guided_review")
        self.notice.setText(("Already covered by confirmed paths, a filled dot and your reference." if record["automatic"]
                            else "Answer saved. Choose Not sure to reopen.") if record else "Open • No change to electrical connections")
        self.show_crop()

    def show_crop(self):
        if self.finished_view or not self.marks:return
        self.stack.setCurrentWidget(self.crop)
        if not self.reader:
            self.reader=VisualWorkspace(self.ir.source,self.w.definitions,self,self.v)
        page=self.marks[0].page
        if page in self.reader.frames:
            self.crop.show_mark(self.reader.frames[page],self.marks)
        else:
            self.crop.scene().clear()
            self.crop.scene().addText("Opening original page…")
            if not self.reader.process or self.reader.process.state().value==0:
                if self.reader.page.value()!=page+1:self.reader.page.setValue(page+1)
                elif self.reader.process:
                    self.notice.setText("Page unavailable. Use Technical details to review the original.")
                    return
            QTimer.singleShot(170,self,self.wait_crop)

    def wait_crop(self):
        if self.stack.currentWidget()==self.crop:self.show_crop()

    def toggle_source(self):
        if self.stack.currentWidget()==self.crop:self.placed()
        else:self.show_crop()

    def move_by(self,d):
        for i in range(self.i+d,len(self.nodes) if d>0 else -1,d):
            if not self.nodes[i].isHidden():
                self.tree.setCurrentItem(self.nodes[i])
                break

    def part_changed(self,*_):
        ref=self.part.currentData()
        if not ref:return
        self.ref=ref
        if not self.initial:self.b.review_part=ref
        c=self.ir.components[ref]
        self.focus_keys=[self.p.imported_schematic.component_ids[ref]]
        key=c.properties.get("visual_candidate")
        self.marks=[self.v.candidates[key]] if self.v and key in self.v.candidates else []
        self.toggle.setVisible(bool(self.marks))
        self.board_button.show()
        self.package.blockSignals(True)
        self.package.clear()
        for k in g.compatible(self.p,ref):self.package.addItem(SHAPES[k].name,k)
        self.package.setCurrentIndex(self.package.findData(self.b.packages[ref]))
        self.package.blockSignals(False)
        self.title.setText("Choose your "+("LM386 chip" if c.value_text.upper().startswith("LM386") else self.q.title.lower()))
        self.skip.show()
        self.skip.setText("I don’t know yet")
        self.yes.setText("Choose this package")
        self.record.show()
        self.batch.setVisible(len(self.q.keys)>1)
        self.batch.setChecked(False)
        self.explain.setText("Choose the version you have. Use the list to inspect another part in the group. Verify actual ratings separately.")
        if c.kind=="potentiometer":
            v=c.normalized_value
            value=(f"{v/1000:g} kΩ" if v>=1000 else f"{v:g} Ω") if v is not None else "unknown"
            self.explain.setText(f"Resistance {value}   •   Original marking {c.value_text}   •   "+
                c.properties.get("taper_convention","Taper convention not verified")+
                "\nThe response letter depends on the maker. Check the mounting and shaft separately.")
        self.preview()

    def preview(self,*_):
        key=self.package.currentData()
        if not key:return
        ref=self.ref
        c=self.ir.components[ref]
        d=definition(c,key)
        self.clear_signs()
        sample=Project()
        part=sample.add(ref,d,0,0)
        if c.kind=="resistor":part.properties["resistance_ohms"]=c.normalized_value or 0
        self.stack.setCurrentWidget(self.view)
        self.view.sync(sample,None)
        self.view.fit(True)
        holes=SHAPES[key].holes
        pitch=max(x for x,y in holes.values())-min(x for x,y in holes.values())
        size=" × ".join(f"{i:g}" for i in d.dimensions)
        note=f"{size} mm   •   {len(holes)} pins"
        if pitch:note+=f"   •   {pitch*2.54:g} mm across leads"
        if len(holes)==8:note+="   •   Dot marks pin 1"
        if key in g.VARIANTS:note+="\nTI body and pin functions documented. Check formed leads and height."
        if c.kind=="polarized_capacitor":
            note+="\nStripe marks − on this model. Compare with the source and your actual part."
            self.draw_polarity(part,d)
        self.detail.setText(note)
        actual=key==self.b.packages[ref]
        fit=actual and rd.valid_review(self.p,ref)
        self.notice.setText("Recorded • "+self.b.reviews[ref].description if fit else
            ("Package not yet verified. " if actual else "Preview only. ")+
            {"W":"Check power rating and expected dissipation.","V":"Check voltage rating and maximum voltage.",
             "A":"Check connector mounting and current rating."}.get(rd.unit(self.p,ref),"Check actual fit and pin order."))
        supply=next((x for x in self.rows if x.section==rd.PARTS and x.item==ref
                     and x.severity==rd.BLOCK and "supply" in x.message),None)
        if actual and supply:
            self.notice.setText("Blocked • Check the voltage arriving at "+ref+" pin 6. A supply label elsewhere cannot establish this voltage.")
        self.yes.setEnabled(not actual)
        self.yes.setText("Current package" if actual else "Choose this package")
        self.record.setEnabled(actual and key not in ("dip","socket"))
        if key in ("dip","socket"):self.notice.setText("Package not yet verified. Choose the exact chip marking. A socket alone is insufficient.")

    def draw_polarity(self,part,d):
        from vtkmodules.vtkRenderingCore import vtkBillboardTextActor3D
        for pin,sign in (("positive","+"),("negative","−")):
            x,y,_=d.terminals[pin]
            actor=vtkBillboardTextActor3D()
            actor.SetInput(sign)
            actor.SetPosition(*part.transform((x,y,d.dimensions[2]+.6)))
            prop=actor.GetTextProperty()
            prop.SetFontSize(22)
            prop.SetJustificationToCentered()
            prop.SetBackgroundColor(.08,.13,.19)
            prop.SetBackgroundOpacity(.94)
            actor.PickableOff()
            self.view.renderer.AddActor(actor)
            self.signs.append(actor)
        self.view.draw()

    def clear_signs(self):
        for actor in getattr(self,"signs",[]):self.view.renderer.RemoveActor(actor)
        self.signs=[]

    def physical(self):
        q=self.q
        self.explain.setText("The model checks the routes. Only a person can inspect real wiring, insulation and clearances.")
        self.yes.setText("Record actual item")
        if q.action=="Record part":
            if q.keys[0]=="@wire":
                self.detail.setText("Check conductor size, insulation and expected current. Different depths keep the modeled crossings separate.")
                self.overlap.blockSignals(True)
                self.overlap.clear()
                self.overlap.addItem("All underside jumpers",None)
                for cell,a,b,z,u in g.crossings(self.p):
                    self.overlap.addItem(f"{address(cell)} • {abs(z-u):.2f} mm between wire centers",(cell,a,b,z,u))
                self.overlap.blockSignals(False)
                self.overlap.show()
            else:
                self.detail.setText(f"{self.b.columns} × {self.b.rows} isolated holes • {self.b.pitch} mm spacing • {self.b.thickness} mm thickness. Check the material and drill size.")
            self.notice.setText("Recorded" if q.done else "Actual stock still needs review.")
        elif q.action=="Review layout":
            self.yes.setText("Review physical fit")
            self.detail.setText("Check spacing, heat, mounting, pin 1, capacitor markings and underside access. Keep the current placements and routes in the planner.")
        elif q.stage>=3:
            match=rd.reference_result(self.p)[0]
            text={True:"Contact groups match the supplied reference.",False:"Reference differs. Check the wiring.",
                  None:"No separate reference supplied."}[match]
            count=sum(rd.valid_review(self.p,r) for r in self.ir.components)
            placement=any(x.item=="Placement" and x.severity==rd.INFO for x in self.rows)
            routing=all(any(x.item==item and x.severity==rd.INFO for x in self.rows) for item in ("Routing","Electrical graph"))
            self.explain.setText(text+f"   •   {count} of {len(self.ir.components)} actual parts recorded.\n"+
                ("Placement checked in the model. " if placement else "Check placement. ")+
                ("Routes match the imported graph. " if routing else "Review wiring. ")+"Physical inspection is separate.")
            self.detail.setText("\n".join(f"{g.STAGES[i]}   •   {sum(t.stage==i and not t.done for t in self.questions)} remaining" for i in range(3)))
            self.notice.setText("Planning preview only. Resolve all blocking and review items before assembly." if not self.p.assembly.instructions else
                "Unpowered guide available. Check real hardware independently.")
            self.yes.setText("Open build guide" if q.stage==4 else "Continue")
            self.yes.setEnabled(q.stage==3 or bool(self.p.assembly.instructions))
        else:
            x=next(x for x in self.rows if x.item==q.keys[0] and x.action==q.action)
            self.focus_keys=[x.owner] if x.owner else []
            self.notice.setText("Blocking • "+x.message)
            self.yes.setText(q.action)
        self.placed()

    def placed(self,*_):
        self.clear_signs()
        self.stack.setCurrentWidget(self.view)
        ref=self.q.keys[0]
        keys=list(self.focus_keys)
        wire=ref=="@wire" or any(k in self.p.wires for k in keys)
        hit=self.overlap.currentData() if ref=="@wire" else None
        if hit:
            cell,a,b,z,u=hit
            keys=[a,b]
            self.notice.setText("Separate depths. This overlap adds no contact." if z!=u else "Same depth. Review the clearance.")
        self.view.sync(self.p,keys[0] if keys else None)
        if ref=="@board":
            from .viewport import tube
            cols,rows=self.view.board_size
            a,x,y=-1.27,(cols-.5)*2.54,(rows-.5)*2.54
            rim=tube([(a,a,.2),(x,a,.2),(x,y,.2),(a,y,.2),(a,a,.2)],.55)
            rim.PickableOff()
            rim.GetProperty().SetColor(.05,.85,.85)
            self.view.renderer.AddActor(rim)
            self.signs.append(rim)
        cam=self.view.renderer.GetActiveCamera()
        cam.SetFocalPoint(0,0,0)
        cam.SetPosition(0,-12,-120 if wire else 120)
        cam.SetViewUp(0,1,0)
        self.view.fit()
        center=None
        if hit:center=(cell[0]*2.54,cell[1]*2.54)
        if keys and keys[0] in self.p.components:
            part=self.p.components[keys[0]]
            center=part.position[:2]
            d=self.p.definition_for(part)
            if "positive" in d.terminals and "negative" in d.terminals:
                self.draw_polarity(part,d)
                self.detail.setText("Board preview only • "+", ".join(
                    sign+" at "+address(board.grid(part.transform(d.terminals[pin]))[:2])
                    for pin,sign in (("positive","+"),("negative","−")))+". Verify the real lead markings.")
            else:self.detail.setText("Current board position • "+part.name)
            self.notice.setText("Showing the saved layout. Package alternatives are previews until accepted.")
        if center:
            x,y=center
            self.view.renderer.ResetCamera(x-15,x+15,y-15,y+15,-10,15)
        if self.q.title.endswith("Check chip supply"):
            self.title.setText("What voltage reaches "+ref+"?")
            self.explain.setText("The chip needs a known supply at pin 6 and a ground at pin 4. A voltage elsewhere in the drawing cannot confirm either.")
            self.notice.setText("Blocking • Check both connections against an independent circuit reference.")
            self.yes.setText("Compare connections")
        self.view.highlight(keys[0] if keys else None,keys)

    def accept_choice(self):
        try:
            q=self.q
            if q.action=="part":
                refs=q.keys if self.batch.isChecked() else [self.ref]
                self.commit(g.choose(self.p,refs,self.package.currentData()))
            elif q.action=="mark":
                self.commit(g.answer(self.p,q.keys,self.choice))
            elif q.action=="Record part":self.record_part()
            elif q.action=="summary":self.move_by(1)
            elif q.action=="guide":
                board.guide(self.p)
                self.accept()
                self.w.build.selector.setCurrentIndex(0)
                self.w.build.go(0)
            elif q.action=="Review layout":
                self.accept()
                self.w.build.plan_board()
            else:self.technical()
        except (ValueError,KeyError) as e:self.notice.setText(str(e))

    def record_part(self):
        ref=self.ref if self.q.action=="part" else self.q.keys[0]
        dialog=EvidenceDialog(self.p,ref,self)
        others=g.identical_parts(self.p,ref) if self.q.action=="part" else []
        if others:
            same=QCheckBox("I checked the same actual part, mounting, ratings and maximum stress for "+", ".join(others))
            dialog.layout().insertRow(dialog.layout().rowCount()-1,same)
        if dialog.exec():
            try:
                self.commit(g.assign(self.p,ref,dialog.entry,others if others and same.isChecked() else []))
            except (ValueError,KeyError) as e:self.notice.setText(str(e))

    def technical(self,edit=False):
        from .readiness_ui import Inspector
        q=self.q
        self.accept()
        self.w.build.readiness()
        panel=self.w.findChild(Inspector,"construction.readiness")
        if panel:
            key=self.ref if q.action=="part" else q.keys[0]
            for issue,item in panel.items:
                if issue.item==key or issue.candidate==key:
                    panel.tree.setCurrentItem(item)
                    if edit and q.action=="mark":panel.action("Review detection")
                    elif q.action in ("Compare reference","Show comparison"):panel.action(q.action)
                    break

    def defer(self):
        if self.q.action=="mark" and self.q.done:
            try:self.commit(g.answer(self.p,self.q.keys,"Not sure"))
            except (ValueError,KeyError) as e:self.notice.setText(str(e))
        else:self.move_by(1)

    def zoom(self,factor):
        if self.stack.currentWidget()==self.crop:self.crop.scale(factor,factor)
        else:
            self.view.renderer.GetActiveCamera().Zoom(factor)
            self.view.renderer.ResetCameraClippingRange()
            self.view.draw()

    def fit(self):
        if self.stack.currentWidget()==self.crop:self.show_crop()
        else:self.view.fit()

    def save(self):
        self.b.review_position=self.q.token
        if self.q.action=="part":self.b.review_part=self.ref
        if self.w.save():self.notice.setText("Review progress saved.")

    def done(self,result):
        if not self.finished_view:
            self.finished_view=True
            if self.reader:self.reader.reject()
            self.view.Finalize()
        super().done(result)


def dist2(c,part):
    x,y=c.points[0] if c.points else c.bounds[:2]
    a,b,w,h=part.bounds
    return (x-a-w/2)**2+(y-b-h/2)**2
