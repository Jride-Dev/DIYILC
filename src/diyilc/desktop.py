"""Native Qt desktop shell."""

import sys
from pathlib import Path

from PySide6.QtCore import QMimeData, Qt, QTimer,QStandardPaths
from PySide6.QtGui import QAction, QColor, QDrag, QImage, QPixmap, QKeySequence, QPainter
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QColorDialog, QComboBox, QDockWidget, QFileDialog, QFormLayout,
    QDialog, QTextBrowser, QPushButton, QHBoxLayout, QLabel, QLineEdit, QTreeWidget, QTreeWidgetItem, QToolButton, QMainWindow,
    QMessageBox, QScrollArea, QSplitter, QStackedWidget, QToolBar, QVBoxLayout, QWidget,
)

from .canvas import COMPONENT_MIME, Canvas
from .demo import make_demo
from .electrical import analyze, pin
from .model import Project, Wire, Terminal, NamedNet, catalog, load, save
from .units import parse_value
from .vector import svg
from .viewport import Viewport
from .diagnostics import log
from .cable_ui import CableTools
from .wire_library import wire_library


DARK = """
QWidget { background: #1d2733; color: #dce7f1; font-size: 10pt; }
QMainWindow, QToolBar, QMenuBar, QStatusBar { background: #111923; }
QDockWidget::title { background: #233142; padding: 8px; }
QLineEdit, QTreeWidget, QComboBox { background: #141c26; border: 1px solid #394b60;
                                   border-radius: 4px; padding: 5px; }
QTreeWidget::item { padding: 5px; }
QTreeWidget::item:selected, QMenu::item:selected { background: #285c62; }
QToolButton { padding: 5px 8px; }
QToolButton:hover { background: #285c62; }
QSplitter::handle { background: #354658; width: 3px; }
"""


class ComponentTree(QTreeWidget):
    def startDrag(self, supported_actions):
        item = self.currentItem()
        key = item.data(0, Qt.ItemDataRole.UserRole) if item else None
        if key:
            mime = QMimeData()
            mime.setData(COMPONENT_MIME, key.encode("utf-8"))
            drag = QDrag(self)
            drag.setMimeData(mime)
            drag.exec(Qt.DropAction.CopyAction)


class Window(CableTools,QMainWindow):
    def __init__(self):
        super().__init__()
        self._closed=False
        self._inspecting=False
        self._inspector_generation=0
        self._field_refresh=None
        self.pending_rotation=0
        self.definitions = catalog()
        self.project = make_demo()
        self.path = None
        self.clean = self.project.model_dump_json()
        self.selection = None
        self.trace_pin = None
        self.pending = None
        self.wire_defaults = {}
        self.pending_cable_item=None
        self.routing_conductor=None;self.routing_breakout=None;self.routing_origin=None
        self.route_controls = []
        self.placement = None
        self.passive_start = None
        self.history = []
        self.future = []
        self.canvas = Canvas()
        self.viewport = Viewport()
        self.canvas.setMinimumWidth(250)
        self.viewport.setMinimumWidth(250)
        self.workspace = QSplitter()
        self.workspace.addWidget(self.canvas)
        self.workspace.addWidget(self.viewport)
        from .schematic_ui import SchematicView
        self.schematic=SchematicView();self.schematic.selected.connect(self.select)
        from .source_link import LinkedSource
        self.linked_source=LinkedSource();self.linked_source.selected.connect(self.select);self.linked_source.traced.connect(self.trace_terminal)
        self.source_dock=QDockWidget('Original schematic source',self);self.source_dock.setWidget(self.linked_source);self.addDockWidget(Qt.DockWidgetArea.BottomDockWidgetArea,self.source_dock);self.source_dock.hide()
        self.schematic.terminal.connect(self.connect_terminal);self.schematic.traced.connect(self.trace_terminal)
        self.schematic.editing.connect(self.snapshot)
        self.workspaces=QStackedWidget();self.workspaces.addWidget(self.workspace);self.workspaces.addWidget(self.schematic)
        self.setCentralWidget(self.workspaces)
        self.canvas.selected.connect(self.select)
        self.canvas.pickup_context.connect(self.pickup_context);self.viewport.pickup_context.connect(self.pickup_context)
        self.viewport.selected.connect(self.select)
        self.canvas.terminal.connect(self.connect_terminal)
        self.viewport.terminal.connect(self.connect_terminal)
        self.viewport.waypoint.connect(self.add_waypoint)
        self.viewport.cancelled.connect(lambda:self.set_tool('select'))
        self.canvas.waypoint.connect(self.add_waypoint)
        self.canvas.moved.connect(self.move)
        self.canvas.route_moved.connect(self.move_route_point)
        self.canvas.cable_point_moved.connect(self.move_cable_point)
        self.canvas.passive_size_moved.connect(self.resize_passive_body)
        self.canvas.endpoint_reassigned.connect(self.reassign_wire_endpoint)
        self.canvas.placed.connect(self.place)
        self.canvas.place_hover.connect(self.preview_placement)
        self.canvas.cancelled.connect(lambda:self.set_tool('select'))
        self.canvas.passive_anchor.connect(self.passive_anchor)
        self.canvas.passive_hover.connect(self.preview_passive)
        self.canvas.lead_route_moved.connect(self.move_lead_bend)
        self.canvas.lead_endpoint_reassigned.connect(self.reassign_passive_lead)
        self.cursor = QLabel()
        self.statusBar().addPermanentWidget(self.cursor)
        self.canvas.status.connect(self.cursor.setText)
        self.palette()
        inspector = QWidget()
        self.properties = QFormLayout(inspector)
        self.properties.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        self.properties.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(inspector)
        self.dock("Properties", scroll, Qt.DockWidgetArea.RightDockWidgetArea, 300)
        self.actions()
        from .build_ui import BuildTools
        self.build = BuildTools(self)
        self.mode("2D Layout")
        self.refresh()
        self.resize(1450, 880)
        for dock in self.findChildren(QDockWidget):
            self.resizeDocks([dock],[280 if dock.windowTitle()=="Component library" else 300],Qt.Orientation.Horizontal)

    def showEvent(self, event):
        super().showEvent(event)
        if not getattr(self, "opened", False):
            self.opened = True
            self.canvas.fit()

    def dock(self, title, widget, area, width):
        dock = QDockWidget(title)
        dock.setWidget(widget)
        widget.setMinimumWidth(width)
        self.addDockWidget(area, dock)

    def palette(self):
        panel = QWidget()
        layout = QVBoxLayout(panel)
        self.search = QLineEdit(placeholderText="Search model, value, dimensions, construction")
        self.library_filters = {}
        choices = {
            "catalog": ["Generic components","Manufacturer components","Generic wires & cables","Manufacturer wires & cables"],
            "category": sorted({d.category.split('/')[0] for d in self.definitions.values() if d.catalog_visible}|{'Wires & Cables'}),
            "manufacturer": sorted({d.engineering.manufacturer_id for d in self.definitions.values() if d.engineering and d.engineering.manufacturer_id}|{w.manufacturer for w in wire_library().values() if w.manufacturer}),
            "construction": sorted({d.engineering.pickup.construction for d in self.definitions.values() if d.engineering and d.engineering.pickup}|{'solid','stranded'}),
            "awg":list(range(10,41)),"conductor_count":[1,2,4,6],"shielding":['Shielded','Unshielded'],"insulation":['cloth','PVC','silicone','none'],
            "color":sorted({s['color'] for w in wire_library().values() for s in w.specs}),
            "pole_style": sorted({d.engineering.pickup.pole_style for d in self.definitions.values() if d.engineering and d.engineering.pickup}),
            "verification": ["VERIFIED_MANUFACTURER", "VERIFIED_MEASUREMENT", "VERIFIED_SECONDARY", "PROVISIONAL", "UNKNOWN"],
        }
        for name, values in choices.items():
            combo = QComboBox()
            combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
            combo.setMinimumContentsLength(14)
            combo.addItem("All " + name.replace('_',' '), None)
            for value in values: combo.addItem(str(value).replace('manufacturer.','').replace('_',' '),value)
            combo.currentIndexChanged.connect(lambda _index: self.filter_parts(self.search.text()))
            self.library_filters[name] = combo
        self.parts = ComponentTree()
        self.parts.setMinimumHeight(150)
        self.parts.setHeaderHidden(True)
        self.parts.setDragEnabled(True)
        self.canvas.component_drop.connect(self.drop_part)
        self.parts.itemClicked.connect(self.begin_place)
        self.parts.itemActivated.connect(self.begin_place)
        self.search.textChanged.connect(self.filter_parts)
        layout.addWidget(self.search)
        filter_panel=QWidget();filter_layout=QVBoxLayout(filter_panel);filter_layout.setContentsMargins(0,0,0,0)
        for combo in self.library_filters.values():filter_layout.addWidget(combo)
        filter_scroll=QScrollArea();filter_scroll.setWidgetResizable(True);filter_scroll.setWidget(filter_panel);filter_scroll.setMaximumHeight(110);layout.addWidget(filter_scroll)
        layout.addWidget(self.parts)
        self.library_preview = Canvas()
        self.library_preview.setFixedHeight(145)
        self.library_preview.setInteractive(False)
        self.parts.currentItemChanged.connect(self.preview_part)
        layout.addWidget(self.library_preview)
        self.asset_thumbnail=QLabel();self.asset_thumbnail.setAlignment(Qt.AlignmentFlag.AlignCenter);self.asset_thumbnail.setFixedHeight(145);self.asset_thumbnail.hide();layout.addWidget(self.asset_thumbnail)
        self.asset_inspect=QPushButton('Inspect production model in 3D');self.asset_inspect.clicked.connect(self.inspect_library_model);self.asset_inspect.hide();layout.addWidget(self.asset_inspect)
        self.preview_caption = QLabel("Select a component to preview its geometry and evidence status.")
        self.preview_caption.setWordWrap(True)
        self.preview_caption.setMaximumHeight(110)
        layout.addWidget(self.preview_caption)
        self.wire_spec_details=QPushButton('Wire / cable specifications');self.wire_spec_details.clicked.connect(self.show_wire_specs);self.wire_spec_details.hide();layout.addWidget(self.wire_spec_details)
        hint=QLabel("Click a part, move over the canvas, then click to place. R rotates; Escape/right-click cancels. Drag-and-drop also works.")
        hint.setWordWrap(True);layout.addWidget(hint)
        self.dock("Component library", panel, Qt.DockWidgetArea.LeftDockWidgetArea, 235)
        self.filter_parts("")

    def filter_parts(self, query):
        self.parts.clear()
        categories = {}
        query = query.strip().casefold()
        for key, definition in sorted(self.definitions.items(), key=lambda entry: (
                entry[1].category, entry[1].name)):
            if not definition.catalog_visible:
                continue
            engineering = definition.engineering
            pickup = engineering.pickup if engineering else None
            values = {"catalog":"Manufacturer components" if definition.manufacturer_product else "Generic components", "category":definition.category.split('/')[0],
                      "manufacturer":engineering.manufacturer_id if engineering else None,
                      "construction":pickup.construction if pickup else None,
                      "pole_style":pickup.pole_style if pickup else None}
            if any(combo.currentData() is not None and name != "verification" and combo.currentData() != values[name]
                   for name,combo in self.library_filters.items() if name in values): continue
            if any(self.library_filters[n].currentData() is not None for n in ('awg','conductor_count','shielding','insulation','color')):continue
            state = self.library_filters["verification"].currentData()
            states = {p.status for p in engineering.properties.values()} if engineering else {"PROVISIONAL"}
            if state and state not in states: continue
            text = " ".join((key,definition.name,definition.category,
                             (engineering.model+' '+engineering.part_number+' '+engineering.product_variant) if engineering else '',
                             str(definition.properties),str(definition.dimensions),
                             str(values),engineering.verification_summary if engineering else "provisional legacy"))
            if not all(token in text.casefold() for token in query.split()): continue
            parent = self.parts
            path = ""
            for segment in definition.category.split("/"):
                path += "/" + segment
                if path not in categories:
                    categories[path] = QTreeWidgetItem(parent, [segment])
                parent = categories[path]
            item = QTreeWidgetItem(parent, [definition.name])
            item.setData(0, Qt.ItemDataRole.UserRole, key)
        self.add_wire_items(categories,query)
        if query:
            self.parts.expandAll()

    def choose_wire_type(self,index):
        self.pending_cable_item=None
        self.wire_defaults=({}, {"construction":"solid"}, {"construction":"stranded"}, {"electrical_function":"shield","construction":"stranded"})[index].copy()
        self.set_tool('wire')

    def preview_part(self, item, _previous=None):
        if not hasattr(self, 'library_preview'): return
        key = item.data(0, Qt.ItemDataRole.UserRole) if item else None
        if key in wire_library():self.preview_wire(wire_library()[key]);return
        self.wire_spec_details.hide()
        project = Project()
        if key:
            definition = self.definitions[key]
            project.add(key, definition, 0, 0)
            status = definition.engineering.verification_summary if definition.engineering else "Legacy / provisional"
            self.preview_caption.setText(definition.name + "\n" + status + "\n" + definition.dimension_source)
        production=bool(key and self.definitions[key].visual_asset_id)
        self.asset_thumbnail.setVisible(production);self.asset_inspect.setVisible(production);self.library_preview.setVisible(not production)
        if production:
            from importlib.resources import files
            from .production_assets import asset_record
            image=files('diyilc').joinpath('assets/production/'+asset_record(self.definitions[key].visual_asset_id)['thumbnail'])
            pixmap=QPixmap()
            if image.is_file():pixmap.loadFromData(image.read_bytes())
            self.asset_thumbnail.setPixmap(pixmap.scaled(255,145,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation))
        self.library_preview.sync(project, None)
        self.library_preview.fit()

    def inspect_library_model(self):
        item=self.parts.currentItem();key=item.data(0,Qt.ItemDataRole.UserRole) if item else None
        if not key:return
        project=Project();definition=self.definitions[key];project.add(key,definition,0,0)
        from .inspector3d import ComponentInspector
        dialog=ComponentInspector(definition,self)
        dialog.resize(1000,800);dialog.exec();dialog.viewport.Finalize()

    def actions(self):
        toolbar = QToolBar("Layout")
        self.addToolBar(toolbar)
        file_menu, edit, view, components, help_menu = [
            self.menuBar().addMenu(name) for name in ("File", "Edit", "View", "Components", "Help")
        ]

        def action(menu, label, callback, shortcut=None, button=False):
            item = QAction(label, self)
            item.triggered.connect(callback)
            if shortcut:
                item.setShortcut(QKeySequence(shortcut))
            menu.addAction(item)
            if button:
                toolbar.addAction(item)

        action(file_menu, "New", lambda: self.replace(Project()), "Ctrl+N", True)
        action(file_menu, "Open", self.open, "Ctrl+O", True)
        from .schematic_ui import import_dialog,show_comparison
        action(file_menu, 'Import structured schematic', lambda:import_dialog(self))
        from .visual_ui import open_visual
        action(file_menu,'Show original schematic source',lambda:self.source_dock.show())
        action(file_menu, 'Import schematic image/PDF', lambda:open_visual(self))
        action(file_menu, 'Review imported visual source', lambda:open_visual(self,True))
        from importlib.resources import files
        action(file_menu, 'Open structured import example', lambda:self.replace(load(Path(str(files('diyilc')/'assets/schematics/C_primary_booster.diyilc')))))
        action(components, 'Compare layout with imported source', lambda:show_comparison(self))
        action(file_menu, "Save", self.save, "Ctrl+S", True)
        action(file_menu, "Save As", lambda: self.save(True), "Ctrl+Shift+S")
        action(file_menu, "Open 2D/3D demo", lambda: self.replace(make_demo()))
        from .phase4 import make_phase4_demo
        action(file_menu, "Open Phase 4 comparison", lambda: self.replace(make_phase4_demo()))
        from .phase5 import make_phase5_demo
        action(file_menu, "Open Phase 5 engineering demo", lambda: self.replace(make_phase5_demo()))
        action(file_menu, "Open Strat example", lambda: self.replace(make_demo(strat=True)))
        action(file_menu, "Export SVG", lambda: self.export("svg"))
        action(file_menu, "Export PNG", lambda: self.export("png"))
        action(edit, "Undo", lambda: self.restore(self.history, self.future), "Ctrl+Z", True)
        action(edit, "Redo", lambda: self.restore(self.future, self.history), "Ctrl+Y", True)
        action(edit, "Delete selection", self.delete, "Delete")
        action(edit, "Rotate 90°", self.rotate, "Ctrl+R")
        action(components, "Stretch selected resistor / capacitor", lambda:self.begin_place(self.parts.currentItem()) if self.parts.currentItem() else None)
        action(components, "Create cable from wires", self.create_cable_dialog)
        action(components, "Validate structure and electrical topology", self.show_validation)
        from .phase6 import make_phase6_demo
        action(file_menu, "Open Phase 6 engineering demo", lambda: self.replace(make_phase6_demo()))
        from .phase7 import make_phase7_demo,make_hybrid_demo
        from .production_assets import make_phase8_demo
        action(file_menu,"Open Phase 8 CAD reference batch",lambda:self.replace(make_phase8_demo()))
        from .phase81 import make_phase81_demo
        action(file_menu,'Open Phase 8.1 wiring and placement demo',lambda:self.replace(make_phase81_demo()))
        from .phase82 import make_demo as make_phase82_demo
        action(file_menu,'Open Phase 8.2 detailed component batch',lambda:self.replace(make_phase82_demo()))
        from .phase83 import make_demo as make_phase83_demo
        action(file_menu,'Open Phase 8.3 pickup construction batch',lambda:self.replace(make_phase83_demo()))
        from .phase84 import make_demo as make_phase84_demo
        action(file_menu,'Open Phase 8.4 advanced controls and installations',lambda:self.replace(make_phase84_demo()))
        from .pickup_cables import load_demo as pickup_cable_demo
        for scheme in ('series','split','parallel'):
            action(file_menu,'Pickup cable routing: '+scheme,lambda checked=False,s=scheme:self.replace(pickup_cable_demo(s)))
        action(file_menu,"Open Phase 7 realistic reference scene",lambda:self.replace(make_phase7_demo()))
        action(file_menu,"Open Phase 7 hybrid import demo",lambda:self.replace(make_hybrid_demo()))
        from .passive_demo import installation_demo
        for kind in ('pot_case','between_pots','switch_ground'):
            action(file_menu,'Passive installation: '+kind.replace('_',' '),lambda checked=False,k=kind:self.replace(installation_demo(k)))
        action(components, "Select", lambda: self.set_tool("select"), "Escape", True)
        action(components, "Wire", lambda: self.set_tool("wire"), "W", True)
        self.render_quality=QComboBox();self.render_quality.addItems(['REALISTIC','ENGINEERING','INSPECTION'])
        self.render_quality.currentIndexChanged.connect(lambda index:self.set_render_quality(index))
        toolbar.addWidget(self.render_quality)
        solder=QAction('Show visual solder joints',self);solder.setCheckable(True)
        solder.toggled.connect(lambda value:self.set_solder(value));view.addAction(solder)
        action(components,'Import GLB/glTF body for selected component',self.import_body_model)
        action(components,'Remove imported body from selected component',self.remove_body_model)
        action(view, "Fit project", self.fit, "F", True)
        action(view, "Reset 3D camera", lambda: self.viewport.fit(reset=True))
        action(help_menu, "Controls", lambda: QMessageBox.information(
            self, "Controls", "2D: wheel zoom, middle drag pan. Wire: click two gold terminals.\n"
            "3D: left drag orbit, middle drag pan, wheel zoom. Click a part to inspect it."))
        from . import beta_ui
        action(help_menu,'About DIYILC',lambda:beta_ui.about(self))
        action(help_menu,'Open log folder',beta_ui.open_logs)
        action(help_menu,'Export diagnostics',lambda:beta_ui.diagnostics(self))
        action(help_menu,'Report a problem',lambda:beta_ui.Feedback(self).exec())
        action(help_menu,'Quick Start Guide',lambda:beta_ui.show_document(self,'QUICK_START.md'))
        action(help_menu,'Known Limitations',lambda:beta_ui.show_document(self,'KNOWN_LIMITATIONS.md'))
        toolbar.addSeparator()
        self.modes = QComboBox()
        self.modes.addItems(["2D Layout", "3D Layout", "Split View", "Schematic"])
        self.modes.currentTextChanged.connect(self.mode)
        toolbar.addWidget(self.modes)
        projection = QComboBox()
        projection.addItems(["Perspective", "Orthographic"])
        projection.currentIndexChanged.connect(lambda index: self.viewport.projection(bool(index)))
        toolbar.addWidget(projection)
        labels = QAction("Terminal labels (2D and 3D)", self)
        labels.setCheckable(True)
        labels.toggled.connect(self.viewport.terminal_labels)
        labels.toggled.connect(self.show_terminal_labels)
        view.addAction(labels)
        snap = self.snap_toggle = QCheckBox("5 mm snap")
        snap.setChecked(True)
        snap.toggled.connect(lambda checked: setattr(self.canvas, "snap", checked))
        toolbar.addWidget(snap)
        wire_types=QComboBox()
        wire_types.addItems(["Wire: custom hookup","Wire: solid hookup","Wire: stranded hookup","Wire: shield conductor"])
        wire_types.currentIndexChanged.connect(self.choose_wire_type)
        toolbar.addWidget(wire_types)

    def mode(self, name):
        self.workspaces.setCurrentIndex(1 if name=='Schematic' else 0)
        if name=='Schematic':
            self.schematic.sync(self.project,self.selection)
            self.schematic.fitInView(self.schematic.sceneRect(),Qt.AspectRatioMode.KeepAspectRatio)
            return
        self.canvas.setVisible(name != "3D Layout")
        self.viewport.setVisible(name != "2D Layout")
        if name == "Split View":
            self.workspace.setSizes([1, 1])
        if self.canvas.isVisible():
            self.canvas.sync(self.project,self.selection)
            self.canvas.fit()

    def fit(self):
        if self.schematic.isVisible():self.schematic.fitInView(self.schematic.sceneRect(),Qt.AspectRatioMode.KeepAspectRatio)
        self.canvas.fit()
        self.viewport.fit()

    def snapshot(self):
        self.history.append(self.project.model_dump_json())
        self.future.clear()

    def restore(self, source, target):
        if source:
            target.append(self.project.model_dump_json())
            self.project = Project.model_validate_json(source.pop())
            self.selection = None
            self.pending = None
            self.refresh()

    def refresh(self, inspector=True, geometry=True):
        a=self.project.assembly
        if a and a.board and a.board.checks:
            from .board import fingerprint
            if a.board.fingerprint!=fingerprint(self.project):
                a.instructions,a.completed,a.index=[],[],0
                a.board.checks=[]
                a.board.reviewed=False
                a.warnings=["Layout changed. Review packages and routes before building."]
        if self.schematic.isVisible():
            if geometry:self.schematic.sync(self.project,self.selection)
            else:
                for node in self.schematic.nodes.values():node.setSelected(node.cid==self.selection);node.update_label()
        log.info('Model synchronization inspector=%s geometry=%s',inspector,geometry)
        self.canvas.pending = self.pending
        self.viewport.pending = self.pending
        for surface in (self.canvas,self.viewport):
            surface.routing_origin=self.routing_origin
            surface.active_wire_id=self.routing_conductor[0] if self.routing_conductor else None
            surface.route_color=self.project.wires[self.routing_conductor[0]].color if self.routing_conductor else '#64e4d4'
        self.canvas.route_controls = self.route_controls
        self.viewport.route_controls=self.route_controls
        net = set(analyze(self.project).net_for(self.trace_pin)) if self.trace_pin else set()
        wires = {key for key, wire in self.project.wires.items()
                 if pin(wire.source) in net and pin(wire.destination) in net}
        visual_link=self.project.imported_schematic
        if visual_link and visual_link.ir.visual_review:
            self.linked_source.sync(self.project,self.selection,net)
        self.canvas.trace_net = net
        self.canvas.trace_wires = wires
        self.viewport.trace_wires = wires
        self.viewport.trace_net = net
        if self.routing_conductor:
            wire=self.project.wires[self.routing_conductor[0]]
            valid={(part.id,pin) for part in self.project.components.values() for pin in self.project.definition_for(part).terminals}
            for surface in (self.canvas,self.viewport):surface.trace_net=valid;surface.active_source=wire.source
        else:
            self.canvas.active_source=self.viewport.active_source=None
        if self.canvas.isVisible():self.canvas.sync(self.project, self.selection)
        else:self.canvas.project=self.project
        if geometry:
            self.viewport.sync(self.project, self.selection)
        else:
            self.viewport.highlight(self.selection)
        if inspector:
            self.inspect()
        self.snap_toggle.setText("2.54 mm snap" if self.project.assembly else "5 mm snap")
        self.build.sync()
        dirty = self.clean != self.project.model_dump_json()
        from . import VERSION
        self.setWindowTitle(f"{self.project.name}{' *' if dirty else ''} — DIYILC {VERSION}")
        part = self.project.components.get(self.selection)
        selected = part.name if part else ('Cable' if self.selection in self.project.cables else "Wire" if self.selection else "No selection")
        hint = "Click a bend or destination terminal" if self.pending else self.canvas.tool.capitalize()
        if self.routing_conductor:hint='Route '+self.project.wires[self.routing_conductor[0]].label+' · click bends/destination; Escape cancels'
        elif self.routing_breakout:hint='Move cable breakout · click new position; Escape cancels'
        warnings=self.project.placement_warnings()+self.viewport.import_warnings
        if self.project.imported_schematic:
            unresolved=sum(not c.package_choice for c in self.project.imported_schematic.ir.components.values())
            if unresolved:warnings.append(f'{unresolved} unresolved import packages; generic envelopes')
            if any('High-voltage' in warning for warning in self.project.imported_schematic.warnings):warnings.append('High-voltage concept: construction safety unvalidated')
        if self.project.assembly and self.build.selector.currentIndex():
            from .assembly import plan
            try:
                plan(self.project)
            except (ValueError, KeyError) as error:
                warnings.append(str(error))
        if warnings:hint+=" / "+"; ".join(warnings)
        self.statusBar().showMessage(
            f"{hint}  |  {selected}  |  {len(self.project.components)} parts  |  "
            f"{len(self.project.wires)} wires  |  {'Modified' if dirty else 'Saved'}")

    def select(self, key):
        log.info('Component selection kind=%s','component' if key in self.project.components else 'other')
        self.selection = key
        self.trace_pin = None
        self.refresh(geometry=False)

    def set_tool(self, tool):
        self.routing_conductor=None;self.routing_breakout=None;self.routing_origin=None
        was_passive=self.canvas.tool=="passive"
        self.passive_start=self.canvas.passive_start=None
        self.canvas.passive_preview_id=None
        self.canvas.placement_preview_id=None
        self.pending_rotation=0
        self.canvas.tool = tool
        self.viewport.wire_mode = tool == "wire"
        self.pending = None
        self.route_controls = []
        self.canvas.cancel_drag()
        self.viewport.wire_press_terminal = None
        if self.viewport.wire_preview:
            self.viewport.renderer.RemoveActor(self.viewport.wire_preview)
            self.viewport.wire_preview = None
        if tool in ("place","passive") and self.modes.currentText() == "3D Layout":
            self.modes.setCurrentText("Split View")
        self.refresh(geometry=was_passive)

    def begin_place(self, item):
        key = item.data(0, Qt.ItemDataRole.UserRole)
        if key in wire_library():self.choose_physical_wire(wire_library()[key]);return
        if key:
            self.placement = key
            self.set_tool("passive" if self.definitions[key].shape in ("cap","resistor") else "place")
            self.statusBar().showMessage('Placement Mode: move over canvas and click; R rotates; Escape/right-click cancels')

    def preview_placement(self,x,y):
        if self.canvas.tool!='place' or self.placement not in self.definitions:return
        self.preview_position=(x,y)
        candidate=self.project.model_copy(deep=True)
        part=candidate.add(self.placement,self.definitions[self.placement],self.snap(x),self.snap(y))
        part.orientation=(0,0,self.pending_rotation)
        self.canvas.placement_preview_id=part.id
        self.canvas.sync(candidate,None)
        # Preview stays transient: it never enters project serialization or undo history.

    def passive_anchor(self, value):
        if not isinstance(value,Terminal):value=(self.snap(value[0]),self.snap(value[1]),value[2])
        if self.passive_start is None:
            self.passive_start=value;self.canvas.passive_start=value
            self.pending=value if isinstance(value,Terminal) else None
            self.refresh(inspector=False)
            self.statusBar().showMessage('Choose or drag to the second terminal; Escape cancels')
            return
        try:
            candidate=self.project.model_copy(deep=True)
            part=candidate.install_passive(self.placement,self.definitions[self.placement],self.passive_start,value)
            Project.model_validate(candidate.model_dump())
        except ValueError as error:self.statusBar().showMessage(str(error));return
        self.snapshot();self.project=candidate;self.selection=part.id
        self.passive_start=self.canvas.passive_start=self.pending=None
        self.canvas.tool='select';self.viewport.wire_mode=False;self.refresh()
        warnings=self.project.placement_warnings()
        if warnings:self.statusBar().showMessage('; '.join(warnings))

    def preview_passive(self, value):
        if self.passive_start is None:return
        if not isinstance(value,Terminal):value=(self.snap(value[0]),self.snap(value[1]),value[2])
        candidate=self.project.model_copy(deep=True)
        try:part=candidate.install_passive(self.placement,self.definitions[self.placement],self.passive_start,value)
        except ValueError:return
        self.canvas.passive_preview_id=part.id
        self.canvas.sync(candidate,part.id);self.viewport.sync(candidate,part.id)
        self.statusBar().showMessage('; '.join(candidate.placement_warnings()) or 'Fixed body; exposed leads stretch. Release or click to finish; Escape cancels.')

    def move_lead_bend(self,key,pin,index,x,y,first):
        if first:self.snapshot()
        lead=self.project.components[key].passive_leads[pin];z=lead.controls[index][2]
        lead.controls[index]=(self.snap(x),self.snap(y),z);self.refresh(inspector=False)

    def reassign_passive_lead(self,key,pin,target):
        candidate=self.project.model_copy(deep=True)
        try:candidate.reassign_lead(key,pin,target)
        except ValueError as error:self.statusBar().showMessage(str(error));return
        self.snapshot();self.project=candidate;self.refresh()

    def add_lead_bend(self,key,pin):
        self.snapshot();part=self.project.components[key];path=self.project.passive_lead_path(part,pin)
        a,b=path[-2:];part.passive_leads[pin].controls.append(tuple((x+y)/2 for x,y in zip(a,b)))
        self.refresh()

    def edit_terminal_anchor(self,part,pin,text):
        definition=self.project.definition_for(part);package=definition.physical_package.model_copy(deep=True)
        package.terminals[pin]=tuple(float(v.strip()) for v in text.split(','))
        self.project.set_package(part.id,package)

    def apply_material_override(self,key,value):
        self.snapshot();self.project.components[key].material_id=value;self.refresh()

    def set_render_quality(self,index):
        self.viewport.render_quality='simplified' if index==1 else 'detailed'
        self.viewport.inspection_mode=index==2
        self.viewport.terminal_labels(index==2)
        self.viewport.advanced_materials=index!=1;self.refresh(inspector=False)

    def set_solder(self,value):
        self.viewport.show_solder=value;self.refresh(inspector=False)

    def import_body_model(self):
        part=self.project.components.get(self.selection)
        if not part:return
        filename,_=QFileDialog.getOpenFileName(self,'Import static self-contained model',filter='glTF 2.0 (*.glb *.gltf)')
        if not filename:return
        from .model_assets import asset_from_file,load_parts
        dialog=QDialog(self);dialog.setWindowTitle('Model coordinates and provenance — instance override')
        form=QFormLayout(dialog);units=QComboBox();units.addItems(['m','mm','cm']);form.addRow('Source coordinate units',units)
        offset=QLineEdit('0,0,0');rotation=QLineEdit('0,0,0');form.addRow('Local offset x,y,z (mm)',offset);form.addRow('Local rotation x,y,z (degrees)',rotation)
        mode=QComboBox();mode.addItems(['replace_body','overlay']);form.addRow('Combination',mode)
        source=QLineEdit();license=QLineEdit('User-provided; license not established');form.addRow('Source URL',source);form.addRow('License / provenance',license)
        error=QLabel('Catalog dimensions and terminal IDs stay unchanged. Inspect alignment before adopting.');error.setWordWrap(True);form.addRow(error)
        button=QPushButton('Load and adopt instance model');form.addRow(button)
        def adopt():
            try:
                asset=asset_from_file(filename,units=units.currentText(),offset_mm=tuple(float(v) for v in offset.text().split(',')),rotation_degrees=tuple(float(v) for v in rotation.text().split(',')),mode=mode.currentText(),source_url=source.text(),license_note=license.text())
                parts=load_parts(asset)
            except (ValueError,RuntimeError,OSError) as issue:error.setText(str(issue));return
            self.snapshot();part.model_asset_ref=None;part.model_asset=asset;self.refresh();dialog.accept()
            bounds=[mapper.GetBounds() for mapper,_ in parts];actual=[max(b[i*2+1] for b in bounds)-min(b[i*2] for b in bounds) for i in range(3)]
            expected=self.project.definition_for(part).dimensions
            self.statusBar().showMessage('Imported extent mm '+str([round(x,3) for x in actual])+'; package '+str(expected)+' — visual model is an unverified instance override')
        button.clicked.connect(adopt);dialog.resize(650,360);dialog.exec()

    def remove_body_model(self):
        part=self.project.components.get(self.selection)
        if part and self.project.visual_model(part):self.snapshot();part.model_asset_ref=None;part.model_asset=None;self.refresh()

    def position_passive_body(self,key,text):
        self.project.position_body_along_span(key,float(text)/100)

    def passive_controls(self,part):
        self.edit("Body along span (%)",round(self.project.body_span_fraction(part.id)*100,2),lambda text:self.position_passive_body(part.id,text))
        for pin,lead in part.passive_leads.items():
            self.properties.addRow('Lead '+pin,QLabel('Attached: '+(lead.attachment.component_id+' / '+lead.attachment.terminal_id if lead.attachment else 'free endpoint')))
            for name in ('diameter_mm','max_length_mm'):
                self.edit(pin+' '+name,getattr(lead,name) or '',lambda text,l=lead,n=name:setattr(l,n,float(text) if text.strip() else None))
            self.edit(pin+' material',lead.material,lambda text,l=lead:setattr(l,'material',text))
            self.edit(pin+' appearance color',lead.color,lambda text,l=lead:setattr(l,'color',text))
            self.edit(pin+' route x,y,z; ...','; '.join(','.join(str(v) for v in point) for point in lead.controls),
                lambda text,l=lead:setattr(l,'controls',[tuple(float(v.strip()) for v in row.split(',')) for row in text.split(';') if row.strip()]))
            combo=QComboBox();combo.addItem('Reassign lead endpoint',None)
            for owner in self.project.components.values():
                if owner.id==part.id:continue
                for terminal in self.project.definition_for(owner).terminals:combo.addItem(owner.name+' / '+terminal,(owner.id,terminal))
            combo.currentIndexChanged.connect(lambda index,c=combo,p=pin: self.reassign_passive_lead(part.id,p,Terminal(component_id=c.currentData()[0],terminal_id=c.currentData()[1])) if c.currentData() else None)
            self.properties.addRow(pin+' endpoint',combo)
            button=QPushButton('Add bend to '+pin);button.clicked.connect(lambda checked=False,p=pin:self.add_lead_bend(part.id,p));self.properties.addRow(button)
        for message in self.project.placement_warnings():self.properties.addRow('Placement warning',QLabel(message))

    def drop_part(self, key, x, y):
        if key in self.definitions:
            self.placement = key
            self.pending = None
            self.place(x, y)

    def snap(self, value):
        pitch = 2.54 if self.project.assembly else 5
        return round(value / pitch) * pitch if self.canvas.snap else value

    def place(self, x, y):
        if self.placement not in self.definitions:return
        self.snapshot()
        part = self.project.add(self.placement, self.definitions[self.placement], self.snap(x), self.snap(y))
        self.selection = part.id
        part.orientation=(0,0,self.pending_rotation)
        self.canvas.placement_preview_id=None
        self.canvas.tool = "select"
        self.viewport.wire_mode = False
        self.refresh()

    def move(self, key, dx, dy, first):
        part = self.project.components[key]
        if first:
            self.snapshot()
            self.drag_origin = part.position
        x, y, _ = self.drag_origin
        part.place(self.snap(x + dx), self.snap(y + dy), part.orientation[2])
        self.refresh()

    def rotate(self):
        if self.canvas.tool=='place':
            self.pending_rotation=(self.pending_rotation+90)%360
            self.preview_placement(*getattr(self,'preview_position',(0,0)))
            return
        part = self.project.components.get(self.selection)
        if part:
            self.snapshot()
            part.place(*part.position[:2], (part.orientation[2] + 90) % 360)
            self.refresh()

    def delete(self):
        if self.selection:
            self.snapshot()
            self.project.remove(self.selection)
            self.selection = self.pending = None
            self.refresh()

    def add_waypoint(self, x, y):
        if self.routing_breakout:
            key=self.routing_breakout;cable=self.project.cables[key];self.snapshot();cable.jacket_end=(self.snap(x),self.snap(y),self.routing_origin[2]);self.set_tool('select');return
        if self.routing_conductor:
            self.route_controls.append((self.snap(x),self.snap(y),self.routing_origin[2]));self.refresh(inspector=False,geometry=False);return
        if self.pending is None:return
        height = self.project.endpoint(self.pending)[2] + 2
        self.route_controls.append((self.snap(x), self.snap(y), height))
        self.refresh(inspector=False, geometry=False)

    def keyPressEvent(self,event):
        if not isinstance(QApplication.focusWidget(),QLineEdit):
            if event.key()==Qt.Key.Key_R and self.canvas.tool=='place':
                self.rotate();event.accept();return
            if event.key()==Qt.Key.Key_Backspace and (self.pending or self.routing_origin is not None):
                if self.route_controls:self.route_controls.pop()
                self.refresh(inspector=False,geometry=False);event.accept();return
        super().keyPressEvent(event)

    def connect_terminal(self, terminal):
        if self.routing_conductor:self.commit_conductor(terminal);return
        if self.routing_breakout:
            point=self.project.endpoint(terminal);self.add_waypoint(*point[:2]);return
        if self.pending is None:
            self.pending = terminal
            self.route_controls = []
        elif self.pending == terminal:
            self.pending = None
        else:
            if self.pending_cable_item:
                if self.terminate_cable(self.pending_cable_item,self.pending,terminal):
                    self.canvas.tool='select';self.viewport.wire_mode=False
                self.pending=None;self.route_controls=[];self.refresh();return
            self.snapshot()
            color = "#df6060"
            owner = self.project.components[self.pending.component_id]
            definition = self.project.definitions[owner.definition_id]
            if definition.engineering and definition.engineering.pickup:
                conductor = next((c for c in definition.engineering.pickup.conductors if c.terminal_id == self.pending.terminal_id), None)
                if conductor and conductor.color_hex: color = conductor.color_hex
            wire = Wire(source=self.pending, destination=terminal, controls=self.route_controls, **{'color':color,**self.wire_defaults})
            self.project.wires[wire.id] = wire
            self.selection = wire.id
            self.pending = None
        self.refresh()

    def inspect(self):
        self._inspecting=True
        self._inspector_generation+=1
        while self.properties.rowCount():
            row=self.properties.takeRow(0)
            for entry in (row.labelItem,row.fieldItem):
                widget=entry.widget() if entry else None
                if widget:
                    widget.blockSignals(True)
                    widget.setObjectName('')
                    for child in widget.findChildren(QWidget):child.blockSignals(True)
                    widget.hide();widget.deleteLater()
        part = self.project.components.get(self.selection)
        wire = self.project.wires.get(self.selection)
        cable=self.project.cables.get(self.selection)
        if part:
            definition = self.project.definition_for(part)
            self.properties.addRow(QLabel(definition.dimension_source))
            self.properties.addRow("Envelope (mm)", QLabel(" x ".join(f"{n:g}" for n in definition.dimensions)))
            self.properties.addRow("Catalog",QLabel("Manufacturer component / instance overrides" if definition.manufacturer_product else "Generic configurable component"))
            self.properties.addRow("Definition ID", QLabel(part.definition_id))
            self.properties.addRow("Instance ID", QLabel(part.id))
            from .pickup_cables import pickup_pins
            if pickup_pins(definition):
                create=QPushButton('Create Pickup Cable');create.setObjectName('pickup.create_cable.inspector');create.clicked.connect(lambda:self.create_selected_pickup_cable(part.id));self.properties.addRow(create)
            if definition.engineering:
                self.properties.addRow("Evidence", QLabel(definition.engineering.verification_summary))
                details = QPushButton("Engineering data and sources")
                details.clicked.connect(lambda: self.show_engineering(part.definition_id,part.id))
                self.properties.addRow(details)
                if definition.engineering.pickup:
                    for conductor in definition.engineering.pickup.conductors:
                        self.properties.addRow(conductor.terminal_id, QLabel(conductor.color_name + " / " + conductor.function))
            if definition.shape == "pot":
                self.pot_controls(part, definition)
            elif definition.shape in ("cap", "resistor"):
                if part.definition_id=='production82.resistor.carbon_comp_half':
                    profiles=QComboBox();profiles.addItem('Explicit generic package / provisional',None)
                    for name,dims in [('Quarter-watt-style',(6.3,2.6,2.6)),('Half-watt-style',(9.5,3.5,3.5)),('One-watt-style',(14.5,5.5,5.5))]:profiles.addItem(name,dims)
                    profiles.currentIndexChanged.connect(lambda index:self.apply_passive_profile(part.id,profiles.currentData()))
                    self.properties.addRow('Body package (not a power certification)',profiles)
                for axis,label in enumerate(("Body length (mm)","Body width (mm)","Body height (mm)")):
                    self.edit(label,definition.dimensions[axis],lambda text,i=axis:self.edit_package_dimension(part.id,i,float(text)))
                if len(definition.terminals)==2:
                    points=list(definition.terminals.values())
                    self.edit("Lead spacing X (mm)",abs(points[1][0]-points[0][0]),lambda text:self.edit_lead_spacing(part.id,float(text)))
            if not definition.manufacturer_product:
                self.edit('Body appearance color',part.body_color or definition.color,lambda text:setattr(part,'body_color',text))
                for pin,point in definition.terminals.items():
                    self.edit('Terminal '+pin+' local x,y,z',','.join(str(v) for v in point),lambda text,p=pin:self.edit_terminal_anchor(part,p,text))
            from .materials import MATERIALS
            material=QComboBox();material.addItem('Automatic visual finish',None)
            for material_id in MATERIALS:material.addItem(material_id,material_id)
            material.setCurrentIndex(material.findData(part.material_id));material.currentIndexChanged.connect(lambda index:self.apply_material_override(part.id,material.currentData()))
            self.properties.addRow('Surface finish (visual)',material)
            visual=self.project.visual_model(part)
            if visual:self.properties.addRow('Imported body override',QLabel(visual.name+' / '+visual.units+' / '+visual.sha256[:12]))
            if part.passive_leads:self.passive_controls(part)
            self.edit("Name", part.name, lambda text: setattr(self.project.components[part.id], "name", text),metadata=True)
            for index, label in enumerate(("X (mm)", "Y (mm)", "Height (mm)")):
                self.edit(label, part.position[index],
                          lambda text, i=index: self.set_axis(part, "position", i, text))
            self.edit("Rotation (°)", part.orientation[2],
                      lambda text: self.set_axis(part, "orientation", 2, text))
            for key, value in part.properties.items():
                if definition.engineering and definition.engineering.pickup and key in ("coil_count","active","magnetic_polarity","winding_direction"):
                    self.properties.addRow(key.replace('_',' ').capitalize(),QLabel(str(value)))
                    continue
                if definition.shape == "pot" and key in ("taper", "resistance_ohms"):
                    continue
                if key == "position" and definition.states:
                    positions = QComboBox()
                    state_labels = definition.engineering.properties.get('state_labels') if definition.engineering else None
                    positions.addItems(state_labels.value if state_labels else [str(i) for i in range(1,len(definition.states)+1)])
                    positions.setCurrentIndex(value - 1)
                    positions.currentIndexChanged.connect(
                        lambda index: self.set_switch_position(part.id, index + 1))
                    self.properties.addRow("Plug state" if definition.shape=='jack' else "Switch position", positions)
                else:
                    if isinstance(value, bool):
                        checkbox = QCheckBox()
                        checkbox.setChecked(value)
                        checkbox.toggled.connect(lambda checked,k=key: self.change_component_flag(part.id,k,checked))
                        self.properties.addRow(key.replace('_',' ').capitalize(),checkbox)
                    else:
                        self.edit(key.replace("_", " ").capitalize(), value,
                                  lambda text, k=key, kind=type(value): self.set_property(part, k, kind, text))
            terminals = QComboBox()
            terminals.addItem("Choose a terminal", None)
            for terminal in definition.terminals:
                terminals.addItem(definition.terminal_label(terminal), (part.id, terminal))
            terminals.currentIndexChanged.connect(lambda index: self.trace_terminal(terminals.itemData(index)))
            self.properties.addRow("Trace net", terminals)
            if definition.shape == "junction":
                net_name = QLineEdit(placeholderText="Explicit named net")
                domains = QComboBox()
                domains.addItems(["signal_ground","chassis_ground","protective_earth","pickup_shield","cover_ground","case_ground","signal"])
                domain = part.properties.get("ground_domain", "signal_ground")
                if domain in [domains.itemText(i) for i in range(domains.count())]: domains.setCurrentText(domain)
                assign = QPushButton("Assign this terminal to named net")
                assign.clicked.connect(lambda: self.assign_named_net(part.id,next(iter(definition.terminals)),net_name.text(),domains.currentText()))
                self.properties.addRow("Net name",net_name)
                self.properties.addRow("Net scope",domains)
                self.properties.addRow(assign)
        elif wire:
            gauge = QComboBox()
            gauge.setObjectName('wire.awg')
            for awg in (list(range(10,41)) if wire.awg >= 10 else [wire.awg]+list(range(10,41))):
                gauge.addItem("0" * (1 - awg) if awg <= 0 else str(awg), awg)
            gauge.setCurrentIndex(gauge.findData(wire.awg))
            gauge.currentIndexChanged.connect(lambda index: self.set_wire_gauge(wire.id, gauge.itemData(index)))
            self.properties.addRow("AWG", gauge)
            color = QToolButton()
            color.setObjectName('wire.color')
            color.setText(wire.color.upper())
            color.setStyleSheet(f"border-bottom: 3px solid {wire.color}")
            color.clicked.connect(lambda: self.pick_wire_color(wire.id))
            self.properties.addRow("Base insulation color", color)
            self.wire_appearance_controls(wire)
            for key, label, cast in (
                                     ("insulation_mm", "Insulated outer diameter (mm)", float), ("label", "Label", str),
                                     ("material", "Conductor material", str)):
                self.edit(label, getattr(wire, key), lambda text, k=key, t=cast: setattr(wire, k, t(text)))
            self.properties.addRow("Conductor (mm)", QLabel(f"{wire.conductor_mm:.3f}"))
            self.properties.addRow("Area (mm²)", QLabel(f"{wire.conductor_area_mm2:.5f}"))
            for label, endpoint in (("From", wire.source), ("To", wire.destination)):
                self.endpoint_control(wire,label,endpoint,"source" if label=="From" else "destination")
            controls = "; ".join(", ".join(f"{n:g}" for n in point) for point in wire.controls)
            self.edit("Waypoints (x, y, z)", controls, lambda text: setattr(wire, "controls", [
                tuple(float(value.strip()) for value in point.split(","))
                for point in text.split(";") if point.strip()]))
        elif cable:
            self.inspect_cable(cable)
        else:
            self.properties.addRow(QLabel("Select a component or wire."))
        for index in range(self.properties.count()):
            widget = self.properties.itemAt(index).widget()
            if isinstance(widget, QLabel):
                widget.setWordWrap(True)
                widget.setMaximumWidth(340)
        self._inspecting=False

    def edit_package_dimension(self,key,axis,value):
        from .model import PhysicalPackage
        part=self.project.components[key];definition=self.project.definition_for(part)
        dimensions=list(definition.dimensions);dimensions[axis]=value
        package=definition.physical_package.model_dump() if definition.physical_package else {"id":"package.custom."+part.definition_id,"terminals":definition.terminals}
        package["dimensions"]=dimensions
        self.project.set_package(key,PhysicalPackage.model_validate(package))

    def apply_passive_profile(self,key,dims):
        if not dims:return
        self.snapshot()
        for axis,value in enumerate(dims):self.edit_package_dimension(key,axis,value)
        self.refresh()

    def resize_passive_body(self,key,axis,x,y,first):
        import math
        part=self.project.components[key]
        if first:self.snapshot()
        angle=math.radians(part.orientation[2]);dx=x-part.position[0];dy=y-part.position[1]
        local=dx*math.cos(angle)+dy*math.sin(angle) if axis==0 else -dx*math.sin(angle)+dy*math.cos(angle)
        value=max(.2,2*(abs(local)-4))
        self.edit_package_dimension(key,axis,value)
        if axis==1 and self.project.definition_for(part).shape=='resistor':self.edit_package_dimension(key,2,value)
        self.refresh(inspector=False)

    def edit_lead_spacing(self,key,value):
        if value<=0:raise ValueError('Lead spacing must be positive')
        part=self.project.components[key];definition=self.project.definition_for(part)
        package=definition.physical_package.model_copy(deep=True)
        first,second=package.terminals
        a,b=package.terminals[first],package.terminals[second]
        center=(a[0]+b[0])/2
        package.terminals[first]=(center-value/2,a[1],a[2])
        package.terminals[second]=(center+value/2,b[1],b[2])
        self.project.set_package(key,package)

    def change_component_flag(self,key,name,value):
        self.snapshot()
        self.project.components[key].properties[name] = value
        self.refresh(inspector=False)

    def assign_named_net(self,key,terminal_id,name,domain):
        if not name.strip(): return
        self.snapshot()
        net = NamedNet(name=name.strip(),domain=domain,terminals=[Terminal(component_id=key,terminal_id=terminal_id)])
        self.project.named_nets[net.id] = net
        self.refresh(inspector=False)

    def show_engineering(self,key,instance_id=None):
        from html import escape
        definition = self.project.definition_for(self.project.components[instance_id]) if instance_id else self.project.definitions[key]
        engineering = definition.engineering
        if not engineering:return
        dialog = QDialog(self)
        dialog.setWindowTitle(definition.name + " — engineering evidence")
        layout = QVBoxLayout(dialog)
        text = QTextBrowser()
        text.setOpenExternalLinks(True)
        rows = ["<h2>"+escape(engineering.model or definition.name)+"</h2>",
                "<p>"+escape(engineering.verification_summary)+"</p>",
                "<p>"+escape("; ".join(engineering.limitations))+"</p>"]
        rows.append('<p>'+escape('Manufacturer: '+str(engineering.manufacturer_id)+' | Part: '+engineering.part_number+' | Variant: '+engineering.product_variant)+'</p>')
        rows.append('<p>'+escape('Definition: '+definition.definition_id+' revision '+str(definition.revision)+' | Type: '+definition.type_id)+'</p>')
        rows.append('<p>'+escape('Package: '+str(definition.physical_package.id if definition.physical_package else 'none')+' | Electrical specification: '+str(definition.electrical_specification.id if definition.electrical_specification else 'none'))+'</p>')
        for category,members in engineering.verification_groups().items():
            rows.append('<p><b>'+escape(category)+'</b>: '+escape(', '.join(n+': '+status for n,status in members) or 'UNKNOWN / missing evidence')+'</p>')
        from .engineering import validation_issues
        rows.append('<p>Missing evidence: '+escape('; '.join(validation_issues(definition)))+'</p>')
        for terminal in definition.terminals:
            rows.append('<p>'+escape(terminal+'  -  '+definition.terminal_label(terminal))+'</p>')
        if engineering.pickup:
            for conductor in engineering.pickup.conductors:
                rows.append('<p>'+escape(conductor.terminal_id+' / '+conductor.color_name+' / '+conductor.function)+'</p>')
        for name, prop in engineering.properties.items():
            rows.append("<p><b>"+escape(name)+"</b>: "+escape(str(prop.value))+"<br>"+escape(prop.status)+" / "+escape(prop.note)+"</p>")
            for ref in prop.sources:
                source=engineering.sources[ref]
                rows.append('<p><a href="'+escape(source.url,quote=True)+'">'+escape(source.title)+'</a> — '+escape(source.revision)+" / "+escape(prop.locator)+'</p>')
        text.setHtml(''.join(rows));layout.addWidget(text)
        dialog.resize(760,650);dialog.exec()

    def show_validation(self):
        import json
        from .validation import electrical_validation
        dialog=QDialog(self);dialog.setWindowTitle('Structural validation and supported electrical behavior')
        layout=QVBoxLayout(dialog);text=QTextBrowser()
        text.setPlainText(json.dumps(electrical_validation(self.project),indent=2))
        layout.addWidget(text);dialog.resize(800,650);dialog.exec()

    def create_cable_dialog(self):
        from .phase6 import cable_catalog
        dialog=QDialog(self);dialog.setWindowTitle('Create cable  -  independent existing conductors')
        layout=QFormLayout(dialog);kind=QComboBox();templates=cable_catalog()
        kind.addItems(list(templates));layout.addRow('Cable template',kind)
        fields=QWidget();form=QFormLayout(fields);layout.addRow(fields);selectors=[]
        used={w for c in self.project.cables.values() for w in [*c.conductor_wire_ids,c.shield_wire_id] if w}
        available=[w for w in self.project.wires.values() if w.id not in used]
        def populate():
            while form.rowCount():form.removeRow(0)
            selectors.clear();template=templates[kind.currentText()]
            for index in range(template.conductor_count+int(template.shielded)):
                combo=QComboBox();combo.addItem('Select a separate wire',None)
                for w in available:combo.addItem((w.label or 'Wire')+' / '+w.id,w.id)
                selectors.append(combo);form.addRow('Shield' if index==template.conductor_count else 'Conductor '+str(index+1),combo)
        kind.currentTextChanged.connect(populate);populate()
        error=QLabel();layout.addRow(error);button=QPushButton('Create cable');layout.addRow(button)
        def create():
            template=templates[kind.currentText()];members=[c.currentData() for c in selectors]
            try:
                if any(w is None for w in members):raise ValueError('Assign every conductor and shield')
                candidate=self.project.model_copy(deep=True)
                candidate.create_cable(template,members[:template.conductor_count],members[-1] if template.shielded else None)
                Project.model_validate(candidate.model_dump())
            except ValueError as issue:error.setText(str(issue));return
            self.snapshot();self.project=candidate;self.refresh();dialog.accept()
        button.clicked.connect(create);dialog.resize(650,400);dialog.exec()

    def wire_appearance_controls(self, wire):
        from .cable_ui import route_text,parse_points
        self.properties.addRow('Physical insulation thickness (mm)',QLabel(f'{wire.insulation_thickness_mm:g} (nominal/derived unless documented)'))
        self.properties.addRow('Specification source',QLabel(wire.insulation_source))
        for name in ('source_breakout_controls','destination_breakout_controls'):
            self.edit(name.replace('_',' '),route_text(getattr(wire,name)),lambda text,n=name:setattr(wire,n,parse_points(text)))
        self.edit('Body-relative routing component ID',wire.routing_reference_component or '',lambda text:setattr(wire,'routing_reference_component',text or None))
        import json
        self.edit('Physical segments (JSON arrays of x,y,z)',json.dumps(wire.routing_segments),lambda text:setattr(wire,'routing_segments',json.loads(text)))
        if wire.strand_count:self.properties.addRow('Documented strand count',QLabel(str(wire.strand_count)))
        for name in ("stripped_start_mm","stripped_end_mm"):
            self.edit(name.replace("_"," "),getattr(wire,name),lambda text,n=name:setattr(wire,n,float(text)))
        for name,label in (("custom_conductor_mm","Custom conductor diameter (mm; blank = AWG)"),
                           ("display_thickness_mm","Diagram width (mm; blank = physical)")):
            self.edit(label,getattr(wire,name) or '',lambda text,n=name:setattr(wire,n,float(text) if text.strip() else None))
        self.edit('Insulation material',wire.insulation_material,lambda text:setattr(wire,'insulation_material',text))
        self.edit('Stripe angular offset (degrees)',wire.stripe_angle_degrees,lambda text:setattr(wire,'stripe_angle_degrees',float(text)))
        visible=QCheckBox();visible.setChecked(wire.label_visible)
        visible.toggled.connect(lambda value:self.set_wire_attribute(wire.id,'label_visible',value))
        self.properties.addRow('Show wire label',visible)
        for cable in self.project.cables.values():
            if wire.id in [*cable.conductor_wire_ids,cable.shield_wire_id]:
                self.properties.addRow('Cable membership',QLabel(cable.name+' / '+cable.id))
                self.properties.addRow('Conductor ID',QLabel(next(i for i,k in cable.conductors.items() if k==wire.id)))
                for title,callback in [('Route this conductor',lambda checked=False,k=wire.id:self.begin_conductor(k)),('Back to conductor panel',lambda checked=False,k=cable.id:self.select(k))]:
                    button=QPushButton(title);button.clicked.connect(callback);self.properties.addRow(button)

        for name, values in (("stripe_type",("none","longitudinal","spiral")),
                             ("diagram_style",("solid","dashed","dotted","custom")),
                             ("construction",("unspecified","solid","stranded")),
                             ("electrical_function",("signal","shield","ground","power"))):
            combo=QComboBox();combo.addItems(values);combo.setCurrentText(getattr(wire,name))
            combo.currentTextChanged.connect(lambda value,n=name: self.set_wire_attribute(wire.id,n,value))
            self.properties.addRow(name.replace('_',' ').capitalize(),combo)
        stripe=QToolButton();stripe.setText(wire.stripe_color)
        stripe.clicked.connect(lambda: self.pick_wire_color(wire.id,'stripe_color'))
        self.properties.addRow("Stripe color",stripe)
        for name in ("stripe_width_mm","stripe_pitch_mm"):
            self.edit(name.replace('_',' ').capitalize(),getattr(wire,name),lambda text,n=name:setattr(wire,n,float(text)))
        self.edit("Custom dash on/off (mm)",', '.join(str(n) for n in wire.dash_pattern_mm),
                  lambda text:setattr(wire,'dash_pattern_mm',[float(n.strip()) for n in text.split(',')]))
        self.edit("Insulation source",wire.insulation_source,lambda text:setattr(wire,'insulation_source',text))

    def set_wire_attribute(self,key,name,value):
        wire=self.project.wires[key]
        data=wire.model_dump();data[name]=value
        if name in ('insulation_material','custom_conductor_mm'):
            data.update(library_id=None,insulation_source='Explicit instance physical override',insulation_wall_mm=None)
        try: replacement=Wire.model_validate(data)
        except ValueError as error:
            self.statusBar().showMessage(str(error));return
        self.snapshot();self.project.wires[key]=replacement;self.refresh()

    def endpoint_control(self,wire,label,endpoint,end):
        combo=QComboBox()
        combo.setObjectName('wire.endpoint.'+end+'.'+wire.id)
        combo.addItem('Unconnected / free end',None)
        combo.setMinimumContentsLength(14);combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        for part in self.project.components.values():
            cable=next((c for c in self.project.cables.values() if wire.id in c.conductors.values()),None)
            if end=='source' and cable and cable.pickup_component_id and part.id!=cable.pickup_component_id:continue
            definition=self.project.definitions[part.definition_id]
            for terminal_id in definition.terminals:
                combo.addItem(part.name+' / '+definition.terminal_label(terminal_id),(part.id,terminal_id))
        combo.setCurrentIndex(next((j for j in range(combo.count()) if endpoint and combo.itemData(j)==(endpoint.component_id,endpoint.terminal_id)),0))
        combo.currentIndexChanged.connect(lambda i:self.reassign_wire_endpoint(wire.id,end,Terminal(component_id=combo.itemData(i)[0],terminal_id=combo.itemData(i)[1])) if combo.itemData(i) else self.disconnect_conductor(wire.id,end))
        self.properties.addRow(label,combo)

    def reassign_wire_endpoint(self,key,end,terminal):
        before=self.project.model_dump_json()
        try:self.project.reassign_endpoint(key,end,terminal)
        except (KeyError,ValueError) as error:
            self.statusBar().showMessage(str(error));return
        if end=='source':
            for cable in self.project.cables.values():
                if key in cable.conductors.values():cable.mapping_status[key]='manual'
        self.history.append(before);self.future.clear();self.refresh()

    def move_route_point(self,key,index,x,y,first):
        if first:self.snapshot()
        wire=self.project.wires[key]
        wire.controls[index]=(self.snap(x),self.snap(y),wire.controls[index][2])
        self.refresh(inspector=False)

    def show_terminal_labels(self, visible):
        self.canvas.labels_visible = visible
        self.refresh(inspector=False, geometry=False)

    def pot_controls(self, part, definition):
        from .phase4 import pot_package
        self.properties.addRow(QLabel("Electrical"))
        self.edit("Resistance (ohms; e.g. 250k, 1M)", part.properties.get("resistance_ohms", 500000),
                  lambda text: self.set_property(part, "resistance_ohms", float, text))
        taper = QComboBox()
        for label, value in (("Audio/logarithmic", "audio"), ("Linear", "linear"),
                             ("Reverse audio", "reverse_audio"), ("Custom (unspecified curve)", "custom")):
            taper.addItem(label, value)
        taper.setCurrentIndex(max(0, taper.findData(part.properties.get("taper", "audio"))))
        taper.currentIndexChanged.connect(lambda index: self.change_taper(part.id, taper.itemData(index)))
        self.properties.addRow("Taper", taper)
        self.properties.addRow(QLabel("Physical (provisional dimensions, mm)"))
        package = definition.physical_package
        mechanical = package.mechanical if package else {}
        diameter = mechanical.get("housing_diameter_mm", definition.dimensions[0])
        sizes = QComboBox()
        for size in (16, 24, 25, 28):
            sizes.addItem(f"{size} mm", size)
        sizes.addItem("Custom", None)
        sizes.setCurrentIndex(max(0, sizes.findData(diameter)) if diameter in (16,24,25,28) else 4)
        sizes.currentIndexChanged.connect(lambda index: self.change_pot_size(part.id, sizes.itemData(index)))
        self.properties.addRow("Housing size", sizes)
        defaults = pot_package(diameter).mechanical
        defaults.update(mechanical)
        for key in ("housing_diameter_mm", "housing_depth_mm", "shaft_diameter_mm", "shaft_length_mm",
                    "bushing_diameter_mm", "bushing_length_mm"):
            self.edit(key.replace("_", " ").capitalize(), defaults[key],
                      lambda text, k=key: self.update_pot(part.id, k, float(text)))
        for key, values in (("shaft_type", ("split", "solid")), ("shaft_surface", ("knurled", "smooth")),
                            ("mounting_standard", ("metric", "imperial"))):
            combo = QComboBox()
            combo.addItems(values)
            combo.setCurrentText(str(defaults[key]))
            combo.currentTextChanged.connect(lambda value, k=key: self.change_pot_option(part.id, k, value))
            self.properties.addRow(key.replace("_", " ").capitalize(), combo)
        self.properties.addRow(QLabel("Placement"))

    def update_pot(self, key, property_name, value):
        from .phase4 import pot_package
        part = self.project.components[key]
        definition = self.project.definition_for(part)
        mechanical = dict(definition.physical_package.mechanical) if definition.physical_package else {}
        diameter = mechanical.pop("housing_diameter_mm", definition.dimensions[0])
        if property_name == "housing_diameter_mm":
            diameter = value
        else:
            mechanical[property_name] = value
        if len(definition.terminals) == 4:
            package=pot_package(diameter,terminal_ids=tuple(definition.terminals),**mechanical)
        else:
            base=pot_package(diameter,**mechanical)
            factor=diameter/definition.dimensions[0]
            package=definition.physical_package.model_copy(update={"dimensions":base.dimensions,"mechanical":base.mechanical,
                "terminals":{t:(x*factor,y*factor,z) for t,(x,y,z) in definition.terminals.items()}})
        self.project.set_package(key,package)

    def change_pot_size(self, key, size):
        if size is None:
            return
        self.snapshot()
        self.update_pot(key, "housing_diameter_mm", size)
        self.refresh()

    def change_pot_option(self, key, name, value):
        self.snapshot()
        self.update_pot(key, name, value)
        self.refresh()

    def change_taper(self, key, value):
        self.snapshot()
        self.project.components[key].properties["taper"] = value
        self.refresh()

    def set_wire_gauge(self, key, awg):
        wire = self.project.wires[key]
        wall=max(.1,wire.insulation_thickness_mm)
        self.snapshot()
        wire.awg = awg
        wire.strand_count=None
        wire.library_id=None;wire.insulation_source='Explicit instance override; gauge changed from library default'
        wire.insulation_wall_mm=None
        wire.insulation_mm = wire.conductor_mm if wire.insulation_material.lower()=='none' else max(wire.insulation_mm, wire.conductor_mm+2*wall)
        self.refresh()

    def move_cable_point(self,key,name,x,y,first):
        if first:self.snapshot()
        cable=self.project.cables[key]
        point=self.project.cable_path(cable)[0] if name=='jacket_start' and cable.pickup_exit_local is not None else getattr(cable,name) if isinstance(name,str) else cable.controls[name]
        if cable.routing_reference_component:
            self.statusBar().showMessage('Edit body-relative cable coordinates in the inspector');return
        value=(self.snap(x),self.snap(y),point[2])
        if isinstance(name,str):
            setattr(cable,name,value)
            if name=='jacket_start':cable.pickup_exit_local=None
        else:cable.controls[name]=value
        self.refresh(inspector=False)

    def pick_wire_color(self, key, attribute="color"):
        wire = self.project.wires[key]
        color = QColorDialog.getColor(QColor(getattr(wire,attribute)), self, "Wire color",options=QColorDialog.ColorDialogOption.DontUseNativeDialog)
        if color.isValid() and color.name() != getattr(wire,attribute):
            self.snapshot()
            setattr(wire,attribute,color.name())
            self.refresh()

    def set_switch_position(self, key, position):
        self.snapshot()
        self.project.components[key].properties["position"] = position
        self.refresh(inspector=False)

    def trace_terminal(self, terminal):
        self.trace_pin = tuple(terminal) if terminal else None
        self.refresh(inspector=False, geometry=False)
        if self.trace_pin:
            count = len(analyze(self.project).net_for(self.trace_pin))
            self.statusBar().showMessage(f"Conductive net: {count} terminal(s)")

    @staticmethod
    def set_axis(part, attribute, index, text):
        values = list(getattr(part, attribute))
        values[index] = float(text)
        setattr(part, attribute, tuple(values))

    @staticmethod
    def set_property(part, key, kind, text):
        if key.endswith("_ohms"):
            value = parse_value(text, "Ω")
        elif key.endswith("_farads"):
            value = parse_value(text, "F")
        else:
            value = kind(text)
        part.properties[key] = value

    def edit(self, label, value, update,metadata=False):
        field = QLineEdit(str(value))
        field.setObjectName('inspector.'+label)
        self.properties.addRow(label, field)
        generation=self._inspector_generation
        field.editingFinished.connect(lambda: self.apply_field(field, update,generation,metadata))

    def apply_field(self, field, update,generation=None,metadata=False):
        if self._inspecting or (generation is not None and generation!=self._inspector_generation):return
        if not field.isModified():
            return
        field.setModified(False)
        log.info('Component rename' if metadata else 'Inspector value change')
        before = self.project.model_dump_json()
        try:
            update(field.text())
            self.project = Project.model_validate(self.project.model_dump())
        except ValueError as error:
            self.project = Project.model_validate_json(before)
            QMessageBox.warning(self, "Invalid value", str(error))
        else:
            self.history.append(before)
            self.future.clear()
        # Never delete/rebuild the emitting editor inside editingFinished/focusOut.
        if self._field_refresh is None:
            self._field_refresh=not metadata
            QTimer.singleShot(0,self.finish_field_edit)
        else:self._field_refresh=self._field_refresh or not metadata

    def finish_field_edit(self):
        geometry=self._field_refresh;self._field_refresh=None
        if self._closed:return
        self.refresh(geometry=geometry)

    def confirm(self):
        if self.clean == self.project.model_dump_json():
            return True
        buttons = QMessageBox.StandardButton
        choice = QMessageBox.question(self, "Unsaved layout", "Save your changes?",
                                      buttons.Save | buttons.Discard | buttons.Cancel)
        return choice == buttons.Discard or (choice == buttons.Save and self.save())

    def replace(self, project, path=None):
        if not self.confirm():
            return
        self.trace_pin = None
        self.project, self.path = project, path
        if path:
            from .build_ui import recent
            recent(path)
        self.clean = project.model_dump_json()
        self.selection = self.pending = None
        self.routing_conductor=None;self.routing_breakout=None;self.routing_origin=None
        self.canvas.tool = "select"
        self.viewport.wire_mode = False
        self.route_controls = []
        self.history.clear()
        self.future.clear()
        self.refresh()
        self.fit()
        if project.assembly and not self.build.selector.currentIndex():
            self.build.go(0)

    def open(self):
        path, _ = QFileDialog.getOpenFileName(self, "Open layout",dir=QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation), filter="DIYILC (*.diyilc)")
        if path:
            try:
                self.replace(load(Path(path)), Path(path))
            except (ValueError, OSError) as error:
                QMessageBox.warning(self, "Open layout", str(error))

    def save(self, save_as=False):
        path = self.path
        if path is None or save_as:
            filename, _ = QFileDialog.getSaveFileName(self, "Save layout",dir=QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation), filter="DIYILC (*.diyilc)")
            if not filename:
                return False
            path = Path(filename)
            if path.suffix.lower() != ".diyilc":
                path = path.with_suffix(".diyilc")
        try:
            save(self.project, path)
        except (ValueError, OSError) as error:
            QMessageBox.warning(self, "Save layout", str(error))
            return False
        self.path = path
        from .build_ui import recent
        recent(path)
        self.clean = self.project.model_dump_json()
        self.refresh(geometry=False)
        if self.pending or self.passive_start is not None or self.canvas.tool=='place':
            self.statusBar().showMessage('Saved committed layout; the unfinished wire or placement was not included')
        return True

    def export(self, extension):
        filename, _ = QFileDialog.getSaveFileName(self, "Export layout",dir=QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation), filter=f"{extension.upper()} (*.{extension})")
        if not filename:
            return
        path = Path(filename)
        if path.suffix.lower() != f".{extension}":
            path = path.with_suffix(f".{extension}")
        try:
            from .user_data import validate_user_destination
            path=validate_user_destination(path)
            if extension == "svg":
                svg(self.project, path)
            else:
                self.export_png(path)
        except (OSError,ValueError) as error:
            QMessageBox.warning(self, "Export layout", str(error))

    def export_png(self, path):
        scene = self.canvas.scene()
        bounds = scene.itemsBoundingRect().adjusted(-10, -10, 10, 10)
        factor = min(6, 4096 / max(bounds.width(), bounds.height()))
        image = QImage(round(bounds.width()*factor), round(bounds.height()*factor),
                       QImage.Format.Format_ARGB32)
        image.fill(QColor("#141c26"))
        painter = QPainter(image)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        scene.render(painter, source=bounds)
        painter.end()
        if not image.save(str(path)):
            raise OSError("Could not write PNG")

    def closeEvent(self, event):
        if self.confirm():
            self._closed=True
            self.viewport.Finalize()
            event.accept()
        else:
            event.ignore()


def main():
    from .diagnostics import install
    install()
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setStyleSheet(DARK)
    from PySide6.QtGui import QIcon
    from importlib.resources import files
    app.setWindowIcon(QIcon(str(files('diyilc')/'assets/branding/DIYILC.ico')))
    app.setApplicationName('DIYILC');app.setOrganizationName('DIYILC')
    from . import VERSION
    app.setApplicationVersion(VERSION)
    if sys.platform=='win32':
        import ctypes
        kernel=ctypes.WinDLL('kernel32');kernel.CreateMutexW.restype=ctypes.c_void_p
        app._installer_mutex=kernel.CreateMutexW(None,False,'DIYILC.Beta.Application')
    window = Window()
    window.show()
    if '--phase9-smoke-test' in sys.argv:
        from .assembly_exercise import run
        raise SystemExit(run(window,sys.argv[sys.argv.index('--phase9-smoke-test')+1]))
    if '--phase88a-smoke-test' in sys.argv:
        from .smoke_phase88a import run
        raise SystemExit(run(window,sys.argv[sys.argv.index('--phase88a-smoke-test')+1]))
    if '--phase86-smoke-test' in sys.argv or '--beta-installed-smoke-test' in sys.argv:
        from .smoke_beta import run
        flag='--phase86-smoke-test' if '--phase86-smoke-test' in sys.argv else '--beta-installed-smoke-test'
        raise SystemExit(run(window,sys.argv[sys.argv.index(flag)+1]))
    if '--phase853-smoke-test' in sys.argv:
        from .smoke_phase853 import run
        raise SystemExit(run(window,sys.argv[sys.argv.index('--phase853-smoke-test')+1]))
    if '--phase852-smoke-test' in sys.argv:
        from .smoke_phase852 import run
        raise SystemExit(run(window,sys.argv[sys.argv.index('--phase852-smoke-test')+1]))
    if '--phase851-smoke-test' in sys.argv:
        from .smoke_phase851 import run
        raise SystemExit(run(window,sys.argv[sys.argv.index('--phase851-smoke-test')+1]))
    if '--phase85-smoke-test' in sys.argv:
        from .smoke_phase85 import run
        raise SystemExit(run(window,sys.argv[sys.argv.index('--phase85-smoke-test')+1]))
    if '--phase841-smoke-test' in sys.argv:
        from .smoke_phase841 import run
        raise SystemExit(run(window,sys.argv[sys.argv.index('--phase841-smoke-test')+1]))
    if '--phase84-smoke-test' in sys.argv:
        from .smoke_phase84 import run
        raise SystemExit(run(window,sys.argv[sys.argv.index('--phase84-smoke-test')+1]))
    if '--phase83-smoke-test' in sys.argv:
        from .smoke_phase83 import run
        raise SystemExit(run(window,sys.argv[sys.argv.index('--phase83-smoke-test')+1]))
    if '--phase82-smoke-test' in sys.argv:
        from .smoke_phase82 import run
        raise SystemExit(run(window,sys.argv[sys.argv.index('--phase82-smoke-test')+1]))
    if '--phase81-smoke-test' in sys.argv:
        from .smoke_phase81 import run
        raise SystemExit(run(window,sys.argv[sys.argv.index('--phase81-smoke-test')+1]))
    if "--phase8-smoke-test" in sys.argv:
        from .smoke_phase8 import run
        raise SystemExit(run(window,sys.argv[sys.argv.index("--phase8-smoke-test")+1]))
    if "--phase7-smoke-test" in sys.argv:
        from .smoke_phase7 import run
        raise SystemExit(run(window,sys.argv[sys.argv.index("--phase7-smoke-test")+1]))
    if "--passive-smoke-test" in sys.argv:
        from .smoke_passive import run
        raise SystemExit(run(window,sys.argv[sys.argv.index("--passive-smoke-test")+1]))
    if "--phase6-smoke-test" in sys.argv:
        from .smoke_phase6 import run
        index = sys.argv.index("--phase6-smoke-test")
        raise SystemExit(run(window,sys.argv[index+1]))
    if "--phase5-smoke-test" in sys.argv:
        from .smoke_phase5 import run
        index = sys.argv.index("--phase5-smoke-test")
        raise SystemExit(run(window, sys.argv[index+1]))
    if "--smoke-test" in sys.argv:
        from .smoke import run
        index = sys.argv.index("--smoke-test")
        raise SystemExit(run(window, sys.argv[index+1]))
    testing=any('smoke-test' in arg for arg in sys.argv[1:])
    projects=[Path(arg) for arg in sys.argv[1:] if Path(arg).suffix.lower()=='.diyilc'] if not testing else []
    if not testing:
        from .build_ui import setting
        window.build.selector.setCurrentText(setting('interface','DIY Mode'))
    if projects:
        try:window.replace(load(projects[0]),projects[0]);log.info('Launch project loaded successfully')
        except (ValueError,OSError) as exc:log.warning('Launch project rejected',exc_info=True);QMessageBox.warning(window,'Open project',str(exc))
    elif not testing:
        from .build_ui import welcome
        QTimer.singleShot(0,lambda:welcome(window))
    app.exec()
