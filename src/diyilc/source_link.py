"""Read-only source provenance linked to the existing physical and logical selection."""
import base64,math
from PySide6.QtCore import Qt,Signal
from PySide6.QtGui import QPixmap,QPen,QColor
from .visual_ui import SourceView

class LinkedSource(SourceView):
    selected=Signal(str)
    traced=Signal(object)
    def __init__(self):
        super().__init__();self.project=None;self.signature=None;self.frames={};self.markers=[];self.current_page=0
        self.clicked.connect(self.pick)
    def sync(self,project,selection=None,net=()):
        self.project=project;link=project.imported_schematic
        if not link or not link.ir.visual_review:
            self.scene().clear();self.signature=None;self.scene().addText('Visual source appears here after a reviewed import.');return
        session=link.ir.visual_review;signature=link.ir.source.sha256
        if self.signature!=signature:self.frames={};self.signature=signature;self.fitted=False
        selected_ref=next((r for r,cid in link.component_ids.items() if cid==selection),None)
        selected_candidate=next((c for c in session.candidates.values() if c.reference==selected_ref and c.category=='component'),None)
        page=selected_candidate.page if selected_candidate else self.current_page
        self.current_page=page;self.scene().clear();self.markers=[]
        if page not in self.frames:
            from .visual_document import analyze
            raw=base64.b64decode(link.ir.source.content_base64)
            d=analyze(raw,'.'+link.ir.source.format,page,{})
            pixmap=QPixmap();pixmap.loadFromData(base64.b64decode(d['original_png']))
            self.frames[page]=(pixmap,d['width']/pixmap.width(),d['height']/pixmap.height())
        pixmap,sx,sy=self.frames[page];item=self.scene().addPixmap(pixmap)
        from PySide6.QtGui import QTransform
        item.setTransform(QTransform.fromScale(sx,sy))
        self.highlighted_source_segments=0
        def physical(endpoint):
            candidate=session.candidates.get(endpoint[0])
            if not candidate:return None
            return (link.component_ids.get(candidate.reference),link.pin_maps.get(candidate.reference,{}).get(endpoint[1]))
        from PySide6.QtGui import QPainterPath
        for c in session.candidates.values():
            if c.page!=page or c.state!='CONFIRMED':continue
            endpoints=c.evidence.get('terminals',[]) if c.evidence.get('record_type')=='net_group' else c.endpoints if c.category=='path' else []
            if not endpoints or not net or not all(physical(e) in net for e in endpoints):continue
            geometry=c.evidence.get('source_segments_by_page',{}).get(str(page),c.evidence.get('source_segments',[] if c.evidence.get('no_drawn_chord') else [c.points]))
            for segment in geometry:
                if len(segment)<2:continue
                path=QPainterPath();path.moveTo(*segment[0])
                for p in segment[1:]:path.lineTo(*p)
                self.scene().addPath(path,QPen(QColor('#ff7b00'),3));self.highlighted_source_segments+=1
        for c in session.candidates.values():
            if c.page!=page or c.state!='CONFIRMED':continue
            if c.category=='component' and c.reference in link.component_ids:
                cid=link.component_ids[c.reference];x,y,w,h=c.bounds
                color='#ff7b00' if cid==selection else '#168a9d'
                self.scene().addRect(x,y,w,h,QPen(QColor(color),3 if cid==selection else 1))
                self.markers.append((c.bounds,cid,None))
                for pin,p in c.pins.items():
                    mapped=link.pin_maps[c.reference].get(pin)
                    active=(cid,mapped) in net
                    self.scene().addEllipse(p[0]-4,p[1]-4,8,8,QPen(QColor('#ff7b00' if active else '#168a9d'),2))
                    self.markers.append(((p[0]-7,p[1]-7,14,14),cid,mapped))
        self.setSceneRect(0,0,pixmap.width()*sx,pixmap.height()*sy)
        if not getattr(self,'fitted',False):self.fitInView(self.sceneRect(),Qt.AspectRatioMode.KeepAspectRatio);self.fitted=True
    def pick(self,point):
        hits=[m for m in self.markers if m[0][0]<=point.x()<=m[0][0]+m[0][2] and m[0][1]<=point.y()<=m[0][1]+m[0][3]]
        if not hits:return
        box,cid,pin=min(hits,key=lambda m:m[0][2]*m[0][3])
        if pin:self.traced.emit((cid,pin))
        else:self.selected.emit(cid)
