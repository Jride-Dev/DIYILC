"""Click-based local visual reconstruction workspace with portable evidence."""
import base64,json,math,sys,tempfile
from pathlib import Path
from PySide6.QtCore import Qt,QPointF,QRectF,QProcess,QTimer,Signal
from PySide6.QtGui import QPixmap,QTransform,QColor,QPen,QBrush,QPainterPath
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QFormLayout,QSplitter,QWidget,QGraphicsView,QGraphicsScene,QGraphicsItem,QTreeWidget,QTreeWidgetItem,QPushButton,QLabel,QLineEdit,QComboBox,QSpinBox,QDoubleSpinBox,QCheckBox,QMessageBox,QFileDialog,QAbstractItemView,QInputDialog)
from .visual_review import VisualSession,VisualCandidate,reconstruct
from .schematic_symbols import symbol_registry
from .schematic_import import source_reference

class SourceView(QGraphicsView):
    clicked=Signal(object)
    def __init__(self):
        super().__init__();self.setScene(QGraphicsScene(self));self.setBackgroundBrush(QColor('#48515b'));self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
    def mousePressEvent(self,event):
        if event.button()==Qt.MouseButton.LeftButton:
            self.clicked.emit(self.mapToScene(event.position().toPoint()));event.accept()
        else:super().mousePressEvent(event)
    def wheelEvent(self,event):self.scale(1.15 if event.angleDelta().y()>0 else 1/1.15,1.15 if event.angleDelta().y()>0 else 1/1.15);event.accept()

class VisualWorkspace(QDialog):
    def __init__(self,source,library,parent=None,session=None):
        super().__init__(parent);self.source=source;self.library=library;self.session=session.model_copy(deep=True) if session else VisualSession();self.frames={};self.process=None;self.temp=None;self.cancelled=False;self.project=None;self.selected=None;self.editing_component=None;self.tool='select';self.clicks=[];self.trace_endpoints=[];self.trace_points=[];self.pending_queue=[];self.history=[];self.future=[];self.crop_corner=None;self.loading=False
        self.closed=False;self.setWindowTitle('Visual schematic reconstruction — source-reviewed, not independently verified');self.resize(1480,920)
        layout=QVBoxLayout(self);top=QHBoxLayout();layout.addLayout(top)
        self.status=QLabel('Open source: '+source.filename);self.status.setWordWrap(True);layout.addWidget(self.status)
        self.page=QSpinBox();self.page.setRange(1,20);self.page.setObjectName('visual.page');top.addWidget(QLabel('Page'));top.addWidget(self.page)
        self.include=QCheckBox('Include page');self.include.setChecked(0 in self.session.selected_pages);self.include.toggled.connect(self.include_page);top.addWidget(self.include)
        self.range=QLineEdit('1');self.range.setMaximumWidth(100);top.addWidget(self.range)
        self.add_button(top,'Analyze range',self.analyze_range,'visual.range');self.add_button(top,'Cancel analysis',self.cancel_analysis,'visual.cancel')
        self.recognizing=False;self.recognition_region=None;self.auto_tracing=False
        recognition_bar=QHBoxLayout();layout.addLayout(recognition_bar)
        self.add_button(recognition_bar,'Recognize All',self.recognize_all,'visual.recognize')
        self.add_button(recognition_bar,'Recognize crop',lambda:self.recognize_all(True),'visual.recognize_region')
        self.ocr=QCheckBox('Optional offline OCR');self.ocr.setChecked(True);recognition_bar.addWidget(self.ocr)
        self.add_button(recognition_bar,'Confirm Selected',self.confirm_batch,'visual.confirm_selected')
        self.add_button(recognition_bar,'Reject Selected',self.reject_selected,'visual.reject_selected')
        self.add_button(recognition_bar,'Preview reviewed circuit',self.preview_reviewed,'visual.preview')
        net_bar=QHBoxLayout();layout.addLayout(net_bar)
        for title,callback,name in [('AUTO-TRACE CIRCUIT',self.auto_trace,'trace.auto'),('Review circuit table',self.review_circuit,'trace.review'),('HIGHLIGHT NET',self.highlight_net,'trace.highlight'),('CONFIRM NET',lambda:self.review_nets('CONFIRMED'),'trace.confirm'),('REJECT NET',lambda:self.review_nets('REJECTED'),'trace.reject'),('EDIT NET',self.edit_net,'trace.edit'),('SPLIT NET',self.split_net,'trace.split'),('MERGE NETS',self.merge_nets,'trace.merge')]:self.add_button(net_bar,title,callback,name)
        attachment_bar=QHBoxLayout();layout.addLayout(attachment_bar)
        self.add_button(attachment_bar,'Accept attachment',lambda:self.review_attachment(True),'trace.attach.accept');self.add_button(attachment_bar,'Reject attachment',lambda:self.review_attachment(False),'trace.attach.reject');self.add_button(attachment_bar,'Toggle crossing',self.toggle_crossing,'trace.crossing');attachment_bar.addStretch()
        view_options=QHBoxLayout();layout.addLayout(view_options)
        self.add_button(view_options,'Fit',self.fit_view,'visual.fit');self.add_button(view_options,'+',lambda:self.view.scale(1.25,1.25));self.add_button(view_options,'−',lambda:self.view.scale(.8,.8))
        self.angle=QDoubleSpinBox();self.angle.setRange(-360,360);self.angle.setSuffix('°');view_options.addWidget(QLabel('View rotation'));view_options.addWidget(self.angle);self.angle.valueChanged.connect(self.rotate_view)
        self.add_button(view_options,'Deskew view',self.deskew);self.add_button(view_options,'Crop (two clicks)',lambda:self.set_tool('crop'));self.add_button(view_options,'Clear crop',self.clear_crop)
        second=QHBoxLayout();layout.addLayout(second)
        self.original=QCheckBox('Original pixels');self.original.setChecked(True);self.original.toggled.connect(self.redraw);second.addWidget(self.original)
        self.show_rejected=QCheckBox('Rejected overlays');self.show_rejected.toggled.connect(self.redraw);second.addWidget(self.show_rejected)
        self.gray=QCheckBox('Grayscale');self.threshold=QCheckBox('Adaptive threshold');second.addWidget(self.gray);second.addWidget(self.threshold)
        self.contrast=QDoubleSpinBox();self.contrast.setRange(.2,3);self.contrast.setSingleStep(.1);self.contrast.setValue(1);second.addWidget(QLabel('Contrast'));second.addWidget(self.contrast)
        self.brightness=QSpinBox();self.brightness.setRange(-150,150);second.addWidget(QLabel('Brightness'));second.addWidget(self.brightness)
        self.add_button(second,'Apply preprocessing',lambda:self.analyze_page(self.page.value()-1))
        self.overlays={}
        for category in ('component','path','text','junction'):
            check=QCheckBox(category.title());check.setChecked(True);check.toggled.connect(self.redraw);second.addWidget(check);self.overlays[category]=check
        split=QSplitter();self.source_split=split;layout.addWidget(split,1);self.view=SourceView();self.view.setObjectName('visual.source');self.view.clicked.connect(self.source_click)
        left=QWidget();left_layout=QVBoxLayout(left);left_layout.setContentsMargins(0,0,0,0);pan=QHBoxLayout();left_layout.addLayout(pan)
        pan.addWidget(QLabel('Pan'))
        for label,dx,dy in [('←',-80,0),('→',80,0),('↑',0,-80),('↓',0,80)]:self.add_button(pan,label,lambda checked=False,x=dx,y=dy:(self.view.horizontalScrollBar().setValue(self.view.horizontalScrollBar().value()+x),self.view.verticalScrollBar().setValue(self.view.verticalScrollBar().value()+y)))
        self.net_labels=QCheckBox('Net labels');self.net_labels.toggled.connect(self.redraw);pan.addWidget(self.net_labels)
        left_layout.addWidget(self.view,1);left_layout.addWidget(QLabel('Solid: confirmed • dashed: proposed/unresolved • dotted: rejected\nSource-reviewed connectivity is not independent electrical verification.'));split.addWidget(left)
        right=QWidget();panel=QVBoxLayout(right);split.addWidget(right);split.setSizes([930,480])
        tools=QHBoxLayout();panel.addLayout(tools)
        for label,tool in [('Select','select'),('Component','component'),('Pin','pin'),('Trace','trace'),('Junction','junction'),('Split segment','split')]:self.add_button(tools,label,lambda checked=False,t=tool:self.set_tool(t),'visual.tool.'+tool)
        self.filter=QComboBox();self.filter.addItems(['Active decisions','All including rejected','CONFIRMED','PROPOSED','UNRESOLVED','REJECTED','Review Unknown Components','Review Ambiguous Values','Review Electrical Junctions','Review Terminal Mappings','Review Text Ownership','Review Conflicting Classifications','Inspect suppressed geometry','Terminal nets','All observed networks']);self.filter.currentTextChanged.connect(self.refresh_tree);panel.addWidget(self.filter)
        self.tree=QTreeWidget();self.tree.setHeaderLabels(['State / kind','Reference / value / evidence']);self.tree.setColumnWidth(0,180);self.tree.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection);self.tree.itemSelectionChanged.connect(self.choose);self.tree.setObjectName('visual.candidates');panel.addWidget(self.tree,1)
        self.evidence_summary=QLabel('Select a component to inspect separate geometry, text, value and terminal evidence.');self.evidence_summary.setObjectName('visual.evidence');self.evidence_summary.setWordWrap(True);self.evidence_summary.setTextFormat(Qt.TextFormat.PlainText);self.evidence_summary.setMaximumHeight(145);panel.addWidget(self.evidence_summary)
        form=QFormLayout();panel.addLayout(form)
        self.reference=QLineEdit();self.reference.setObjectName('visual.reference');form.addRow('Reference',self.reference)
        self.kind=QComboBox();self.kind.addItems(list(symbol_registry()));self.kind.setObjectName('visual.kind');form.addRow('Electrical type',self.kind)
        self.value=QLineEdit();self.value.setObjectName('visual.value');form.addRow('Original value / text',self.value)
        self.pins=QLineEdit();self.pins.setPlaceholderText('Explicit source IDs: 1:positive, 2:negative');self.pins.setObjectName('visual.pins');form.addRow('Pins: ID:function',self.pins)
        self.pin=QComboBox();self.pin.setObjectName('visual.pin');form.addRow('Pin to place / mark',self.pin)
        self.net=QLineEdit();self.net.setObjectName('visual.net');form.addRow('Explicit net label',self.net)
        self.domain=QComboBox();self.domain.addItems(['signal','signal_ground','chassis_ground','protective_earth','reference','power']);form.addRow('Electrical domain',self.domain)
        self.decision=QComboBox();self.decision.addItems(['unknown','connected','unconnected']);form.addRow('Crossing decision',self.decision)
        self.rotation=QDoubleSpinBox();self.rotation.setRange(-360,360);form.addRow('Overlay rotation',self.rotation)
        buttons=QHBoxLayout();panel.addLayout(buttons)
        self.add_button(buttons,'Apply edits',self.apply_edits,'visual.apply');self.add_button(buttons,'Confirm',self.confirm_selected,'visual.confirm');self.add_button(buttons,'Reject / remove',self.reject_selected,'visual.reject')
        more=QHBoxLayout();panel.addLayout(more)
        self.add_button(more,'Use text as value',self.use_text);self.add_button(more,'No-connect',self.no_connect);self.add_button(more,'Resize region',lambda:self.set_tool('resize'));self.add_button(more,'Reject remaining proposals',self.reject_remaining)
        decisions=QHBoxLayout();panel.addLayout(decisions);self.add_button(decisions,'Join selected routes',lambda:(self.decision.setCurrentText('connected'),self.set_tool('junction')));self.add_button(decisions,'Unconnected crossing',lambda:(self.decision.setCurrentText('unconnected'),self.set_tool('junction')))
        bottom=QHBoxLayout();layout.addLayout(bottom)
        self.add_button(bottom,'Undo',self.undo,'visual.undo');self.add_button(bottom,'Redo',self.redo)
        self.add_button(bottom,'Save reconstruction draft',self.save_draft,'visual.save_draft')
        self.provisional=QCheckBox('Allow explicitly provisional layout with unresolved candidates');self.provisional.setObjectName('visual.provisional');bottom.addWidget(self.provisional)
        self.add_button(bottom,'Plan perfboard…',self.plan_board,'visual.perfboard')
        self.add_button(bottom,'Provisional concept only',lambda:(self.provisional.setChecked(True),self.generate()),'visual.generate_provisional')
        self.add_button(bottom,'Generate Layout',self.generate,'visual.generate');self.add_button(bottom,'Close',self.reject)
        self.filter.addItem('Needs clarification')
        self.readiness=QLabel();self.readiness.setWordWrap(True);self.readiness.setObjectName('trace.readiness')
        left_layout.insertWidget(1,self.readiness)
        self.add_button(attachment_bar,'Show questions',self.show_questions,'trace.questions')
        checked=self.add_button(attachment_bar,'Confirm checked proposals',self.accept_checked,'trace.checked')
        checked.setToolTip('Accept reviewed two-terminal parts and complete observed paths between eligible contacts on this page. Uncertain parts require separate decisions.')
        self.page.valueChanged.connect(lambda value:self.navigate(value-1))
        self.refresh_tree();QTimer.singleShot(0,lambda:self.analyze_page(self.session.selected_pages[0] if self.session.selected_pages else 0))

    def add_button(self,layout,text,callback,name=''):
        button=QPushButton(text);button.setObjectName(name);button.clicked.connect(callback);layout.addWidget(button);return button
    def snapshot(self):
        self.history.append(self.session.model_dump_json());self.history=self.history[-50:];self.future=[]
        while len(self.history)>1 and sum(len(v) for v in self.history)>16_000_000:self.history.pop(0)
    def undo(self):
        if self.history:self.future.append(self.session.model_dump_json());self.session=VisualSession.model_validate_json(self.history.pop());self.refresh_tree();self.redraw()
    def redo(self):
        if self.future:self.history.append(self.session.model_dump_json());self.session=VisualSession.model_validate_json(self.future.pop());self.refresh_tree();self.redraw()
    def warn(self,error):self.status.setText(str(error))
    def set_tool(self,tool):
        self.tool=tool;self.clicks=[];self.trace_endpoints=[];self.trace_points=[]
        self.status.setText({'component':'Click two opposite region corners, then enter type, reference, value and explicit pins.','pin':'Select a component and source pin ID, then click its location.','trace':'Click a confirmed terminal marker, optional intermediate points, then the destination marker. Confirm the proposed route.','junction':'Select two or more confirmed routes in the list, then click their crossing. Choose connected/unconnected and confirm.','split':'Select a route and click on one segment to insert an explicit bend.','crop':'Click two opposite crop corners. Original source remains embedded.','resize':'Select a component and click two new region corners.'}.get(tool,'Select a region or list entry to inspect evidence.'))

    def navigate(self,index):
        self.cancel_analysis();self.selected=None
        self.include.blockSignals(True);self.include.setChecked(index in self.session.selected_pages);self.include.blockSignals(False)
        if index in self.frames:self.redraw();self.refresh_tree();self.fit_view()
        else:self.analyze_page(index)
    def include_page(self,included):
        self.snapshot();index=self.page.value()-1;pages=set(self.session.selected_pages)
        if included:pages.add(index)
        else:pages.discard(index)
        self.session.selected_pages=sorted(pages)
    def analyze_range(self):
        try:
            from .visual_document import page_range
            self.session.selected_pages=page_range(self.range.text(),self.page.maximum());self.pending_queue=self.session.selected_pages.copy();self.analyze_page(self.pending_queue.pop(0))
        except ValueError as exc:self.warn(exc)
    def recognize_all(self,region=False):
        if self.process and self.process.state()!=QProcess.ProcessState.NotRunning:return
        self.recognition_region=self.display_options().get('crop') if region else None
        if region and not self.recognition_region:self.warn('Crop a source region first');return
        self.overlays['text'].setChecked(False)
        self.recognizing=True;self.snapshot();self.analyze_page(self.page.value()-1)

    def review_attachment(self,accept):
        try:
            c=self.session.candidates.get(self.selected)
            if not c or c.evidence.get('record_type')!='terminal_attachment':raise ValueError('Select a proposed terminal attachment marker')
            component=self.session.confirmed_components().get(c.evidence['component'])
            if accept and (not component or c.evidence['pin'] not in component.pins):raise ValueError('Review the source component terminal first')
            self.snapshot();c.state='CONFIRMED' if accept else 'REJECTED';c.corrections.append('User accepted terminal attachment' if accept else 'User rejected terminal attachment')
            if not accept:
                for path in self.session.candidates.values():
                    if path.category=='path' and path.state!='CONFIRMED' and (c.evidence['component'],c.evidence['pin']) in path.endpoints:path.unresolved.append('User rejected a terminal attachment');path.state='UNRESOLVED'
            self.refresh_tree();self.redraw()
        except ValueError as exc:self.warn(exc)

    def toggle_crossing(self):
        c=self.session.candidates.get(self.selected)
        if not c or c.category not in ('junction','crossing'):self.warn('Select a source crossing or junction');return
        self.snapshot();c.evidence.pop('guided_review',None)
        c.decision={'covered':'unknown','unknown':'unconnected','unconnected':'connected','connected':'unknown'}[c.decision];c.state='PROPOSED';c.corrections.append('User changed crossing decision to '+c.decision)
        c.unresolved=[] if c.decision=='unconnected' else ['Review conductor routes before accepting this junction'];self.refresh_tree();self.redraw()

    def auto_trace(self):
        if self.process and self.process.state()!=QProcess.ProcessState.NotRunning:return
        self.auto_tracing=True;self.recognize_all()

    def review_circuit(self):
        from .net_ui import CircuitReview
        dialog=CircuitReview(self);dialog.exec()

    def selected_nets(self):
        from .net_review import is_net
        return [item.data(0,Qt.ItemDataRole.UserRole) for item in self.tree.selectedItems() if is_net(self.session.candidates[item.data(0,Qt.ItemDataRole.UserRole)])]

    def highlight_net(self):
        keys=self.selected_nets()
        if not keys:self.warn('Select a proposed or confirmed net group');return
        self.selected=keys[0];self.net_highlight=set(self.session.candidates[self.selected].evidence['members']);self.redraw()

    def review_nets(self,decision):
        try:
            from .net_review import review_net
            keys=self.selected_nets()
            if not keys:raise ValueError('Select one or more complete net groups')
            trial=self.session.model_copy(deep=True)
            for key in keys:review_net(trial,key,decision)
            self.snapshot();self.session=trial;self.refresh_tree();self.redraw();self.status.setText(str(len(keys))+' complete nets '+decision)
        except ValueError as exc:self.warn(exc)

    def edit_net(self):
        keys=self.selected_nets()
        if not keys:self.warn('Select a net group');return
        c=self.session.candidates[keys[0]];self.filter.setCurrentText('All including rejected');self.tree.clearSelection()
        for i in range(self.tree.topLevelItemCount()):
            item=self.tree.topLevelItem(i)
            if item.data(0,Qt.ItemDataRole.UserRole) in c.evidence['members']:item.setSelected(True)
        self.status.setText('Member paths selected. Edit labels/decisions, move component terminals, or split specific paths. All changes remain undoable.')

    def split_net(self):
        try:
            from .net_review import split_net
            keys=self.selected_nets()
            if not keys:raise ValueError('Select a complete net group')
            members=self.session.candidates[keys[0]].evidence['members'];value,ok=QInputDialog.getItem(self,'Split net','Connection to disconnect',members,0,False)
            if ok:self.snapshot();split_net(self.session,keys[0],[value]);self.refresh_tree();self.redraw()
        except ValueError as exc:self.warn(exc)

    def merge_nets(self):
        try:
            from .net_review import merge_nets
            keys=self.selected_nets()
            if len(keys)!=2:raise ValueError('Select two net groups; choose explicit confirmed source terminals to propose a merge')
            ends=[]
            for key in keys:
                options=[cid+':'+pin for cid,pin in self.session.candidates[key].evidence['terminals']];value,ok=QInputDialog.getItem(self,'Merge nets','Reviewed source terminal',options,0,False)
                if not ok:return
                ends.append(tuple(value.rsplit(':',1)))
            self.snapshot();key=merge_nets(self.session,keys,ends);self.refresh_tree();self.select_candidate(key);self.status.setText('Explicit merge proposed. Review source evidence, then confirm the complete net.')
        except ValueError as exc:self.warn(exc)

    def confirm_batch(self):
        try:
            keys=[item.data(0,Qt.ItemDataRole.UserRole) for item in self.tree.selectedItems()]
            if not keys:return
            self.snapshot();self.session.confirm_many(keys);self.refresh_tree();self.redraw()
            self.status.setText(str(len(keys))+' reviewed proposals confirmed; no automatic acceptance')
        except ValueError as exc:self.warn(exc)

    def preview_reviewed(self):
        try:
            from .schematic_layout import generate_project
            from .generic_packages import generic_packages
            from .schematic_ui import SchematicView
            session=self.session.model_copy(deep=True);session.provisional=True
            project=generate_project(reconstruct(self.source,session),{**self.library,**generic_packages()},True)
            if not hasattr(self,'logical_preview'):
                self.logical_preview=SchematicView();self.logical_preview.setObjectName('visual.logical_preview')
                self.logical_preview.setMinimumWidth(280);self.source_split.insertWidget(1,self.logical_preview);self.logical_preview.selected.connect(self.preview_selected)
            self.logical_preview.sync(project);self.logical_preview.show();self.source_split.setSizes([560,420,500]);QTimer.singleShot(0,lambda:(self.fit_view(),self.logical_preview.fitInView(self.logical_preview.sceneRect(),Qt.AspectRatioMode.KeepAspectRatio)))
        except ValueError as exc:self.warn(exc)

    def preview_selected(self,key):
        link=self.logical_preview.project.imported_schematic
        for ref,cid in link.component_ids.items():
            if cid==key:self.select_candidate(link.ir.components[ref].properties['visual_candidate']);break

    def analyze_page(self,index):
        if self.closed:return
        if self.process and self.process.state()!=QProcess.ProcessState.NotRunning:self.warn('Cancel current analysis before starting another');return
        self.cancelled=False
        if self.temp:self.temp.cleanup()
        self.temp=tempfile.TemporaryDirectory(prefix='DIYILC-visual-');folder=Path(self.temp.name)
        request={'source':self.source.content_base64,'suffix':'.'+self.source.format,'page':index,'options':{'contrast':self.contrast.value(),'brightness':self.brightness.value(),'grayscale':self.gray.isChecked(),'threshold':self.threshold.isChecked()}}
        request.update(recognition=self.recognizing,ocr=self.ocr.isChecked(),region=self.recognition_region,auto_trace=self.auto_tracing,junction_reviews=[c.model_dump(mode='json') for c in self.session.candidates.values() if c.page==index and c.category in ('junction','crossing') and c.state=='CONFIRMED'],components=[c.model_dump(mode='json') for c in self.session.candidates.values() if c.category=='component' and c.reference and c.page==index and c.state!='REJECTED'])
        (folder/'request.json').write_text(json.dumps(request),encoding='utf-8');self.process=QProcess(self)
        if getattr(sys,'frozen',False):program=sys.executable;args=['--visual-worker',str(folder/'request.json'),str(folder/'result.json')]
        else:
            executable=Path(sys.executable);windowless=executable.with_name('pythonw.exe');program=str(windowless if windowless.exists() else executable);args=['-m','diyilc.visual_worker',str(folder/'request.json'),str(folder/'result.json')]
        self.process.finished.connect(lambda *args:self.analysis_finished(folder,index));self.process.errorOccurred.connect(lambda error:self.warn('Worker process error: '+str(error)))
        self.timer=QTimer(self);self.timer.setSingleShot(True);self.timer.timeout.connect(self.analysis_timeout);self.timer.start(30000)
        self.status.setText('Analyzing page '+str(index+1)+' locally; Cancel is available.');self.process.start(program,args)
    def analysis_timeout(self):self.cancel_analysis();self.warn('Analysis cancelled: 30 second resource limit')
    def cancel_analysis(self):
        self.pending_queue=[];self.cancelled=True
        if self.process and self.process.state()!=QProcess.ProcessState.NotRunning:self.process.kill();self.process.waitForFinished(1000)
        if hasattr(self,'timer'):self.timer.stop()
    def analysis_finished(self,folder,index):
        self.timer.stop()
        if self.cancelled:return
        try:
            path=folder/'result.json'
            if not path.exists() or path.stat().st_size>40_000_000:raise ValueError('Decoder stopped or exceeded resource limits')
            result=json.loads(path.read_text(encoding='utf-8'))
            if not result['success']:raise ValueError(result['error'])
            d=result['document'];self.page.blockSignals(True);self.page.setMaximum(d['page_count']);self.page.setValue(index+1);self.page.blockSignals(False)
            self.include.blockSignals(True);self.include.setChecked(index in self.session.selected_pages);self.include.blockSignals(False)
            if len(self.frames)>=2:self.frames.pop(next(iter(self.frames)))
            metadata={k:v for k,v in d.items() if k not in ('original_png','processed_png','candidates','raster_regions','raster_segments')}
            if len(json.dumps({**self.session.pages,index:metadata}))>16_000_000:raise ValueError('Review-session vector evidence exceeds 16 MB; select fewer/smaller pages')
            self.frames[index]=d;self.session.pages[index]=metadata
            incoming=[VisualCandidate.model_validate(raw) for raw in d['candidates']]
            self.session.merge_recognition(incoming,index,self.recognition_region if self.recognizing else None)
            traced=self.auto_tracing;self.auto_tracing=False
            self.recognizing=False;self.recognition_region=None
            if traced:self.filter.setCurrentText('Terminal nets')
            self.status.setText(d['classification']+' — proposals are not electrical connections. '+ ' '.join(d.get('warnings',[])));self.refresh_tree();self.redraw();self.fit_view()
            if self.pending_queue:QTimer.singleShot(0,self.analyze_next)
        except (ValueError,OSError,KeyError) as exc:self.warn(exc);self.pending_queue=[]
    def analyze_next(self):
        if self.pending_queue and not self.cancelled:self.analyze_page(self.pending_queue.pop(0))

    def display_options(self):return self.session.display.setdefault(self.page.value()-1,{'rotation':0})
    def rotate_view(self,value):
        self.display_options()['rotation']=value;self.fit_view()
    def fit_view(self):
        if self.view.sceneRect().isEmpty():return
        self.view.resetTransform();self.view.rotate(self.display_options().get('rotation',0));self.view.fitInView(self.view.sceneRect(),Qt.AspectRatioMode.KeepAspectRatio)
    def deskew(self):
        d=self.frames.get(self.page.value()-1)
        if d:self.angle.setValue(-d['deskew_angle'])
    def clear_crop(self):self.display_options().pop('crop',None);self.redraw();self.fit_view()
    def show_questions(self):
        self.filter.setCurrentText('Needs clarification')
        if self.tree.topLevelItemCount():self.tree.setCurrentItem(self.tree.topLevelItem(0))

    def accept_checked(self):
        from .source_checks import checked_batch
        keys=checked_batch(self.session,self.page.value()-1)
        if not keys:
            self.status.setText('No eligible groups. Check the highlighted symbols and open ends.')
            self.show_questions();return
        try:
            self.snapshot();self.session.confirm_many(keys);self.refresh_tree();self.redraw()
            self.status.setText(f'Confirmed {len(keys)} reviewed proposals. Physical construction remains unverified.')
        except ValueError as exc:self.warn(exc)

    def refresh_tree(self,*args):
        from .source_checks import inspect_page
        parts,nets,self.questions=inspect_page(self.session,self.page.value()-1)
        packages=sum(not c.package_choice for c in parts.values())
        verified=sum(c.state=='CONFIRMED' for c in parts.values())
        self.readiness.setText(f'{len(parts)} components recognized • {len(nets)} proposed nets • '
            f'{len(self.questions)} need clarification • {packages} packages to select\n'
            f'{verified} components source-reviewed. Physical routing and construction review pending.')
        self.loading=True;self.tree.clear()
        for c in self.session.candidates.values():
            if c.page!=self.page.value()-1:continue
            mode=self.filter.currentText()
            if mode=='Needs clarification' and c.id not in self.questions:continue
            if c.evidence.get('suppressed') and mode not in ('All including rejected','Inspect suppressed geometry'):continue
            if mode=='Inspect suppressed geometry' and not c.evidence.get('suppressed'):continue
            if mode=='Review Conflicting Classifications' and not c.evidence.get('conflicts'):continue
            if mode=='Active decisions' and c.state=='REJECTED' or mode in ('CONFIRMED','PROPOSED','UNRESOLVED','REJECTED') and c.state!=mode:continue
            from .net_review import is_net
            if mode=='Terminal nets' and not (is_net(c) and (len(c.evidence.get('terminals',[]))>=2 or c.net_name) and c.state!='REJECTED'):continue
            if mode=='All observed networks' and not is_net(c):continue
            if mode=='Active decisions' and c.category=='text' and c.method.startswith('recognition:'):continue
            if mode=='Review Text Ownership' and c.category!='text':continue
            if mode=='Review Unknown Components' and not (c.category=='component' and c.kind=='unknown'):continue
            if mode=='Review Ambiguous Values' and not (c.category=='component' and any('value' in v.lower() or 'OCR' in v for v in c.unresolved)):continue
            if mode=='Review Electrical Junctions' and c.category not in ('junction','crossing'):continue
            if mode=='Review Terminal Mappings' and not (c.category=='component' and any('terminal' in v.lower() or 'pin' in v.lower() for v in c.unresolved)):continue
            item=QTreeWidgetItem([c.state+' '+c.category,(c.reference+' '+c.value if c.category=='component' else c.net_name or c.text or c.decision)+' | '+c.method]);item.setData(0,Qt.ItemDataRole.UserRole,c.id);self.tree.addTopLevelItem(item)
            if c.id==self.selected:item.setSelected(True)
        self.loading=False
    def choose(self):
        if self.loading:return
        item=self.tree.currentItem()
        if not item:return
        self.selected=item.data(0,Qt.ItemDataRole.UserRole);c=self.session.candidates[self.selected]
        if c.category=='component':
            parts=c.evidence.get('recognition_evidence',{});geometry=parts.get('geometry') or {}
            self.evidence_summary.setText('Reference: '+(c.reference or 'unassigned')+' | Value: '+(c.value or 'unassigned')+' | Family: '+c.kind+' | Terminals: '+str(len(c.pins))+' | Review: '+c.state+'\nGeometry: '+geometry.get('method',c.method)+'\nText: '+c.evidence.get('text_method','manual/native')+'\nConflicts: '+(json.dumps(c.evidence.get('conflicts',[]),ensure_ascii=False) if c.evidence.get('conflicts') else 'none recorded')+'\nAlternatives: '+str(len(c.evidence.get('value_assignments',[]))))
        else:self.evidence_summary.setText(c.method+'\n'+json.dumps(c.evidence,ensure_ascii=False)[:1400])
        if c.category=='component':self.editing_component=c.id
        for widget,value in ((self.reference,c.reference),(self.value,c.value if c.category=='component' else c.text),(self.pins,', '.join(p+':'+f for p,f in c.functions.items())),(self.net,c.net_name)):widget.setText(value)
        self.kind.setCurrentText(c.kind);self.domain.setCurrentText(c.domain);self.decision.setCurrentText('unknown' if c.decision=='covered' else c.decision);self.rotation.setValue(c.rotation);self.pin.clear();self.pin.addItems(list(c.functions))
        if hasattr(self,'logical_preview') and self.logical_preview.project and c.category=='component':
            link=self.logical_preview.project.imported_schematic
            cid=link.component_ids.get(c.reference)
            for node in self.logical_preview.nodes.values():node.setSelected(node.cid==cid)
        self.status.setText(c.id+' | page '+str(c.page+1)+' | '+c.method+' | '+c.state+' | '+', '.join(c.unresolved));self.redraw()
        if c.category=='component':self.view.ensureVisible(QRectF(*c.bounds),20,20)
        if self.filter.currentText()=='Needs clarification' and c.id in self.questions:
            self.evidence_summary.setText((c.reference or 'Connection')+' — '+' '.join(self.questions[c.id]))
            self.view.fitInView(QRectF(*c.bounds).adjusted(-60,-60,60,60),Qt.AspectRatioMode.KeepAspectRatio)
    def select_candidate(self,key):
        self.selected=key
        for i in range(self.tree.topLevelItemCount()):
            item=self.tree.topLevelItem(i)
            if item.data(0,Qt.ItemDataRole.UserRole)==key:self.tree.setCurrentItem(item);self.tree.scrollToItem(item);break
    def source_click(self,point):
        p=(point.x(),point.y());c=self.session.candidates.get(self.selected)
        if self.tool in ('component','resize','crop'):
            self.clicks.append(p)
            if len(self.clicks)<2:self.status.setText('Click the opposite corner');return
            a,b=self.clicks;self.clicks=[];bounds=(min(a[0],b[0]),min(a[1],b[1]),abs(a[0]-b[0]),abs(a[1]-b[1]))
            if min(bounds[2:])<1:self.warn('Choose a nonempty region');return
            self.snapshot()
            if self.tool=='crop':self.display_options()['crop']=bounds;self.redraw();self.fit_view();return
            if self.tool=='resize' and c and c.category=='component':c.bounds=bounds;c.state='PROPOSED';c.corrections.append('Manual region resize');key=c.id
            else:
                candidate=VisualCandidate(page=self.page.value()-1,bounds=bounds,method='manual region selection');self.session.candidates[candidate.id]=candidate;key=candidate.id
            self.refresh_tree();self.select_candidate(key);self.set_tool('select');return
        if self.tool=='pin':
            if not c or c.category!='component' or not self.pin.currentText():self.warn('Apply explicit pin IDs/functions to a component first');return
            self.snapshot();c.pins[self.pin.currentText()]=p;c.state='PROPOSED';c.corrections.append('Manual source terminal position');self.redraw();return
        endpoint=self.terminal_at(point)
        if self.tool in ('trace','select') and self.ambiguous_terminal:return
        if self.tool=='trace':
            if not self.trace_endpoints:
                if not endpoint:self.warn('Start at an explicit confirmed terminal marker');return
                self.trace_endpoints=[endpoint];self.trace_points=[p];self.status.setText('Click bends or a destination terminal marker');return
            self.trace_points.append(p)
            if endpoint:
                if endpoint==self.trace_endpoints[0]:self.warn('Choose a distinct terminal');return
                self.snapshot();route=VisualCandidate(category='path',page=self.page.value()-1,points=self.trace_points.copy(),endpoints=[self.trace_endpoints[0],endpoint],method='manual terminal-to-terminal trace',net_name=self.net.text(),domain=self.domain.currentText());self.session.candidates[route.id]=route;self.refresh_tree();self.select_candidate(route.id);self.set_tool('select')
            return
        if self.tool=='junction':
            routes=[item.data(0,Qt.ItemDataRole.UserRole) for item in self.tree.selectedItems() if self.session.candidates[item.data(0,Qt.ItemDataRole.UserRole)].category=='path']
            if self.decision.currentText()=='connected':p=self.snap_junction(p,routes)
            self.snapshot();junction=VisualCandidate(category='junction',page=self.page.value()-1,points=[p],routes=routes,method='manual crossing decision',decision=self.decision.currentText());self.session.candidates[junction.id]=junction;self.refresh_tree();self.select_candidate(junction.id);self.set_tool('select');return
        if self.tool=='split' and c and c.category=='path':
            for i,(a,b) in enumerate(zip(c.points,c.points[1:])):
                projected=self.project_point(p,a,b)
                if math.dist(p,projected)<=self.hit_radius():self.snapshot();c.points.insert(i+1,projected);c.corrections.append('Manual segment split');self.redraw();return
            self.warn('Click precisely on the selected segment; no gap bridge is inferred');return
        if endpoint:
            self.select_candidate(endpoint[0]);self.pin.setCurrentText(endpoint[1]);return
        for item in self.view.scene().items(point):
            key=item.data(0)
            if key in self.session.candidates:self.select_candidate(key);return

    def hit_radius(self):return 8/max(.001,math.hypot(self.view.transform().m11(),self.view.transform().m12()))
    def project_point(self,p,a,b):
        dx=b[0]-a[0];dy=b[1]-a[1];den=dx*dx+dy*dy;t=max(0,min(1,((p[0]-a[0])*dx+(p[1]-a[1])*dy)/den)) if den else 0
        return (a[0]+t*dx,a[1]+t*dy)
    def snap_junction(self,p,routes):
        if len(routes)<2:return p
        from .schematic_import import point_on_segment
        first=self.session.candidates[routes[0]].points;second=self.session.candidates[routes[1]].points
        for a,b in list(zip(first,first[1:]))[:200]:
            for c,d in list(zip(second,second[1:]))[:200]:
                dx=b[0]-a[0];dy=b[1]-a[1];ex=d[0]-c[0];ey=d[1]-c[1];det=dx*ey-dy*ex
                if abs(det)>1e-9:
                    t=((c[0]-a[0])*ey-(c[1]-a[1])*ex)/det;candidate=(a[0]+t*dx,a[1]+t*dy)
                else:candidate=self.project_point(p,a,b)
                if math.dist(candidate,p)<=self.hit_radius() and point_on_segment(candidate,a,b) and point_on_segment(candidate,c,d):return candidate
        return p
    def terminal_at(self,point):
        radius=self.hit_radius();hits=[];self.ambiguous_terminal=False
        for c in self.session.confirmed_components().values():
            if c.page==self.page.value()-1:
                for pin,p in c.pins.items():
                    distance=math.hypot(point.x()-p[0],point.y()-p[1])
                    if distance<=radius:hits.append((distance,c.id,pin))
        hits.sort()
        if not hits:return None
        if len(hits)>1 and abs(hits[0][0]-hits[1][0])<self.hit_radius()/16:
            self.ambiguous_terminal=True
            self.warn('Overlapping terminal markers: zoom in or move the source-pin overlays; no terminal was selected');return None
        return (hits[0][1],hits[0][2])
    def apply_edits(self):
        try:
            c=self.session.candidates.get(self.selected)
            if not c:return
            self.snapshot()
            if c.category=='component':
                functions={}
                for item in self.pins.text().split(','):
                    if not item.strip():continue
                    pin,function=item.strip().split(':',1)
                    if not pin or not function or pin in functions:raise ValueError('Use distinct explicit pin IDs and functions')
                    functions[pin]=function
                c.reference=self.reference.text().strip();c.kind=self.kind.currentText();c.value=self.value.text();c.functions=functions;c.pins={p:v for p,v in c.pins.items() if p in functions};self.pin.clear();self.pin.addItems(list(functions))
                angle=self.rotation.value()-c.rotation
                if angle:
                    x,y,w,h=c.bounds;cx=x+w/2;cy=y+h/2;rad=math.radians(angle)
                    c.pins={pin:(cx+(p[0]-cx)*math.cos(rad)-(p[1]-cy)*math.sin(rad),cy+(p[0]-cx)*math.sin(rad)+(p[1]-cy)*math.cos(rad)) for pin,p in c.pins.items()}
                    c.rotation=self.rotation.value()
            c.net_name=self.net.text().strip();c.domain=self.domain.currentText();c.decision=self.decision.currentText();c.state='PROPOSED';c.corrections.append('User edited properties');c.unresolved=[];self.refresh_tree();self.redraw()
        except ValueError as exc:self.warn(exc)
    def confirm_selected(self):
        try:
            if self.selected:self.snapshot();self.session.confirm(self.selected);self.refresh_tree();self.redraw()
        except ValueError as exc:self.warn(exc)
    def reject_selected(self):
        self.snapshot()
        for item in self.tree.selectedItems():
            c=self.session.candidates[item.data(0,Qt.ItemDataRole.UserRole)];c.state='REJECTED';c.corrections.append('User rejected / removed')
        self.refresh_tree();self.redraw()
    def reject_remaining(self):
        self.snapshot()
        for c in self.session.candidates.values():
            if c.page==self.page.value()-1 and c.state in ('PROPOSED','UNRESOLVED'):c.state='REJECTED';c.corrections.append('User rejected remaining proposals')
        self.refresh_tree();self.redraw()
    def use_text(self):
        text=self.session.candidates.get(self.selected);target=self.editing_component
        if text and text.category=='text' and target:
            old_owner=text.evidence.get('owner')
            if old_owner and old_owner!=target:
                if text.evidence.get('ownership_role') in ('reference','terminal'):self.warn('Reference or pin text already has an owner. Correct that identity explicitly before using it as a value.');return
                old=self.session.candidates.get(old_owner)
                if old and old.state=='CONFIRMED':self.warn('Text belongs to a confirmed component. Explicitly edit that reviewed component before reassignment.');return
            self.snapshot()
            if old_owner and old_owner!=target and old_owner in self.session.candidates:
                old=self.session.candidates[old_owner];old.value='';old.corrections.append('User reassigned value text to '+target);old.unresolved.append('Value text explicitly reassigned; select replacement')
            text.evidence['owner']=target;text.corrections.append('User reassigned text ownership');self.session.candidates[target].corrections.append('User assigned source text '+text.id)
            self.select_candidate(target);self.value.setText(text.text);self.status.setText('Text copied as a proposal. Apply edits and confirm its ownership.')
    def no_connect(self):
        c=self.session.candidates.get(self.selected)
        if not c or c.category!='component' or self.pin.currentText() not in c.pins:self.warn('Select a component pin with a source position');return
        self.snapshot();n=VisualCandidate(category='no_connect',page=c.page,points=[c.pins[self.pin.currentText()]],endpoints=[(c.id,self.pin.currentText())],method='manual explicit no-connect');self.session.candidates[n.id]=n;self.refresh_tree();self.select_candidate(n.id)

    def redraw(self,*args):
        scene=self.view.scene();scene.clear();index=self.page.value()-1;document=self.frames.get(index)
        if not document:return
        paper=scene.addRect(QRectF(0,0,document['width'],document['height']),QPen(Qt.PenStyle.NoPen),QBrush(QColor('white')));paper.setZValue(-11)
        pixmap=QPixmap();pixmap.loadFromData(base64.b64decode(document['original_png'] if self.original.isChecked() else document['processed_png']));image=scene.addPixmap(pixmap);image.setTransform(QTransform.fromScale(document['width']/pixmap.width(),document['height']/pixmap.height()));image.setZValue(-10)
        for c in self.session.candidates.values():
            from .net_review import is_net
            if c.evidence.get('suppressed') and self.filter.currentText()!='Inspect suppressed geometry':continue
            group='path' if is_net(c) or c.evidence.get('record_type')=='terminal_attachment' else 'junction' if c.category in ('junction','crossing','no_connect') else c.category
            if c.page!=index or not self.overlays[group].isChecked() or c.state=='REJECTED' and not self.show_rejected.isChecked():continue
            color={'CONFIRMED':'#147748','PROPOSED':'#b76b00','UNRESOLVED':'#a32a2a','REJECTED':'#777777'}[c.state];pen=QPen(QColor(color),2);pen.setCosmetic(True)
            if c.id==self.selected or c.id in getattr(self,'net_highlight',set()):pen.setColor(QColor('#ff7b00'));pen.setWidth(3)
            if 'named-net' in c.method:pen.setStyle(Qt.PenStyle.DashDotLine)
            if c.state!='CONFIRMED':pen.setStyle(Qt.PenStyle.DotLine if c.state=='REJECTED' else Qt.PenStyle.DashLine)
            if c.category=='component':
                item=scene.addRect(QRectF(*c.bounds),pen);item.setTransformOriginPoint(c.bounds[0]+c.bounds[2]/2,c.bounds[1]+c.bounds[3]/2);item.setRotation(c.rotation)
                label=scene.addText(c.state[:1]+' '+c.reference+' '+c.value);label.setDefaultTextColor(QColor(color));label.setPos(c.bounds[0],c.bounds[1]-18);label.setData(0,c.id)
                for pin,(x,y) in c.pins.items():
                    marker=scene.addEllipse(x-3,y-3,6,6,pen,QBrush(QColor('white')));marker.setData(0,c.id);marker.setToolTip(c.reference+':'+pin+' '+c.functions[pin]);label=scene.addText(pin);label.setPos(x+3,y-10);label.setDefaultTextColor(QColor(color))
            elif c.category=='path' and c.points:
                path=QPainterPath(QPointF(*c.points[0]))
                for p in c.points[1:]:path.lineTo(*p)
                item=scene.addPath(QPainterPath() if c.evidence.get('no_drawn_chord') else path,pen)
                for segment in c.evidence.get('source_segments',[])[1:]:
                    if not segment:continue
                    extra=QPainterPath(QPointF(*segment[0]))
                    for point in segment[1:]:extra.lineTo(*point)
                    overlay=scene.addPath(extra,pen);overlay.setData(0,c.id)
                if c.net_name and (self.net_labels.isChecked() or c.id==self.selected or 'named-net' in c.method):label=scene.addText(c.net_name+' ['+c.domain+']');label.setPos(*c.points[len(c.points)//2]);label.setDefaultTextColor(QColor(color))
            elif c.evidence.get('record_type')=='terminal_attachment' and c.points:
                x,y=c.points[0];item=scene.addEllipse(x-4,y-4,8,8,pen);item.setToolTip(c.text)
            elif is_net(c):
                if c.id!=self.selected:continue
                item=scene.addRect(QRectF(*c.bounds),pen)
                for segment in c.evidence.get('source_segments_by_page',{}).get(str(index),c.evidence.get('source_segments',[])):
                    if not segment:continue
                    path=QPainterPath(QPointF(*segment[0]))
                    for point in segment[1:]:path.lineTo(*point)
                    overlay=scene.addPath(path,QPen(QColor('#ff7b00'),3));overlay.setData(0,c.id)
                for cid,pin in c.evidence.get('terminals',[]):
                    comp=self.session.candidates.get(cid)
                    if comp and comp.page==index and pin in comp.pins:
                        x,y=comp.pins[pin];scene.addEllipse(x-5,y-5,10,10,QPen(QColor('#ff7b00'),3))
            elif c.category=='text':item=scene.addRect(QRectF(*c.bounds),pen);item.setToolTip(c.text)
            elif c.points:
                x,y=c.points[0];item=scene.addEllipse(x-5,y-5,10,10,pen,QBrush(QColor(color)) if c.decision=='connected' else QBrush());label=scene.addText('×' if c.category=='no_connect' else '?' if c.decision=='unknown' else '+' if c.decision=='connected' else 'NC');label.setPos(x+5,y-10)
            else:continue
            item.setData(0,c.id);item.setToolTip(c.id+' | '+c.state+' | '+c.method)
            if c.id==self.selected:item.setOpacity(.7)
        crop=self.display_options().get('crop')
        if crop:
            items=scene.items();clip=scene.addRect(QRectF(*crop),QPen(Qt.PenStyle.NoPen),QBrush(Qt.BrushStyle.NoBrush));clip.setFlag(QGraphicsItem.GraphicsItemFlag.ItemClipsChildrenToShape)
            for item in items:
                if item.parentItem() is None:item.setParentItem(clip)
        scene.setSceneRect(QRectF(*crop) if crop else QRectF(0,0,document['width'],document['height']))

    def save_draft(self):
        path,_=QFileDialog.getSaveFileName(self,'Save portable reconstruction draft','','DIYILC project (*.diyilc)')
        if path:
            from .model import save,Project
            from .schematic_ir import SchematicIR,ImportedSchematic
            ir=SchematicIR(source=self.source,visual_review=self.session);project=Project(name='Visual reconstruction draft',instrument_type='general',imported_schematic=ImportedSchematic(ir=ir,component_ids={},pin_maps={},net_ids={},generated_wires={}))
            save(project,Path(path));self.status.setText('Portable draft saved with original source and review decisions')
    def plan_board(self):
        from .board_ui import Planner
        trial=self.session.model_copy(deep=True)
        trial.provisional=bool(trial.unresolved_count())
        try:
            review=Planner(reconstruct(self.source,trial),self)
            if review.exec():
                self.project=review.project
                self.accept()
        except (ValueError,KeyError) as exc:self.warn(exc)

    def generate(self):
        try:
            self.session.provisional=self.provisional.isChecked();ir=reconstruct(self.source,self.session)
            from .schematic_ui import ImportReview
            from .generic_packages import generic_packages
            review=ImportReview(ir,{**self.library,**generic_packages()},self)
            if review.exec()==QDialog.DialogCode.Accepted:self.project=review.project;self.accept()
        except (ValueError,KeyError) as exc:self.warn(exc)
    def done(self,result):
        self.closed=True
        self.cancel_analysis()
        if self.temp:self.temp.cleanup();self.temp=None
        super().done(result)

def open_visual(window,existing=False):
    try:
        link=window.project.imported_schematic
        if existing and link and link.ir.visual_review:source=link.ir.source;session=link.ir.visual_review
        else:
            path,_=QFileDialog.getOpenFileName(window,'Import schematic image/PDF','','Schematics (*.pdf *.svg *.png *.jpg *.jpeg)')
            if not path:return
            path=Path(path)
            if path.stat().st_size>20_000_000:raise ValueError('Source exceeds 20 MB')
            if path.suffix.lower() not in ('.pdf','.svg','.png','.jpg','.jpeg'):raise ValueError('Unsupported visual format')
            source=source_reference(path,path.read_bytes(),path.suffix.lower()[1:],'manual_assisted');session=None
        dialog=VisualWorkspace(source,window.definitions,window,session)
        if dialog.exec()==QDialog.DialogCode.Accepted:window.replace(dialog.project)
    except (ValueError,OSError) as exc:QMessageBox.warning(window,'Visual schematic import',str(exc))
