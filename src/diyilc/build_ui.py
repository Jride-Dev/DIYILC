"""Beginner controls over the same desktop project, undo stack and renderer."""
from importlib.resources import files
from pathlib import Path
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDockWidget, QFileDialog, QTextBrowser,
    QHBoxLayout, QLabel, QMessageBox, QPushButton, QScrollArea, QTableWidget,
    QTableWidgetItem, QToolBar, QVBoxLayout, QWidget)
from .assembly import WARNING, create, eligibility, plan, regenerate, PITCH
from .model import Project, load
from .schematic_import import read_source
from .user_data import preferences, set_preference

ACCENT = 'color:#65e1ce; font-weight:600; font-size:14pt'
PRIMARY = 'background:#11746f; color:white; font-weight:600; padding:10px; border-radius:5px'
BUTTON = 'QPushButton {padding:7px; border:1px solid #476175; border-radius:4px} QPushButton:hover {background:#304a60}'


def setting(key, default):
    try:
        return preferences().get(key, default)
    except (OSError,ValueError):
        return default


def remember(key, value):
    try:
        set_preference(key, value)
    except (OSError,ValueError):
        pass


def recent(path):
    if path:
        remember('recent', [str(path)] + [p for p in setting('recent',[]) if p != str(path)][:4])


def button(layout, title, callback, primary=False):
    b = QPushButton(title)
    b.setObjectName('build.' + title)
    b.setStyleSheet(PRIMARY if primary else BUTTON)
    b.clicked.connect(lambda: callback())
    layout.addWidget(b)
    return b


def row(layout):
    line = QHBoxLayout()
    layout.addLayout(line)
    return line


def label(layout, text, style=''):
    widget = QLabel(text, wordWrap=True, textFormat=Qt.TextFormat.PlainText)
    widget.setStyleSheet(style)
    layout.addWidget(widget)
    return widget


def welcome(window, force=False):
    from .beta_ui import show_document
    if not force and setting('welcome_dismissed',False):
        return
    dialog = QDialog(window)
    dialog.setObjectName('beta.welcome')
    dialog.setWindowTitle('Welcome to DIYILC')
    dialog.setMinimumWidth(490)
    box = QVBoxLayout(dialog)
    box.setContentsMargins(26,22,26,22)
    label(box,'DIYILC', 'font-weight:bold; font-size:26pt; color:#65e1ce')
    label(box,'Do-It-Yourself Instrument Layout Creator')
    mode = QComboBox()
    mode.addItems(['DIY Mode','Expert Mode'])
    mode.setCurrentIndex(window.build.selector.currentIndex())
    mode.currentIndexChanged.connect(window.build.selector.setCurrentIndex)
    box.addWidget(mode)

    def launch(callback):
        dialog.accept()
        callback()

    button(box,'Build from a schematic',lambda: launch(window.build.import_file),True)
    button(box,'Design my own circuit',lambda: launch(window.build.design))
    button(box,'Open existing project',lambda: launch(window.open))
    label(box,'Recent projects',ACCENT)
    paths = [Path(p) for p in setting('recent',[]) if isinstance(p,str) and Path(p).is_file()]
    if not paths:
        label(box,'Saved projects will appear here.')
    for path in paths:
        button(box,path.name,lambda p=path: launch(lambda: window.build.open_path(p))).setToolTip(str(path))
    label(box,'Example projects',ACCENT)
    examples = row(box)
    button(examples,'Audio attenuator',lambda: launch(window.build.example))
    button(examples,'Booster',lambda: launch(lambda: window.replace(load(Path(str(files('diyilc')/'assets/schematics/C_primary_booster.diyilc'))))))
    help_row = row(box)
    button(help_row,'Quick Start',lambda: show_document(dialog,'QUICK_START.md'))
    button(help_row,'Documentation',lambda: show_document(dialog,'README.md'))
    hide = QCheckBox('Skip this screen on startup')
    hide.setChecked(setting('welcome_dismissed',True))
    box.addWidget(hide)
    button(box,'Continue',dialog.accept)
    if dialog.exec():
        remember('welcome_dismissed',hide.isChecked())

def parts_table(layout, project):
    groups = {}
    state = project.assembly
    for ref, cid in project.imported_schematic.component_ids.items():
        part = project.components[cid]
        key = (part.properties['source_value'], *state.purchasing.get(ref, ('','')))
        groups.setdefault(key, []).append(ref)
    table = QTableWidget(len(groups),8)
    table.setHorizontalHeaderLabels(['Reference','Qty','Part','Value','Package','Manufacturer','Part number','Verification'])
    table.verticalHeader().hide()
    for i, ((value,maker,number), refs) in enumerate(groups.items()):
        fields = [', '.join(refs),str(len(refs)),'Resistor',value,f'Axial · {state.span*PITCH:.2f} mm',maker,number,'Generic · check fit']
        for j,text in enumerate(fields):
            item = QTableWidgetItem(text)
            if j not in (5,6):
                item.setFlags(Qt.ItemFlag.ItemIsEnabled)
            table.setItem(i,j,item)
    table.resizeColumnsToContents()
    table.setMinimumSize(810,142)
    layout.addWidget(table)
    label(layout,'Enter supplier details if known. These notes do not verify a manufacturer match or change the pin map.')
    def save():
        for i,refs in enumerate(groups.values()):
            for ref in refs:
                state.purchasing[ref] = tuple(table.item(i,j).text() for j in (5,6))
        return state.purchasing
    return save


def preview(project):
    return '\n'.join(s.title + '   ' + s.text for s in plan(project) if s.owner and not s.title.startswith('Check '))

class BuildTools:
    def __init__(self, w):
        self.w = w
        self.expert = w.findChildren(QDockWidget) + w.findChildren(QToolBar)
        self.hidden = []
        self.selector = QComboBox()
        self.selector.addItems(['DIY Mode','Expert Mode'])
        self.selector.setCurrentIndex(1)
        w.menuBar().setCornerWidget(self.selector)
        menu = w.menuBar().addMenu('Build')
        menu.addAction('Welcome',lambda: welcome(w,True))
        menu.addAction('Build from a schematic',self.import_file)
        menu.addAction('Audio attenuator example',self.example)
        menu.addAction('Resolve build questions',self.guided)
        menu.addAction('Construction readiness',self.readiness)
        menu.addAction('Plan physical assembly…',self.plan_board)
        menu.addAction('Parts list',self.parts)
        for title,preset in [('Component side','top'),('Solder side','bottom'),('Isometric','iso'),('Wiring view','wire'),('Current step','step')]:
            menu.addAction(title,lambda checked=False,key=preset:self.camera(key))
        menu.addAction('Review output RC networks',self.networks)
        menu.addAction('Output network example',self.network_example)
        menu.addAction('Preview new jumper routes',self.rebuild)
        self.dock = QDockWidget('DIY   /   Build guide',w)
        self.dock.setFeatures(QDockWidget.DockWidgetFeature.NoDockWidgetFeatures)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        pane = QWidget()
        scroll.setWidget(pane)
        scroll.setMinimumWidth(354)
        self.dock.setWidget(scroll)
        w.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea,self.dock)
        self.dock.hide()
        box = QVBoxLayout(pane)
        box.setSpacing(9)
        button(box,'Build from a schematic',self.import_file,True)
        line = row(box)
        button(line,'Parts list',self.parts)
        button(line,'Save project',lambda:w.save())
        button(box,'Resolve build questions',self.guided,True)
        button(box,'Construction readiness',self.readiness)
        button(box,'Plan physical assembly…',self.plan_board)
        line=row(box)
        for title,preset in [('Top','top'),('Bottom','bottom'),('Isometric','iso'),('Step','step')]:
            button(line,title,lambda checked=False,key=preset:self.camera(key))
        self.status = label(box,'')
        button(box,'Show technical details',self.details)
        self.network_button = button(box,'Review output RC networks',self.networks)
        self.count = label(box,'','color:#ffb36b; font-weight:bold')
        self.title = label(box,'',ACCENT)
        self.detail = label(box,'','font-size:11pt')
        line = row(box)
        self.prev = button(line,'Back',lambda:self.go(-1))
        self.replay = button(line,'Replay',lambda:self.go(0))
        self.next = button(line,'Next',lambda:self.go(1))
        self.mark = button(box,'Mark complete',self.complete,True)
        self.checklist=QComboBox()
        self.checklist.setObjectName("build.checklist")
        self.checklist.activated.connect(lambda i:self.go(i-self.w.project.assembly.index))
        box.addWidget(self.checklist)
        label(box,'Checkmarks track your progress only.')
        button(box,'Check my work',self.check)
        button(box,'Preview new jumper routes',self.rebuild)
        line = row(box)
        button(line,'Show wiring',lambda:self.face(True))
        button(line,'Fit',lambda:w.viewport.fit())
        button(line,'Reset',lambda:self.face(False))
        line = row(box)
        self.board = QCheckBox('Board')
        self.parts_visible = QCheckBox('Parts')
        self.labels = QCheckBox('Labels')
        for item in (self.board,self.parts_visible,self.labels):
            item.setChecked(item != self.labels)
            line.addWidget(item)
            item.toggled.connect(self.visibility)
        label(box,'Drag to orbit · Middle drag to pan · Scroll to zoom')
        label(box,WARNING,'color:#ffbf80')
        box.addStretch()
        self.selector.currentIndexChanged.connect(self.switch)

    def switch(self, index):
        w = self.w
        w.set_tool('select')
        if not index:
            self.hidden = [widget for widget in self.expert if not widget.isHidden()]
            for widget in self.hidden:
                widget.hide()
            self.previous = w.modes.currentText()
            self.previous_labels = w.viewport.labels_visible
            self.dock.show()
            w.modes.setCurrentText('3D Layout')
            self.sync()
            self.go(0)
        else:
            self.dock.hide()
            for widget in self.hidden:
                widget.show()
            self.visibility()
            w.modes.setCurrentText(self.previous)
            w.refresh()
        remember('interface',self.selector.currentText())

    def visibility(self):
        view = self.w.viewport
        expert = self.selector.currentIndex()
        for actor in getattr(view,'board_actors',[]):
            actor.SetVisibility(bool(expert or self.board.isChecked()))
        for actor,(key,_) in view.actors.items():
            if key in self.w.project.components:
                actor.SetVisibility(bool(expert or self.parts_visible.isChecked()))
        for label_actor in view.labels:
            if label_actor.GetObjectName()=="board_reference":
                label_actor.SetVisibility(bool(expert or self.parts_visible.isChecked()))
        view.terminal_labels(self.previous_labels if expert else self.labels.isChecked() and self.parts_visible.isChecked())

    def networks(self):
        from .compensation_ui import NetworkReview
        NetworkReview(self.w).exec()

    def network_example(self):
        from .schematic_layout import generate_project
        ir = read_source(str(files('diyilc')/'assets/schematics/rc-output.xml'))
        project = generate_project(ir,acknowledged=True,preset='amplifier')
        self.w.replace(project)
        if self.w.project is project:
            self.networks()

    def design(self):
        self.w.replace(Project())
        self.selector.setCurrentIndex(1)

    def open_path(self,path):
        try:
            self.w.replace(load(path),path)
        except (ValueError,OSError) as error:
            QMessageBox.warning(self.w,'Open project',str(error))

    def example(self):
        self.import_file(str(files('diyilc')/'assets/schematics/audio-pad.xml'))

    def import_file(self, path=None):
        if not path:
            path,_ = QFileDialog.getOpenFileName(self.w,'1   Choose a schematic','','Circuit (*.kicad_sch *.xml *.net *.pdf *.svg *.png *.jpg *.jpeg)')
        if not path:
            return
        try:
            ir = read_source(path)
            if ir.source.recognition != 'structured':
                from .visual_ui import VisualWorkspace
                dialog = VisualWorkspace(ir.source,self.w.definitions,self.w,None)
                if dialog.exec():
                    self.w.replace(dialog.project)
                return
            try:
                eligibility(ir,self.w.definitions)
            except ValueError as exc:
                from .board_parts import options
                if ir.components and all(options(c) for c in ir.components.values()):
                    from .board_ui import Planner
                    dialog=Planner(ir,self.w)
                    if dialog.exec():
                        self.w.replace(dialog.project)
                        if self.w.project is dialog.project:
                            self.w.clean=''
                            self.camera('iso')
                    return
                if QMessageBox.question(self.w,'Build unavailable',str(exc)+'\nOpen the original Expert review?') == QMessageBox.StandardButton.Yes:
                    from .schematic_ui import ImportReview
                    review = ImportReview(ir,self.w.definitions,self.w)
                    if review.exec():
                        self.w.replace(review.project)
                        self.selector.setCurrentIndex(1)
                return
            self.wizard(ir)
        except (ValueError,OSError,IndexError,SyntaxError) as exc:
            QMessageBox.warning(self.w,'Could not read this schematic',str(exc))

    def wizard(self, ir):
        dialog = QDialog(self.w)
        dialog.setWindowTitle('Build from a schematic')
        box = QVBoxLayout(dialog)
        label(box,'2   Analysis     /     3   Review',ACCENT)
        label(box,f'{ir.source.filename}    ·    {len(ir.components)} parts    ·    {len(ir.nets)} explicit connections    ·    no unresolved pins')
        label(box,'4   Choose components',ACCENT)
        span = QComboBox()
        span.addItems(['Generic axial 9 × 4 mm   /   15.24 mm formed spacing','Generic axial 9 × 4 mm   /   20.32 mm formed spacing'])
        box.addWidget(span)
        candidate = create(ir,self.w.definitions,6)
        save = parts_table(box,candidate)
        label(box,'5   Construction method',ACCENT)
        method = QComboBox()
        method.addItem('Perfboard   /   isolated pads')
        for name in ['Stripboard','Turret board','Eyelet board','Point-to-point','PCB']:
            method.addItem(name+' · future')
            method.model().item(method.count()-1).setEnabled(False)
        box.addWidget(method)
        verify = QCheckBox('I checked the low-level passive circuit, 9 × 4 mm bodies, 0.6 mm leads and formed spacing against my parts.')
        box.addWidget(verify)
        label(box,'6   Preview placement and wiring',ACCENT)
        details = QTextBrowser()
        details.setMaximumHeight(164)
        details.setPlainText(preview(candidate))
        box.addWidget(details)
        build = button(box,'Generate build',dialog.accept,True)
        build.setEnabled(False)
        verify.toggled.connect(build.setEnabled)
        def update(index):
            nonlocal candidate
            verify.setChecked(False)
            candidate = create(ir,self.w.definitions,6+2*index)
            table = dialog.findChild(QTableWidget)
            for i in range(table.rowCount()):
                table.item(i,4).setText(f'Axial · {candidate.assembly.span*PITCH:.2f} mm')
            details.setPlainText(preview(candidate))
        span.currentIndexChanged.connect(update)
        if dialog.exec():
            notes = save()
            candidate.assembly.purchasing = notes
            self.w.replace(candidate)
            if self.w.project is candidate:
                self.w.clean = ''
                self.selector.setCurrentIndex(0)
                self.go(0)

    def guided(self):
        from .guided_ui import Guided
        p=self.w.project
        if not (p.assembly and p.assembly.board and p.imported_schematic):
            QMessageBox.information(self.w,"Resolve build questions","Plan a mixed perfboard first. For an attenuator use Check my work.")
            return
        Guided(self.w).exec()

    def readiness(self):
        from .readiness_ui import Inspector
        p=self.w.project
        if not (p.assembly and p.assembly.board and p.imported_schematic):
            QMessageBox.information(self.w,"Construction readiness","Plan a mixed perfboard first. For an attenuator use Check my work.")
            return
        existing=self.w.findChild(Inspector,"construction.readiness")
        if existing and existing.isVisible():
            existing.reload()
            existing.raise_()
            return
        panel=Inspector(self.w)
        panel.move(self.w.mapToGlobal(self.w.rect().topLeft()))
        panel.show()

    def plan_board(self,ref=None):
        from .board_ui import Planner
        p=self.w.project
        if not p.imported_schematic or not p.imported_schematic.ir.components:
            QMessageBox.information(self.w,'Source needed','Import and review the source components first.')
            return
        dialog=Planner(p.imported_schematic.ir,self.w,p if p.assembly and p.assembly.board else None)
        if ref in dialog.choices:
            dialog.parts.selectRow(list(dialog.choices).index(ref))
        if dialog.exec():
            if not dialog.keep.isChecked() and QMessageBox.question(
                    self.w,"Replace layout?","This rebuilds the source layout and replaces manual placement, "
                    "wiring and added parts. You can undo this change. Continue?")!=QMessageBox.StandardButton.Yes:
                return
            self.w.snapshot()
            self.w.project=dialog.project
            self.w.selection=None
            self.w.refresh()
            self.camera('iso')

    def camera(self,preset):
        if preset=='step':
            self.go(0)
            return
        view=self.w.viewport
        self.w.modes.setCurrentText('3D Layout')
        board=self.w.project.assembly
        spec=board.board if board else None
        x,y=((spec.columns-1)*PITCH/2,(spec.rows-1)*PITCH/2) if spec else (12.7,12.7)
        camera=view.renderer.GetActiveCamera()
        camera.SetFocalPoint(x,y,0)
        dx,dy,dz={'top':(0,0,120),'bottom':(0,0,-120),'iso':(45,-110,100),'wire':(30,-40,-120)}[preset]
        camera.SetPosition(x+dx,y+dy,dz)
        camera.SetViewUp(0,1,0)
        view.fit()

    def parts(self):
        p = self.w.project
        if p.assembly and p.assembly.board:
            from .board_ui import show_bom
            return show_bom(self.w)
        if not p.assembly:
            QMessageBox.information(self.w,'Parts list','Generate a supported board first.')
            return
        try:
            plan(p)
        except (KeyError,ValueError) as exc:
            QMessageBox.warning(self.w,'Review required',str(exc))
            return
        dialog = QDialog(self.w)
        dialog.setWindowTitle('Bill of materials')
        box = QVBoxLayout(dialog)
        save = parts_table(box,p)
        button(box,'Save purchasing notes',dialog.accept,True)
        if dialog.exec():
            self.w.snapshot()
            save()
            self.w.refresh(geometry=False)

    def rebuild(self):
        if self.w.project.assembly and self.w.project.assembly.board:
            from .board_ui import Planner

            p=self.w.project
            review=Planner(p.imported_schematic.ir,self.w,p)
            review.rerouting=True
            review.start()
            if review.exec():
                self.w.snapshot()
                self.w.project=review.project
                self.w.refresh()
            return
        try:
            candidate = regenerate(self.w.project)
            message = preview(candidate)+'\nReplace the jumper paths shown above? Positions and unrelated edits are preserved.'
            if QMessageBox.question(self.w,'Review proposed routes',message) == QMessageBox.StandardButton.Yes:
                self.w.snapshot()
                self.w.project = candidate
                self.w.refresh()
        except (KeyError,ValueError) as exc:
            QMessageBox.warning(self.w,'Cannot route this board',str(exc))

    def face(self, underside):
        if self.w.project.assembly and self.w.project.assembly.board:
            return self.camera('wire' if underside else 'top')
        view = self.w.viewport
        camera = view.renderer.GetActiveCamera()
        camera.SetFocalPoint(12.7,12.7,0)
        camera.SetPosition(15,-2,-53 if underside else 53)
        camera.SetViewUp(0,1,0)
        view.fit()

    def sync(self):
        p = self.w.project
        if self.selector.currentIndex():
            return
        self.visibility()
        self.network_button.setVisible(bool(p.imported_schematic))
        self.steps = []
        try:
            if p.assembly and p.assembly.board and not p.assembly.instructions:
                raise ValueError("Open construction readiness.")
            self.steps = plan(p)
            if [s.key for s in self.steps] != p.assembly.instructions:
                self.steps = []
                raise ValueError('The guide changed. Preview new jumper routes to update it.')
        except (KeyError,ValueError) as error:
            self.status.setText('Unresolved   /   Guide unavailable')
            if p.assembly and p.assembly.board:
                from .board import fingerprint
                b=p.assembly.board
                if b.fingerprint==fingerprint(p):
                    self.status.setText(' • '.join(b.checks)+'\nProvisional • Guide unavailable')
                else:self.status.setText('Layout changed • Check positions and preview routes again')
            self.count.clear()
            self.title.setText('Review needed' if p.assembly else 'Start a build')
            message = 'Choose a structured low-level audio circuit or try Build → Audio attenuator example. Other designs remain editable in Expert mode.'
            link = p.imported_schematic
            if link and not p.assembly:
                message = 'Provisional layout. Use Expert mode for component and wiring review.'
                if link.ir.visual_review:
                    count = link.ir.visual_review.unresolved_count()
                    message = (f'{count} items still need review. An unclear crossing may join two wires or keep them separate. Open File → Review imported visual source and select the crossing.' if count else 'Source reviewed against the drawing. Image imports cannot generate construction steps.')
                message += ' ' + ' '.join(s for s in link.warnings if 'High-voltage' in s)
            if p.assembly and p.assembly.board:
                self.detail.setText("Open Resolve build questions to check the drawing, choose real parts and inspect the board. This preview is for planning only.")
            else:self.detail.setText(str(error) if p.assembly else message)
        for b in (self.prev,self.next,self.mark,self.replay):
            b.setEnabled(bool(self.steps))
        self.checklist.setVisible(bool(self.steps and p.assembly.board))
        if self.steps:
            self.status.setText('Connections matched within model\nPhysically routed · Grid and spacing checked')
            state = p.assembly
            i = min(state.index,len(self.steps)-1)
            step = self.steps[i]
            if state.board:
                self.checklist.clear()
                self.checklist.addItems([("✓ " if s.key in state.completed else "○ ")+f"{j+1}. {s.title}" for j,s in enumerate(self.steps)])
                self.checklist.setCurrentIndex(i)
            self.prev.setEnabled(i>0)
            self.next.setEnabled(i+1<len(self.steps))
            face=("Solder side" if step.underside else "Component side") if state.board else ""
            self.count.setText(f'STEP {i+1} OF {len(self.steps)}    ·    {len(state.completed)} marked  {face}')
            self.title.setText(step.title)
            self.detail.setText(step.text)
            self.mark.setText('Undo checkmark' if step.key in state.completed else 'Mark complete')

    def go(self, delta):
        self.sync()
        if not self.steps:
            return
        state = self.w.project.assembly
        state.index = max(0,min(len(self.steps)-1,state.index+delta))
        step = self.steps[state.index]
        self.w.select(step.owner or None)
        self.face(step.underside)

    def complete(self):
        state = self.w.project.assembly
        key = self.steps[state.index].key
        self.w.snapshot()
        if key in state.completed:
            state.completed.remove(key)
            if state.board:state.board.completed_evidence.pop(key,None)
        else:
            state.completed.append(key)
            if state.board:
                from .board import step_evidence
                state.board.completed_evidence[key]=step_evidence(self.w.project,self.steps[state.index])
        self.w.refresh(geometry=False)

    def details(self):
        from .schematic_ui import show_comparison
        if self.w.project.imported_schematic:
            show_comparison(self.w)
        else:
            self.w.show_validation()

    def check(self):
        self.sync()
        if self.steps:
            QMessageBox.information(self.w,'Check my work',self.status.text()+'\nOnly the model was checked. '+WARNING)
        else:
            QMessageBox.warning(self.w,'Review required',self.detail.text())
