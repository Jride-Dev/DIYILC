"""Local, reviewed structured import and linked logical diagram."""
import json
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor,QPen,QBrush
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QLabel,QTableWidget,QTableWidgetItem,QComboBox,QCheckBox,QPushButton,QMessageBox,QGraphicsView,QGraphicsScene,QGraphicsRectItem,QGraphicsEllipseItem,QGraphicsLineItem,QGraphicsItem,QInputDialog)
from .schematic_layout import generate_project,compare_source,package_candidates,compatible_packages
from .schematic_symbols import symbol_registry


class ImportReview(QDialog):
    def __init__(self,ir,library,parent=None):
        super().__init__(parent);self.ir=ir.model_copy(deep=True);self.library=library;self.project=None
        self.setWindowTitle('Review reconstructed circuit');self.resize(1050,680);layout=QVBoxLayout(self)
        layout.addWidget(QLabel('Source: '+ir.source.filename+' | '+ir.source.format+' | SHA256 '+ir.source.sha256))
        message='Review source values, pin identities and packages. Generic envelopes have no verified dimensions. No device simulation or construction safety validation.'
        layout.addWidget(QLabel(message,wordWrap=True))
        self.table=QTableWidget(len(ir.components),6);self.table.setHorizontalHeaderLabels(['Reference','Logical type','Original value','Source pins / functions','Physical package','Pin map JSON']);layout.addWidget(self.table)
        self.packages=[];self.kinds=[]
        for row,(ref,c) in enumerate(self.ir.components.items()):
            self.table.setItem(row,0,QTableWidgetItem(ref));self.table.item(row,0).setFlags(Qt.ItemFlag.ItemIsEnabled)
            kind=QComboBox();kind.addItems(list(symbol_registry()));kind.setCurrentText(c.kind);self.table.setCellWidget(row,1,kind);self.kinds.append(kind)
            self.table.setItem(row,2,QTableWidgetItem(c.value_text))
            pins=QTableWidgetItem(json.dumps({p:v.function for p,v in c.pins.items()}));self.table.setItem(row,3,pins)
            package=QComboBox();package.addItem('Unresolved — generic envelope','')
            for key,d in library.items():
                if key in compatible_packages(c,library):package.addItem(d.name+' ['+key+']',key)
            self.table.setCellWidget(row,4,package);self.packages.append(package)
            self.table.setItem(row,5,QTableWidgetItem(json.dumps(c.pin_map or {p:p for p in c.pins})))
            exact=package_candidates(c,library)
            if len(exact)==1 and set(library[exact[0]].terminals)==set(c.pins):package.setCurrentIndex(package.findData(exact[0]))
        self.table.resizeColumnsToContents()
        self.nets=QTableWidget(len(ir.nets),3);self.nets.setHorizontalHeaderLabels(['Net name','Domain','Members (reference:pin, …)'])
        for row,n in enumerate(ir.nets):
            for col,text in enumerate((n.name,n.domain,', '.join(p.reference+':'+p.pin for p in n.pins))):
                item=QTableWidgetItem(text);item.setFlags(Qt.ItemFlag.ItemIsEnabled);self.nets.setItem(row,col,item)
        layout.addWidget(self.nets)
        layout.addWidget(QLabel('\n'.join(ir.issues[:8]),wordWrap=True))
        self.preset=QComboBox();self.preset.addItems(['general','pedal','amplifier','guitar','bass']);layout.addWidget(QLabel('Project context (point-to-point concept; package clearances require review)'));layout.addWidget(self.preset)
        self.ack=QCheckBox('I reviewed source pins and accept explicitly unresolved physical packages');self.ack.setObjectName('import.ack');layout.addWidget(self.ack)
        buttons=QHBoxLayout();layout.addLayout(buttons)
        cancel=QPushButton('Cancel');cancel.clicked.connect(self.reject);buttons.addWidget(cancel)
        generate=QPushButton('Generate editable project');generate.setObjectName('import.generate');generate.clicked.connect(self.generate);buttons.addWidget(generate)

    def generate(self):
        try:
            from .schematic_values import extract_value
            for row,c in enumerate(self.ir.components.values()):
                c.kind=self.kinds[row].currentText();c.value_text=self.table.item(row,2).text()
                functions=json.loads(self.table.item(row,3).text())
                if set(functions)!=set(c.pins) or not all(isinstance(v,str) and v for v in functions.values()):raise ValueError(c.reference+': retain explicit source pin numbers and supply nonempty functions')
                for p,function in functions.items():c.pins[p].function=function
                c.normalized_value,c.normalized_unit=extract_value(c.value_text,c.kind)
                c.package_choice=self.packages[row].currentData();c.pin_map=json.loads(self.table.item(row,5).text())
                if self.ir.visual_review and c.properties.get('visual_candidate') in self.ir.visual_review.candidates:
                    candidate=self.ir.visual_review.candidates[c.properties['visual_candidate']]
                    candidate.package_choice=c.package_choice;candidate.pin_map=c.pin_map.copy();candidate.value=c.value_text;candidate.kind=c.kind;candidate.functions={p:v.function for p,v in c.pins.items()}
            self.project=generate_project(self.ir,self.library,self.ack.isChecked(),self.preset.currentText());self.accept()
        except (ValueError,TypeError,KeyError) as exc:QMessageBox.warning(self,'Import review',str(exc))


class DiagramNode(QGraphicsRectItem):
    def __init__(self,view,ref,c,cid):
        height=max(80,len(c.pins)*15+50);super().__init__(-55,-20,110,height)
        self.view=view;self.ref=ref;self.cid=cid
        self.setBrush(QBrush(QColor('#263b4e')));self.setPen(QPen(QColor('#d2dde8'),2))
        self.setFlags(QGraphicsItem.GraphicsItemFlag.ItemIsMovable|QGraphicsItem.GraphicsItemFlag.ItemIsSelectable|QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges)
        text=view.scene().addText('');text.setDefaultTextColor(QColor('white'));text.setParentItem(self);text.setPos(-50,-18);self.label=text;self.update_label()
        self.anchors={}
        for i,(p,definition) in enumerate(c.pins.items()):
            y=28+i*15;text=view.scene().addText(p+' '+definition.function);text.setDefaultTextColor(QColor('#e8cc8a'));text.setParentItem(self);text.setPos(-50,y-7);self.anchors[p]=(-55,y)
            marker=DiagramPin(view,cid,view.project.imported_schematic.pin_maps[ref][p],self);marker.setPos(-55,y)

    def mousePressEvent(self,event):
        self.view.selected.emit(self.cid);super().mousePressEvent(event)

    def mouseReleaseEvent(self,event):
        super().mouseReleaseEvent(event)
        link=self.view.project.imported_schematic;position=(self.pos().x(),self.pos().y())
        if position!=link.diagram_positions[self.ref]:self.view.editing.emit()
        link.diagram_positions[self.ref]=position;self.view.draw_nets()

    def update_label(self):
        part=self.view.project.components[self.cid]
        value=part.properties.get('source_value','')
        for key,unit in (('resistance_ohms','Ω'),('capacitance_farads','F'),('inductance_h','H'),('voltage_v','V')):
            if key in part.properties:value=f'{part.properties[key]:g} {unit}'
        self.label.setPlainText(part.name+' '+part.properties.get('source_kind','unknown')+'\n'+str(value))


class SchematicView(QGraphicsView):
    selected=Signal(str)
    terminal=Signal(object)
    traced=Signal(object)
    editing=Signal()
    def __init__(self,parent=None):
        super().__init__(parent);self.setScene(QGraphicsScene(self));self.project=None;self.nodes={};self.net_items=[]
        self.setBackgroundBrush(QColor('#141c26'));self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)

    def sync(self,project,selection=None):
        self.project=project;self.scene().clear();self.nodes={};self.net_items=[]
        link=project.imported_schematic
        if not link:self.scene().addText('Import a structured circuit to open its linked logical diagram.');return
        for ref,c in link.ir.components.items():
            cid=link.component_ids.get(ref)
            if cid not in project.components:continue
            node=DiagramNode(self,ref,c,cid);self.scene().addItem(node);node.setPos(*link.diagram_positions[ref]);node.setSelected(cid==selection);self.nodes[ref]=node
        self.draw_nets()

    def draw_nets(self):
        for item in self.net_items:self.scene().removeItem(item)
        self.net_items=[]
        if not self.project or not self.project.imported_schematic:return
        link=self.project.imported_schematic;reverse={(cid,link.pin_maps[ref][p]):(ref,p) for ref,cid in link.component_ids.items() for p in link.pin_maps[ref] if ref in self.nodes}
        for wire in self.project.wires.values():
            endpoints=[(t.component_id,t.terminal_id) if t else None for t in (wire.source,wire.destination)]
            if not all(e in reverse for e in endpoints):continue
            points=[]
            for endpoint in endpoints:
                ref,p=reverse[endpoint];node=self.nodes[ref];points.append(node.mapToScene(*node.anchors[p]))
            a,b=points;line=DiagramWire(self,wire.id,endpoints[0],a,b);line.setToolTip(wire.label+' | Click to select wire; double-click to trace net');self.scene().addItem(line);line.setZValue(-1);self.net_items.append(line)
        self.setSceneRect(self.scene().itemsBoundingRect().adjusted(-30,-30,30,30))


class DiagramPin(QGraphicsEllipseItem):
    def __init__(self,view,cid,pin,parent):
        super().__init__(-4,-4,8,8,parent);self.view=view;self.cid=cid;self.pin=pin;self.setBrush(QColor('#e8cc8a'))
    def mousePressEvent(self,event):
        from .model import Terminal
        # Defer because connecting two pins refreshes and replaces scene items.
        from PySide6.QtCore import QTimer
        view=self.view;terminal=Terminal(component_id=self.cid,terminal_id=self.pin)
        QTimer.singleShot(0,lambda:view.terminal.emit(terminal));event.accept()


class DiagramWire(QGraphicsLineItem):
    def __init__(self,view,wid,endpoint,a,b):
        super().__init__(a.x(),a.y(),b.x(),b.y());self.view=view;self.wid=wid;self.endpoint=endpoint
        self.setPen(QPen(QColor('#6bc7a2'),2));self.setToolTip('Click to select wire; double-click to trace net')
    def mousePressEvent(self,event):self.view.selected.emit(self.wid);event.accept()
    def mouseDoubleClickEvent(self,event):self.view.traced.emit(self.endpoint);event.accept()


def import_dialog(window):
    from PySide6.QtWidgets import QFileDialog
    from .schematic_import import read_source
    filename,_=QFileDialog.getOpenFileName(window,'Import structured schematic','','KiCad (*.kicad_sch *.net *.xml);;All files (*)')
    if not filename:return
    try:
        ir=read_source(filename)
        if ir.source.recognition!='structured':raise ValueError('Visual references require manual tracing; structured KiCad imports are supported in this release')
        dialog=ImportReview(ir,window.definitions,window)
        if dialog.exec()==QDialog.DialogCode.Accepted:window.replace(dialog.project)
    except (ValueError,OSError,IndexError) as exc:QMessageBox.warning(window,'Schematic import',str(exc))


def show_comparison(window):
    try:QMessageBox.information(window,'Source versus layout',json.dumps(compare_source(window.project),indent=2))
    except ValueError as exc:QMessageBox.warning(window,'Source versus layout',str(exc))
