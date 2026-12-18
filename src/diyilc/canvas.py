"""Interactive 2D layout view in millimeters."""

from PySide6.QtCore import QPointF, Qt, Signal
from PySide6.QtGui import QPolygonF, QBrush, QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QGraphicsScene, QGraphicsView

from .model import Terminal
from .vector import GROUND_SEGMENTS, outlines, value_text
from .wire_geometry import render_strokes as strokes
from math import cos, sin, tau


COMPONENT_MIME = "application/x-diyilc-component"


class Canvas(QGraphicsView):
    passive_anchor = Signal(object)
    passive_hover = Signal(object)
    lead_route_moved = Signal(str,str,int,float,float,bool)
    lead_endpoint_reassigned = Signal(str,str,object)
    selected = Signal(object)
    moved = Signal(str, float, float, bool)
    route_moved = Signal(str, int, float, float, bool)
    endpoint_reassigned = Signal(str, str, object)
    terminal = Signal(object)
    waypoint = Signal(float, float)
    component_drop = Signal(str, float, float)
    placed = Signal(float, float)
    place_hover = Signal(float,float)
    cancelled = Signal()
    cable_point_moved = Signal(str,object,float,float,bool)
    passive_size_moved = Signal(str,int,float,float,bool)
    status = Signal(str)
    pickup_context = Signal(str,object)

    def __init__(self):
        super().__init__()
        self.routing_origin=None;self.active_wire_id=None;self.route_color='#64e4d4'
        self.setScene(QGraphicsScene(self))
        self.setBackgroundBrush(QColor("#141c26"))
        self.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.setTransformationAnchor(self.ViewportAnchor.AnchorUnderMouse)
        self.setMouseTracking(True)
        self.viewport().setMouseTracking(True)
        self.setAcceptDrops(True)
        self.lead_start = None
        self.lead_preview = None
        self.setSceneRect(-1000, -1000, 2000, 2000)
        self.scale(3, 3)
        self.tool = "select"
        self.snap = True
        self.drag = None
        self.pan = None
        self.pending = None
        self.route_controls = []
        self.labels_visible = False
        self.trace_net = set()
        self.trace_wires = set()
        self.route_drag = None
        self.endpoint_drag = None
        self.anchor_items = []
        self.hover_anchor = None
        self.passive_preview_id = None
        self.placement_preview_id = None
        self.passive_start = None
        self.passive_press = None
        self.lead_bend_drag = None
        self.passive_endpoint_drag = None
        self.cable_drag=None
        self.size_drag=None

    def drawBackground(self, painter, rect):
        super().drawBackground(painter, rect)
        if self.transform().m11() < 0.65:
            return
        pen = QPen(QColor("#283645"))
        pen.setCosmetic(True)
        painter.setPen(pen)
        for x in range(int(rect.left() // 5) * 5, int(rect.right()) + 1, 5):
            painter.drawLine(QPointF(x, rect.top()), QPointF(x, rect.bottom()))
        for y in range(int(rect.top() // 5) * 5, int(rect.bottom()) + 1, 5):
            painter.drawLine(QPointF(rect.left(), y), QPointF(rect.right(), y))

    def sync(self, project, selection):
        self.project = project
        self.anchor_items = []
        self.hover_anchor = None
        scene = self.scene()
        scene.clear()
        self.lead_preview = None
        if project.assembly:
            from .assembly import PITCH, SIZE
            plan=project.assembly.board
            columns,rows=(plan.columns,plan.rows) if plan else (SIZE,SIZE)
            board = scene.addRect(-PITCH/2,-PITCH/2,columns*PITCH,rows*PITCH,
                                  QPen(QColor('#5da89e'),.15),QBrush(QColor('#153833')))
            board.setZValue(-5)
            for i in range(columns):
                for j in range(rows):
                    pad = scene.addEllipse(i*PITCH-.5,j*PITCH-.5,1,1,QPen(QColor('#457569'),.2))
                    pad.setZValue(-4)
        for cable in project.cables.values():
            points=project.cable_path(cable)
            if not points:continue
            path=QPainterPath(QPointF(*points[0][:2]))
            for point in points[1:]:path.lineTo(QPointF(*point[:2]))
            item=scene.addPath(path,QPen(QColor('#64e4d4' if cable.id==selection else cable.jacket_color),cable.jacket_diameter_mm or 3));item.setData(0,cable.id);item.setZValue(-.5)
            if cable.id==selection:
                for name,point in [('jacket_start',points[0]),('jacket_end',points[-1]),*[(i,p) for i,p in enumerate(points[1:-1])]]:
                    handle=scene.addRect(point[0]-1.5,point[1]-1.5,3,3,QPen(QColor('#64e4d4')),QBrush(QColor('#64e4d4')))
                    handle.setData(0,cable.id);handle.setData(2,'cable_point');handle.setData(3,name);handle.setZValue(8)
        for key, wire in project.wires.items():
            grouped={}
            for points, diameter, base_color in strokes(project.wire_path(wire),wire):
                path=grouped.setdefault((diameter,base_color),QPainterPath())
                path.moveTo(QPointF(*points[0][:2]))
                for point in points[1:]:path.lineTo(QPointF(*point[:2]))
            for (diameter,base_color),path in grouped.items():
                color = "#64e4d4" if key == selection else "#f1adfa" if key in self.trace_wires else base_color
                pen=QPen(QColor(color),diameter)
                pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin);pen.setCapStyle(Qt.PenCapStyle.RoundCap)
                item=scene.addPath(path,pen);item.setData(0,key);item.setZValue(-1)
            if wire.label_visible and wire.label:
                from .wire_geometry import point_at,length
                route=project.wire_path(wire);x,y,_=point_at(route,length(route)/2)
                label=scene.addSimpleText(wire.label);label.setScale(.25)
                label.setBrush(QColor(wire.color));label.setPos(x,y-4);label.setData(0,key)
        for part in project.components.values():
            for pin,lead in part.passive_leads.items():
                points=project.passive_lead_path(part,pin);path=QPainterPath(QPointF(*points[0][:2]))
                for point in points[1:]:path.lineTo(QPointF(*point[:2]))
                item=scene.addPath(path,QPen(QColor('#64e4d4' if part.id==selection else lead.color),lead.diameter_mm));item.setData(0,part.id);item.setZValue(1)
                if part.id==selection:
                    for index,point in enumerate(lead.controls):
                        handle=scene.addRect(point[0]-1,point[1]-1,2,2,QPen(QColor('#64e4d4')),QBrush(QColor('#64e4d4')))
                        handle.setData(0,part.id);handle.setData(2,'lead_bend');handle.setData(3,(pin,index));handle.setZValue(6)
                    x,y,_=points[-1];handle=scene.addEllipse(x-2,y-2,4,4,QPen(QColor('#64e4d4'),.5))
                    handle.setData(0,part.id);handle.setData(2,'lead_endpoint');handle.setData(3,pin);handle.setZValue(7)
        selected_wire = project.wires.get(selection)
        if selected_wire:
            for index,point in enumerate(selected_wire.controls):
                handle = scene.addRect(point[0]-1.2,point[1]-1.2,2.4,2.4,QPen(QColor("#203644"),.4),QBrush(QColor("#64e4d4")))
                handle.setData(0,selection);handle.setData(2,"waypoint");handle.setData(3,index);handle.setZValue(5)
            for end,terminal in (("source",selected_wire.source),("destination",selected_wire.destination)):
                x,y,_=project.wire_endpoint(selected_wire,end)
                handle=scene.addEllipse(x-2,y-2,4,4,QPen(QColor("#64e4d4"),.5),QBrush(Qt.BrushStyle.NoBrush))
                handle.setData(0,selection);handle.setData(2,"endpoint");handle.setData(3,end);handle.setZValue(5)
                handle.setToolTip("Drag to reassign "+end+" terminal")
        if self.pending or self.routing_origin is not None:
            start = self.routing_origin if self.routing_origin is not None else project.endpoint(self.pending)
            path = QPainterPath(QPointF(*start[:2]))
            for point in self.route_controls:
                path.lineTo(QPointF(*point[:2]))
            guide = QPen(QColor("#64e4d4"), 0.6, Qt.PenStyle.DashLine)
            scene.addPath(path, guide).setZValue(-1)
        for part in project.components.values():
            definition = project.definition_for(part)
            if part.id==selection and part.passive_leads:
                for axis,local in ((0,(definition.dimensions[0]/2+4,0,0)),(1,(0,definition.dimensions[1]/2+4,0))):
                    hx,hy,_=part.transform(local);handle=scene.addRect(hx-1,hy-1,2,2,QPen(QColor('#e5a1ee')),QBrush(QColor('#e5a1ee')))
                    handle.setData(0,part.id);handle.setData(2,'body_size');handle.setData(3,axis);handle.setZValue(9);handle.setToolTip('Explicit instance body '+('length' if axis==0 else 'width / diameter')+' override; catalog stays immutable')
                hx,hy,_=part.position;handle=scene.addEllipse(hx-1.5,hy-1.5,3,3,QPen(QColor('#64e4d4')),QBrush(QColor('#203644')))
                handle.setData(0,part.id);handle.setData(2,'body_position');handle.setZValue(9);handle.setToolTip('Move passive body independently of both electrical endpoints')
            x, y, _ = part.position
            if definition.variant == "ground-symbol":
                color = "#64e4d4" if part.id == selection else definition.color
                for segment in GROUND_SEGMENTS:
                    item = scene.addLine(*segment, QPen(QColor(color), 0.8))
                    item.setPos(x, y)
                    item.setRotation(part.orientation[2])
                    item.setData(0, part.id)
            for kind, left, top, w, h, color in outlines(definition, part):
                add = scene.addEllipse if kind == "ellipse" else scene.addRect
                pen = QPen(QColor("#64e4d4" if part.id == selection else "#25313f"), 0.55)
                if kind == "hex":
                    polygon=QPolygonF([QPointF(left+w/2+cos(i*tau/6)*w/2,top+h/2+sin(i*tau/6)*h/2) for i in range(6)])
                    item=scene.addPolygon(polygon,pen,QBrush(QColor(color)))
                else:
                    item = add(left, top, w, h, pen, QBrush(QColor(color)))
                item.setPos(x, y)
                item.setRotation(part.orientation[2])
                item.setData(0, part.id)
            label = scene.addSimpleText(" · ".join(filter(None, (part.name, value_text(part)))),
                                        QFont("Segoe UI", 10))
            label.setBrush(QColor("#c9dbe8"))
            label.setScale(0.27)
            label.setPos(x - label.boundingRect().width() * 0.135,
                         y + min(-definition.dimensions[1]/2,
                                 min((point[1] for point in definition.terminals.values()), default=0)) - 10)
            if project.assembly:
                label.setScale(.13)
                label.setPos(x-label.boundingRect().width()*.065,y-5.35)
            label.setData(0, part.id)
            for pin in definition.terminals:
                terminal = Terminal(component_id=part.id, terminal_id=pin)
                px, py, _ = project.endpoint(terminal)
                fill = "#f1adfa" if (part.id, pin) in self.trace_net else "#edbf63"
                if terminal == self.pending:
                    fill = "#64e4d4"
                mechanical = definition.physical_package.mechanical if definition.physical_package else {}
                tw,td = mechanical.get("terminal_width_mm",3.2),mechanical.get("terminal_depth_mm",2.5)
                if definition.shape == "switch" or "terminal_width_mm" in mechanical:
                    anchor = scene.addRect(px-tw/2,py-td/2,tw,td,
                                           QPen(QColor("#222b37"),.4),QBrush(QColor(fill)))
                else:
                    anchor = scene.addEllipse(px-1.55, py-1.55, 3.1, 3.1,
                                              QPen(QColor("#222b37"), 0.4), QBrush(QColor(fill)))
                anchor.setData(0, part.id)
                anchor.setData(1, pin)
                anchor.setToolTip(f"{part.name} / {definition.terminal_label(pin)}")
                anchor.setZValue(2)
                self.anchor_items.append((terminal, QPointF(px,py), anchor))
                if self.labels_visible:
                    caption = definition.compact_terminal_label(pin)
                    text = scene.addSimpleText(caption, QFont("Segoe UI", 9))
                    text.setScale(.22)
                    text.setBrush(QColor("#edbf63"))
                    text.setPos(px+2, py+1)
                    text.setZValue(3)
                    text.setAcceptedMouseButtons(Qt.MouseButton.NoButton)
        if self.placement_preview_id or self.passive_preview_id:
            for item in scene.items():
                if item.data(0) in (self.placement_preview_id,self.passive_preview_id):item.setOpacity(.45)

    def terminal_at(self, position):
        closest=None;distance=9.0
        for terminal,point,item in self.anchor_items:
            if self.tool=="passive" and terminal.component_id==self.passive_preview_id:continue
            screen=self.mapFromScene(point)
            delta=((screen.x()-position.x())**2+(screen.y()-position.y())**2)**.5
            if delta<distance:
                closest=(terminal,point,item);distance=delta
        return closest

    def cancel_drag(self):
        self.cable_drag=None
        self.size_drag=None
        self.lead_start = None
        self.route_drag = None
        self.endpoint_drag = None
        self.passive_press = None
        self.lead_bend_drag = None
        self.passive_endpoint_drag = None
        self.drag = None
        if self.lead_preview is not None:
            self.scene().removeItem(self.lead_preview)
            self.lead_preview = None

    def fit(self):
        rect = self.scene().itemsBoundingRect()
        if not rect.isEmpty():
            self.fitInView(rect.adjusted(-10, -10, 10, 10), Qt.AspectRatioMode.KeepAspectRatio)

    def wheelEvent(self, event):
        factor = 1.15 ** (event.angleDelta().y() / 120)
        if 0.15 < self.transform().m11() * factor < 48:
            self.scale(factor, factor)
        event.accept()

    def dragEnterEvent(self, event):
        if event.mimeData().hasFormat(COMPONENT_MIME):
            event.acceptProposedAction()

    def dragMoveEvent(self, event):
        if event.mimeData().hasFormat(COMPONENT_MIME):
            event.acceptProposedAction()

    def dropEvent(self, event):
        if event.mimeData().hasFormat(COMPONENT_MIME):
            key = bytes(event.mimeData().data(COMPONENT_MIME)).decode("utf-8", errors="replace")
            point = self.mapToScene(event.position().toPoint())
            self.component_drop.emit(key, point.x(), point.y())
            event.acceptProposedAction()

    def mousePressEvent(self, event):
        button = event.button()
        if not self.viewport().rect().contains(event.position().toPoint()):return
        if button==Qt.MouseButton.RightButton and self.tool!='select':
            self.cancelled.emit();event.accept();return
        if button==Qt.MouseButton.RightButton:
            item=self.itemAt(event.position().toPoint())
            owner=item.data(0) if item else None
            if owner not in self.project.components:
                point=self.mapToScene(event.position().toPoint())
                for part in reversed(list(self.project.components.values())):
                    d=self.project.definition_for(part);angle=-part.orientation[2]*tau/360;dx=point.x()-part.position[0];dy=point.y()-part.position[1]
                    if d.shape=='pickup' and abs(dx*cos(angle)-dy*sin(angle))<=d.dimensions[0]/2 and abs(dx*sin(angle)+dy*cos(angle))<=d.dimensions[1]/2:owner=part.id;break
            if owner in self.project.components:self.pickup_context.emit(owner,event.globalPosition().toPoint());event.accept();return
        if button == Qt.MouseButton.MiddleButton:
            self.pan = event.position()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            return
        if button != Qt.MouseButton.LeftButton:
            return super().mousePressEvent(event)
        point = self.mapToScene(event.position().toPoint())
        item = self.itemAt(event.position().toPoint())
        target = self.terminal_at(event.position())
        if self.tool=='select' and item and item.data(2)=='body_size':
            self.size_drag=(item.data(0),item.data(3),False);return
        if self.tool=='passive':
            value=target[0] if target else (point.x(),point.y(),0)
            self.passive_anchor.emit(value);self.passive_press=event.position()
            return
        if self.tool=='select' and item and item.data(2)=='lead_bend':
            pin,index=item.data(3);self.lead_bend_drag=(item.data(0),pin,index,False);return
        if self.tool=='select' and item and item.data(2)=='cable_point':
            self.cable_drag=(item.data(0),item.data(3),False);return
        if self.tool=='select' and item and item.data(2)=='lead_endpoint':
            self.passive_endpoint_drag=(item.data(0),item.data(3));self.lead_start=point;return
        if self.tool == "select" and item and item.data(2) == "waypoint":
            self.route_drag = (item.data(0), item.data(3), False)
            return
        if self.tool == "select" and item and item.data(2) == "endpoint":
            self.endpoint_drag = (item.data(0), item.data(3))
            self.lead_start = point
            return
        if self.tool == "place":
            self.placed.emit(point.x(), point.y())
        elif self.tool == "wire":
            if target:
                starting = self.pending is None
                self.terminal.emit(target[0])
                self.lead_start = point if starting else None
            elif self.pending or self.routing_origin is not None:
                self.waypoint.emit(point.x(), point.y())
        else:
            key = item.data(0) if item else None
            if item and item.zValue() >= 0 and key:
                self.drag = (key, point, False)
            self.selected.emit(key)

    def mouseMoveEvent(self, event):
        if self.pan is not None:
            difference = event.position() - self.pan
            for bar, delta in ((self.horizontalScrollBar(), difference.x()),
                               (self.verticalScrollBar(), difference.y())):
                bar.setValue(bar.value() - round(delta))
            self.pan = event.position()
        point = self.mapToScene(event.position().toPoint())
        if self.tool=='place':
            self.place_hover.emit(point.x(),point.y());return
        self.status.emit(f"{point.x():.1f}, {point.y():.1f} mm  |  {self.transform().m11()/3:.0%}")
        target = self.terminal_at(event.position())
        if self.hover_anchor:
            old=self.hover_anchor
            old[2].setPen(QPen(QColor("#222b37"),.4))
        self.hover_anchor=target if self.tool in ("wire","passive") or self.endpoint_drag or self.passive_endpoint_drag else None
        if self.hover_anchor:
            self.hover_anchor[2].setPen(QPen(QColor("#64e4d4"),.8))
        if self.tool=="passive" and self.passive_start is not None:
            self.passive_hover.emit(target[0] if target else (point.x(),point.y(),0))
            return
        if self.lead_bend_drag:
            key,pin,index,active=self.lead_bend_drag;self.lead_bend_drag=(key,pin,index,True)
            self.lead_route_moved.emit(key,pin,index,point.x(),point.y(),not active);return
        if self.cable_drag:
            key,name,active=self.cable_drag;self.cable_drag=(key,name,True)
            self.cable_point_moved.emit(key,name,point.x(),point.y(),not active);return
        if self.size_drag:
            key,axis,active=self.size_drag;self.size_drag=(key,axis,True)
            self.passive_size_moved.emit(key,axis,point.x(),point.y(),not active);return
        if (self.tool == "wire" and (self.pending or self.routing_origin is not None)) or self.endpoint_drag or self.passive_endpoint_drag:
            if self.pending or self.routing_origin is not None:
                start=self.routing_origin if self.routing_origin is not None else self.project.endpoint(self.pending)
                path = QPainterPath(QPointF(*start[:2]))
                for control in self.route_controls:path.lineTo(QPointF(*control[:2]))
            else:
                path = QPainterPath(self.lead_start)
            path.lineTo(target[1] if target else point)
            if self.lead_preview is None:
                pen = QPen(QColor(self.route_color).lighter(160), 0.8, Qt.PenStyle.DashLine)
                self.lead_preview = self.scene().addPath(path, pen)
            else:
                self.lead_preview.setPath(path)
        if self.route_drag:
            key,index,active=self.route_drag
            self.route_drag=(key,index,True)
            self.route_moved.emit(key,index,point.x(),point.y(),not active)
        elif self.drag:
            key, start, active = self.drag
            delta = point - start
            if active or abs(delta.x()) + abs(delta.y()) > 0.65:
                self.drag = (key, start, True)
                self.moved.emit(key, delta.x(), delta.y(), not active)
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.cable_drag=None
            self.size_drag=None
            self.lead_bend_drag=None
            if self.tool=='passive' and self.passive_press is not None:
                moved=(event.position()-self.passive_press).manhattanLength()>5
                self.passive_press=None
                if moved:
                    target=self.terminal_at(event.position());point=self.mapToScene(event.position().toPoint())
                    self.passive_anchor.emit(target[0] if target else (point.x(),point.y(),0))
                return
            if self.passive_endpoint_drag:
                key,pin=self.passive_endpoint_drag;target=self.terminal_at(event.position());self.cancel_drag()
                if target:self.lead_endpoint_reassigned.emit(key,pin,target[0])
                return
            self.route_drag = None
            if self.endpoint_drag:
                key,end=self.endpoint_drag
                target=self.terminal_at(event.position())
                self.cancel_drag()
                if target:self.endpoint_reassigned.emit(key,end,target[0])
                return
            self.drag = None
            if self.lead_start is not None:
                self.lead_start = None
                if self.lead_preview is not None:
                    self.scene().removeItem(self.lead_preview)
                    self.lead_preview = None
                target = self.terminal_at(event.position())
                if self.pending and target and target[0] != self.pending:
                    self.terminal.emit(target[0])
        if event.button() == Qt.MouseButton.MiddleButton:
            self.pan = None
            self.unsetCursor()
