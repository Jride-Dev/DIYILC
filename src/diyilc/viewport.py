"""VTK scene for the shared project."""

from functools import lru_cache

import vtkmodules.qt
from PySide6.QtCore import Signal,Qt
from vtkmodules.vtkCommonCore import vtkPoints
from vtkmodules.vtkCommonDataModel import vtkCellArray, vtkPolyData
from vtkmodules.vtkCommonMath import vtkMatrix4x4
from vtkmodules.vtkFiltersCore import vtkTubeFilter, vtkPolyDataNormals, vtkTriangleFilter, vtkAppendPolyData
from vtkmodules.vtkFiltersSources import vtkCubeSource, vtkCylinderSource, vtkSphereSource
from vtkmodules.vtkInteractionStyle import vtkInteractorStyleTrackballCamera
from vtkmodules.vtkRenderingCore import (
    vtkActor, vtkBillboardTextActor3D, vtkCellPicker, vtkPolyDataMapper, vtkRenderer,
)
import vtkmodules.vtkRenderingFreeType  # Registers the label renderer.
import vtkmodules.vtkRenderingOpenGL2  # Registers the rendering backend.

from .vector import GROUND_SEGMENTS, resistor_bands
from .wire_geometry import render_strokes as strokes
from .model import Terminal

vtkmodules.qt.PyQtImpl = "PySide6"
from vtkmodules.qt.QVTKRenderWindowInteractor import QVTKRenderWindowInteractor


@lru_cache(maxsize=256)
def rgb(color):
    return tuple(int(color[index:index+2], 16) / 255 for index in (1, 3, 5))


@lru_cache(maxsize=256)
def mesh_mapper(shape, size):
    """Share immutable local meshes; each instance retains its own actor transform."""
    if shape == "beveled_box":
        w, d, h = (value/2 for value in size)
        bevel = min(.6, w*.1, d*.1, h*.1)
        points = vtkPoints()
        cells = vtkCellArray()
        for z, inset in ((-h,bevel),(-h+bevel,0),(h-bevel,0),(h,bevel)):
            x,y=w-inset,d-inset
            corners=((-x+bevel,-y),(x-bevel,-y),(x,-y+bevel),(x,y-bevel),
                     (x-bevel,y),(-x+bevel,y),(-x,y-bevel),(-x,-y+bevel))
            for px,py in corners:
                points.InsertNextPoint(px,py,z)
        def polygon(ids):
            cells.InsertNextCell(len(ids))
            for value in ids:
                cells.InsertCellPoint(value)
        polygon(list(reversed(range(8))))
        polygon(list(range(24,32)))
        for ring in range(3):
            for index in range(8):
                nxt=(index+1)%8
                polygon([ring*8+index,ring*8+nxt,(ring+1)*8+nxt,(ring+1)*8+index])
        mesh=vtkPolyData(); mesh.SetPoints(points); mesh.SetPolys(cells)
        triangles=vtkTriangleFilter(); triangles.SetInputData(mesh)
        normals=vtkPolyDataNormals(); normals.SetInputConnection(triangles.GetOutputPort())
        normals.SetFeatureAngle(50); normals.SplittingOn(); normals.ConsistencyOn()
        normals.Update()
        mapper=vtkPolyDataMapper(); mapper.SetInputData(normals.GetOutput())
        return mapper
    if shape in ("rimmed_cylinder","resistor_body","ring","nut_ring","tab_plate"):
        from .geometry import profile_mapper
        return profile_mapper(shape,tuple(size))
    source = {"box": vtkCubeSource, "cylinder": vtkCylinderSource, "hex": vtkCylinderSource, "sphere": vtkSphereSource}[shape]()
    if shape == "box":
        source.SetXLength(size[0]); source.SetYLength(size[1]); source.SetZLength(size[2])
    elif shape in ("cylinder", "hex"):
        source.SetRadius(size[0]/2); source.SetHeight(size[2]); source.SetResolution(6 if shape == "hex" else 36)
    else:
        source.SetRadius(size[0]/2)
    source.Update()
    mapper=vtkPolyDataMapper(); mapper.SetInputData(source.GetOutput())
    return mapper


def solid(shape, center, size):
    actor=vtkActor()
    actor.SetMapper(mesh_mapper(shape,tuple(size)))
    if shape in ("cylinder", "hex"):
        actor.RotateX(90)
    if shape == "sphere":
        actor.SetScale(1,size[1]/size[0],size[2]/size[0])
    if shape == "beveled_box":
        material=actor.GetProperty()
        material.SetInterpolationToPhong(); material.SetDiffuse(.75)
        material.SetSpecular(.3); material.SetSpecularPower(28)
        material.EdgeVisibilityOn(); material.SetEdgeColor(.18,.23,.25)
    actor.SetPosition(*center)
    return actor


def solids(definition, part=None):
    if definition.shape=='module' and definition.properties.get('board_shape'):
        from .board_parts import solids as package_solids
        yield from package_solids(definition)
        return
    if definition.shape=='module' and definition.properties.get('generic_package'):
        from .generic_packages import solids as generic_solids
        yield from generic_solids(definition)
        return
    w, d, h = definition.dimensions
    shape = definition.shape
    metal = "#adbfc9"
    pickup = definition.engineering.pickup if definition.engineering else None
    mechanical=dict(definition.physical_package.mechanical) if definition.physical_package else {}
    body_depth=definition.engineering.properties.get('body_depth_mm') if definition.engineering else None
    if shape=='pot' and body_depth and body_depth.status.startswith('VERIFIED_'):
        mechanical.setdefault('housing_diameter_mm',w);mechanical.setdefault('housing_depth_mm',body_depth.value)
        mechanical.setdefault('bushing_diameter_mm',9.525)  # visual approximation, not newly verified lug/shaft CAD
    if shape == "pickup" and pickup:
        if pickup.physical_parts:
            for physical in pickup.physical_parts:
                yield physical.primitive, physical.position, physical.dimensions, physical.color
        elif pickup.construction == "precision_split_coil":
            yield "box", (-w/4,-d*.225,h/2), (w/2,d*.55,h), definition.color
            yield "box", (w/4,d*.225,h/2), (w/2,d*.55,h), definition.color
        else:
            yield "box", (0,0,h/2), (w,d,h), definition.color
            yield "box", (0,0,.5), (w,d,1), metal
        for point in pickup.mounting_points:
            if not pickup.physical_parts:yield "box", point, (6,6,1), metal
        for pole in pickup.poles:
            if pole.style in ("covered","concealed"):continue
            x,y,z=pole.position
            width,depth,height=pole.dimensions
            primitive = "box" if pole.style == "blade" else "hex" if pole.style == "hex_screw" else "cylinder"
            yield primitive, (x,y,z+height/2), pole.dimensions, metal
            if pole.style == "slotted_screw":
                yield "box", (x,y,z+height+.02), (width*.75,.5,.08), "#303944"
            if pole.style == "hex_screw":
                yield "hex", (x,y,z+height+.02), (width*.5,depth*.5,.08), "#303944"
        if pickup.cable_exit:
            yield "cylinder", pickup.cable_exit, (3,3,5), "#25262a"
    elif definition.variant == "ground-symbol":
        for x1, y1, x2, y2 in GROUND_SEGMENTS:
            yield "box", ((x1+x2)/2, (y1+y2)/2, 1), (
                max(.8, abs(x2-x1)), max(.8, abs(y2-y1)), .8), definition.color
    elif shape == "junction":
        yield "sphere", (0, 0, h / 2), (w, d, h), definition.color
    elif shape == "jack" and definition.variant == "pcb_enclosed_trs":
        yield "box", (0,0,h/2), (w,d,h), definition.color
        yield "cylinder", (w/2+1.87,0,8.14), (11.4,11.4,3.74), metal
    elif shape == "pot" and "housing_diameter_mm" in mechanical:
        depth = mechanical["housing_depth_mm"]
        bushing = mechanical["bushing_length_mm"]
        shaft = mechanical["shaft_length_mm"]
        yield "cylinder", (0, 0, depth/2), (w, d, depth), definition.color
        bd = mechanical["bushing_diameter_mm"]
        yield "cylinder", (0, 0, depth+bushing/2), (bd, bd, bushing), metal
        sd = mechanical["shaft_diameter_mm"]
        kind=part.properties.get('pot_type','') if part else ''
        if kind in ('push_pull','push_push'):
            yield "box",(0,0,-7),(10,10,14),"#6f7479"
        if kind in ('dual_gang','blend','concentric'):
            yield "cylinder",(0,0,-depth/2),(w,d,depth),definition.color
        if mechanical["shaft_type"] == "split":
            for side in (-1, 1):
                yield "box", (side*sd*.28, 0, depth+bushing+shaft/2), (sd*.42, sd*.75, shaft), metal
        else:
            yield "cylinder", (0, 0, depth+bushing+shaft/2), (sd, sd, shaft), metal
    elif shape in ("pot", "jack"):
        yield "cylinder", (0, 0, h / 3), (min(w, d), d, h * 2 / 3), definition.color
        yield "cylinder", (0, 0, h * .78), (10, 10, h / 3), metal
        if shape == "pot" and definition.variant.endswith("-split"):
            for x in (-1.8, 1.8):
                yield "box", (x, 0, h), (2.7, 5, h * .55), metal
        else:
            yield "cylinder", (0, 0, h), (6, 6, h * .6), metal
    elif definition.variant == "electrolytic":
        yield "cylinder", (0, 0, h / 2), (w, d, h), definition.color
        yield "cylinder", (0, 0, h), (w * .8, d, .6), metal
    elif definition.variant == "ceramic":
        yield "sphere", (0, 0, h / 2), (w, d, h), definition.color
    elif shape == "resistor":
        if definition.variant == "smd":
            yield "box", (0,0,h/2), (w,d,h), definition.color
        else:
            yield "cylinder", (0, 0, h / 2), (d, d, w), definition.color
            bands=resistor_bands(part) if part else ()
            for index,color in enumerate(bands):
                yield "cylinder", (w*(-.35+index*.7/max(1,len(bands)-1)),0,h/2), (d*1.02,d*1.02,w*.045), color
    else:
        yield "box", (0, 0, h / 2), (w, d, h), definition.color
        if shape == "pickup" and definition.variant != "covered":
            rows = (-d / 4, d / 4) if definition.properties["coil_count"] == 2 else (0,)
            for y in rows:
                for index in range(6):
                    yield "cylinder", ((index - 2.5) * w / 8, y, h), (3, 3, 1.5), metal
        if shape == "switch":
            yield "box", (0, 0, h + 3), (4, 3, 9), metal
        if shape == "pickup" and definition.variant in ("p90-dogear", "jazz-bass", "precision-bass"):
            for x in (-w / 2, w / 2):
                yield "box", (x, 0, 1.2), (8, 7, 2.4), definition.color


def tube(path, diameter):
    points = vtkPoints()
    line = vtkCellArray()
    line.InsertNextCell(len(path))
    for point in path:
        line.InsertCellPoint(points.InsertNextPoint(*point))
    mesh = vtkPolyData()
    mesh.SetPoints(points)
    mesh.SetLines(line)
    filter_ = vtkTubeFilter()
    filter_.SetInputData(mesh)
    filter_.SetRadius(diameter / 2)
    filter_.SetNumberOfSides(12)
    filter_.CappingOn()
    mapper = vtkPolyDataMapper()
    mapper.SetInputConnection(filter_.GetOutputPort())
    actor = vtkActor()
    actor.SetMapper(mapper)
    return actor


@lru_cache(maxsize=64)
def wire_mappers(path, style):
    from types import SimpleNamespace
    wire=SimpleNamespace(**dict(style))
    groups={}
    for points,diameter,color in strokes(path,wire):
        mesh_actor=tube(points,diameter)
        mapper=mesh_actor.GetMapper();mapper.Update()
        groups.setdefault(color,[]).append(mapper.GetInput())
    result=[]
    for color,meshes in groups.items():
        append=vtkAppendPolyData()
        for mesh in meshes:append.AddInputData(mesh)
        append.Update()
        mapper=vtkPolyDataMapper();mapper.SetInputData(append.GetOutput())
        result.append((color,mapper))
    return tuple(result)


def wire_style_key(wire):
    from .wire_geometry import style_key
    return style_key(wire)


class Viewport(QVTKRenderWindowInteractor):
    waypoint=Signal(float,float)
    cancelled=Signal()
    selected = Signal(object)
    terminal = Signal(object)
    pickup_context = Signal(str,object)

    def __init__(self):
        super().__init__()
        self.routing_origin=None;self.active_wire_id=None;self.route_color='#64e4d4'
        self.renderer = vtkRenderer()
        self.renderer.SetBackground(*rgb("#161e28"))
        self.label_layout_observer=self.renderer.AddObserver('StartEvent',lambda *_:self.layout_terminal_labels())
        self.inspection_mode=False
        self.render_quality='detailed'
        self.advanced_materials=True
        self.show_solder=False
        self.import_warnings=[]
        self.last_highlights={}
        self.base_rgb={}
        self.render_cache={}
        self.component_poses={}
        from .materials import studio_environment
        self.environment=studio_environment(self.renderer)
        from vtkmodules.vtkRenderingCore import vtkLight
        key_light=vtkLight();key_light.SetLightTypeToHeadlight();key_light.SetIntensity(.9);self.renderer.AddLight(key_light)
        fill=vtkLight();fill.SetLightTypeToCameraLight();fill.SetPosition(-1,1,1);fill.SetIntensity(.6);self.renderer.AddLight(fill)
        self.GetRenderWindow().AddRenderer(self.renderer)
        self.annotation_renderer=vtkRenderer();self.annotation_renderer.SetLayer(1);self.annotation_renderer.InteractiveOff();self.annotation_renderer.SetActiveCamera(self.renderer.GetActiveCamera());self.annotation_renderer.DrawOff()
        self.GetRenderWindow().SetNumberOfLayers(2);self.GetRenderWindow().AddRenderer(self.annotation_renderer)
        self.interactor = self.GetRenderWindow().GetInteractor()
        self.style = vtkInteractorStyleTrackballCamera()
        self.interactor.SetInteractorStyle(self.style)
        self.observer_ids=[self.style.AddObserver("LeftButtonPressEvent", self.press),self.style.AddObserver("LeftButtonReleaseEvent", self.release),self.style.AddObserver("MouseMoveEvent", self.motion)]
        self.interaction_originals={}
        self.observer_ids += [self.style.AddObserver('StartInteractionEvent',lambda *_:self.interaction_detail(True)),self.style.AddObserver('EndInteractionEvent',lambda *_:self.interaction_detail(False))]
        self._finalized=False
        self.picker = vtkCellPicker()
        self.actors = {}
        self.trace_wires = set()
        self.trace_net = set()
        self.terminal_actors = {}
        self.labels = []
        self.labels_visible = False
        self.beveled_housing = True
        self.wire_mode = False
        self.pending = None
        self.wire_press_terminal = None
        self.consume_wire_release=False
        self.wire_preview = None
        self.started = False
        self.fit_pending = True

    @property
    def wire_mode(self):
        return self._wire_mode

    @wire_mode.setter
    def wire_mode(self, value):
        self._wire_mode = value
        self.picker.InitializePickList()
        if value:
            for actor in self.terminal_actors:
                self.picker.AddPickList(actor)
            self.picker.PickFromListOn()
        else:
            self.picker.PickFromListOff()

    def showEvent(self, event):
        super().showEvent(event)
        if not self.started:
            self.Initialize()
            self.started = True
        if self.fit_pending:
            self.fit(reset=True)
        self.draw()

    def press(self, style, _event):
        self.press_point = self.interactor.GetEventPosition()
        self.wire_press_terminal = None
        if self.wire_mode:
            terminal = self.pick_terminal(*self.press_point)
            if terminal:
                self.consume_wire_release=True
                self.wire_press_terminal = terminal
                if self.pending != terminal:
                    self.terminal.emit(terminal)
                return
            if self.pending or self.routing_origin is not None:
                point=self.pointer_world();self.waypoint.emit(point[0],point[1]);self.wire_press_terminal=self.pending or True;return
        style.OnLeftButtonDown()

    def mousePressEvent(self,event):
        if event.button()==Qt.MouseButton.RightButton and self.wire_mode:
            self.cancelled.emit();event.accept();return
        if event.button()==Qt.MouseButton.RightButton:
            factor=self.GetRenderWindow().GetSize()[0]/max(1,self.width());self.picker.Pick(event.position().x()*factor,(self.height()-event.position().y())*factor,0,self.renderer)
            actor=self.picker.GetActor();owner=self.actors.get(actor,(None,None))[0]
            if hasattr(self,'project') and owner in self.project.components:self.pickup_context.emit(owner,event.globalPosition().toPoint());event.accept();return
        super().mousePressEvent(event)

    def pointer_world(self):
        start=self.routing_origin if self.routing_origin is not None else self.project.endpoint(self.pending);x,y=self.interactor.GetEventPosition()
        self.renderer.SetWorldPoint(*start,1);self.renderer.WorldToDisplay();depth=self.renderer.GetDisplayPoint()[2]
        self.renderer.SetDisplayPoint(x,y,depth);self.renderer.DisplayToWorld();point=self.renderer.GetWorldPoint()
        return tuple(v/point[3] for v in point[:3])

    def release(self, style, _event):
        if self.consume_wire_release or self.wire_press_terminal is not None:
            self.consume_wire_release=False
            target = self.pick_terminal(*self.interactor.GetEventPosition())
            if target and target != self.wire_press_terminal and self.pending:
                self.terminal.emit(target)
            self.wire_press_terminal = None
            if self.wire_preview:
                self.renderer.RemoveActor(self.wire_preview);self.wire_preview = None
            self.draw()
            return
        style.OnLeftButtonUp()
        x, y = self.interactor.GetEventPosition()
        if abs(x - self.press_point[0]) + abs(y - self.press_point[1]) <= 4:
            self.picker.Pick(x, y, 0, self.renderer)
            actor = self.picker.GetActor()
            if self.wire_mode and actor in self.terminal_actors:
                owner, terminal_id = self.terminal_actors[actor]
                self.terminal.emit(Terminal(component_id=owner, terminal_id=terminal_id))
            else:
                self.selected.emit(self.actors[actor][0] if actor in self.actors else None)

    def pick_terminal(self,x,y):
        self.picker.Pick(x,y,0,self.renderer)
        terminal = self.terminal_actors.get(self.picker.GetActor())
        if terminal:return Terminal(component_id=terminal[0],terminal_id=terminal[1])
        # Eyelet holes need a screen-space anchor target even when the ray passes through the hole.
        closest=None;distance=9.0
        for actor,(owner,pin) in self.terminal_actors.items():
            self.renderer.SetWorldPoint(*self.project.endpoint(Terminal(component_id=owner,terminal_id=pin)),1);self.renderer.WorldToDisplay();px,py,_=self.renderer.GetDisplayPoint()
            delta=((x-px)**2+(y-py)**2)**.5
            if delta<distance:closest=(owner,pin);distance=delta
        return Terminal(component_id=closest[0],terminal_id=closest[1]) if closest else None

    def motion(self,style,_event):
        if self.wire_mode and (self.pending or self.routing_origin is not None):
            start=self.routing_origin if self.routing_origin is not None else self.project.endpoint(self.pending)
            x,y=self.interactor.GetEventPosition()
            target=self.pick_terminal(x,y)
            if target:
                end=self.project.endpoint(target)
            else:
                self.renderer.SetWorldPoint(*start,1);self.renderer.WorldToDisplay()
                depth=self.renderer.GetDisplayPoint()[2]
                self.renderer.SetDisplayPoint(x,y,depth);self.renderer.DisplayToWorld()
                point=self.renderer.GetWorldPoint();end=tuple(v/point[3] for v in point[:3])
            if self.wire_preview:self.renderer.RemoveActor(self.wire_preview)
            self.wire_preview=tube([start,*getattr(self,'route_controls',[]),end],.5)
            self.wire_preview.GetProperty().SetColor(*rgb(self.route_color if self.route_color not in ('#171717','#000000') else '#777777'))
            self.wire_preview.PickableOff();self.renderer.AddActor(self.wire_preview)
            self.draw()
        else:
            style.OnMouseMove()

    def add_actor(self, actor, key, color, material_id=None):
        from .materials import apply_material
        if material_id is None:
            definition=self.project.definition_for(self.project.components[key]) if key in self.project.components else None
            if color in ('#adbfc9','#b7c3cc','#a7a99f'):material_id='nickel'
            elif color=='#edbf63':material_id='brass'
            elif color=='#603d28':material_id='phenolic'
            elif key in self.project.wires:material_id='pvc'
            elif definition and definition.shape=='pot':material_id='nickel'
            elif definition and definition.shape=='cap':material_id='epoxy'
            elif definition and definition.shape=='resistor':material_id='ceramic'
            else:material_id='plastic'
        part=self.project.components.get(key)
        if part and part.material_id and self.project.definition_for(part).color==color:
            from .materials import MATERIALS
            material_id=part.material_id;color=MATERIALS[material_id].base_color
        apply_material(actor,material_id,color,self.advanced_materials and self.render_quality=='detailed')
        self.base_rgb[actor]=actor.GetProperty().GetColor()
        self.actors[actor] = (key, color)
        self.renderer.AddActor(actor)

    def sync(self, project, selection):
        if self._finalized:return
        self.interaction_detail(False,redraw=False)
        from .diagnostics import log
        log.info('Renderer update parts=%d wires=%d',len(project.components),len(project.wires))
        self.project = project
        board=project.assembly.board if project.assembly else None
        board_size=(board.columns,board.rows) if board else (11,11) if project.assembly else ()
        if board_size!=getattr(self,'board_size',()):
            self.board_size=board_size
            from .perfboard import board_actors
            for actor in getattr(self,'board_actors',[]):
                self.renderer.RemoveActor(actor)
            self.board_actors = list(board_actors(*board_size)) if board_size else []
            for actor in self.board_actors:
                self.renderer.AddActor(actor)
        self.annotation_renderer.SetDraw(self.inspection_mode)
        old_base=self.base_rgb;self.base_rgb={}
        if self.wire_preview:self.renderer.RemoveActor(self.wire_preview)
        self.wire_preview = None
        self.terminal_actors.clear()
        self.labels.clear()
        self.import_warnings=[]
        old_cache=self.render_cache;self.render_cache={}
        def detach(key):
            record=old_cache.get(key)
            if record:
                for actor,_,_ in record[1]:self.renderer.RemoveActor(actor);self.actors.pop(actor,None);self.last_highlights.pop(actor,None)
                for label in record[2]:self.renderer.RemoveActor(label);self.annotation_renderer.RemoveActor(label)
        def reuse(key,signature):
            record=old_cache.get(key)
            if record is None or record[0]!=signature:
                detach(key);return False
            for actor,color,terminal in record[1]:
                self.base_rgb[actor]=old_base.get(actor,actor.GetProperty().GetColor())
                self.actors[actor]=(key,color)
                if terminal:self.terminal_actors[actor]=terminal
            for label in record[2]:
                if label.GetObjectName()=='terminal_label':label.SetVisibility(self.labels_visible);self.labels.append(label)
                elif label.GetObjectName()=='board_reference':self.labels.append(label)
            self.import_warnings.extend(record[3])
            self.render_cache[key]=record
            return True
        def cache(key,signature,labels,warnings=()):
            self.render_cache[key]=(signature,[(a,c,self.terminal_actors.get(a)) for a,(owner,c) in self.actors.items() if owner==key],labels,tuple(warnings))
        for key, part in project.components.items():
            d=project.definition_for(part)
            visual_asset=project.visual_model(part)
            signature=(d.model_dump_json(),part.model_dump_json(exclude={'position','orientation','name'}), (visual_asset.sha256,visual_asset.model_dump_json(exclude={"data_base64"})) if visual_asset else None,tuple(tuple(project.passive_lead_path(part,pin)) for pin in part.passive_leads),self.render_quality,self.advanced_materials,self.show_solder,self.inspection_mode)
            pose=(part.position,part.orientation)
            if reuse(key,signature):
                if self.component_poses.get(key)!=pose:
                    matrix=vtkMatrix4x4()
                    for column in range(3):
                        transformed=part.transform(tuple(float(i==column) for i in range(3)))
                        for row in range(3):matrix.SetElement(row,column,transformed[row]-part.position[row])
                    for row,v in enumerate(part.position):matrix.SetElement(row,3,v)
                    updated=set()
                    for actor,_,_ in self.render_cache[key][1]:
                        old_matrix=actor.GetUserMatrix()
                        if old_matrix is not None and old_matrix not in updated:old_matrix.DeepCopy(matrix);updated.add(old_matrix)
                    for label in self.render_cache[key][2]:
                        if label.GetObjectName()=='board_reference':
                            label.SetPosition(*part.transform((0,0,d.dimensions[2]+1.2)))
                    for label,anchor in zip(self.render_cache[key][2],d.terminals.values()):
                        x,y,z=part.transform(anchor);label.SetPosition(x,y,z+3)
                self.component_poses[key]=pose;continue
            self.component_poses[key]=pose
            start_labels=len(self.labels)
            start_warnings=len(self.import_warnings)
            definition = project.definition_for(part)
            matrix = vtkMatrix4x4()
            for column in range(3):
                transformed = part.transform(tuple(float(index == column) for index in range(3)))
                for row in range(3):
                    matrix.SetElement(row, column, transformed[row] - part.position[row])
            for row, offset in enumerate(part.position):
                matrix.SetElement(row, 3, offset)
            from .geometry import detail_solids
            imported=False;authored_terminals={}
            mechanical=definition.physical_package.mechanical if definition.physical_package else {}
            cad_variant_matches=all(mechanical.get(name)==mechanical.get('cad_reference_'+name.removesuffix('_mm')) for name in ('shaft_diameter_mm','shaft_length_mm','bushing_length_mm','bushing_diameter_mm','shaft_type','shaft_surface') if 'cad_reference_'+name.removesuffix('_mm') in mechanical)
            if visual_asset and not cad_variant_matches:self.import_warnings.append(part.name+': explicit mechanical override shown procedurally; detailed CAD is the catalog shaft variant')
            if visual_asset and (self.render_quality=='detailed' or visual_asset.production_id) and cad_variant_matches:
                try:
                    from .model_assets import render_parts
                    for mapper,prop in render_parts(visual_asset,self.inspection_mode,self.render_quality=='simplified'):
                        if mapper.GetObjectName().startswith('terminal:'):
                            authored_terminals[mapper.GetObjectName().split(':',1)[1]]=(mapper,prop);continue
                        imported_actor=vtkActor();imported_actor.SetObjectName('production_body');imported_actor.SetMapper(mapper);imported_actor.GetProperty().DeepCopy(prop);imported_actor.SetUserMatrix(matrix)
                        if len(project.components)>=100 and not self.inspection_mode and self.render_quality=='detailed':
                            from .model_assets import engineering_mapper
                            engineering_mapper(mapper)  # Warm interaction detail once, never on the first drag frame.
                        if self.render_quality=='simplified':
                            value=prop.GetColor();imported_actor.GetProperty().SetColor(*(12.92*v if v<=.0031308 else 1.055*v**(1/2.4)-.055 for v in value));imported_actor.GetProperty().SetInterpolationToPhong()
                        if visual_asset.production_id and visual_asset.production_id.startswith('switch.') and mapper.GetObjectName() in ('neutral lever blade','molded lever tip'):
                            imported_actor.SetOrigin(0,0,definition.physical_package.mechanical.get('lever_pivot_z_mm',10));imported_actor.RotateY(definition.physical_package.mechanical.get('lever_step_degrees',12)*(part.properties.get('position',1)-(len(definition.states)+1)/2))
                        if visual_asset.scale_to_package:
                            imported_actor.SetScale(*(definition.dimensions[i]/visual_asset.reference_dimensions_mm[i] for i in range(3)))
                        if part.material_id:
                            from .materials import apply_material
                            apply_material(imported_actor,part.material_id,advanced=self.advanced_materials)
                        color='#'+''.join(f'{round(c*255):02x}' for c in imported_actor.GetProperty().GetColor())
                        self.actors[imported_actor]=(key,color);self.renderer.AddActor(imported_actor)
                        self.base_rgb[imported_actor]=imported_actor.GetProperty().GetColor()
                    imported=True
                except (ValueError,RuntimeError) as error:self.import_warnings.append(part.name+': '+str(error)+'; procedural fallback shown')
            body=[] if imported and visual_asset.mode=='replace_body' else solids(definition,part)
            for shape, center, size, color in detail_solids(definition,part,body,self.render_quality) if body else ():
                if (self.beveled_housing and part.definition_id == "switch.blade.3way.conventional"
                        and shape == "box" and color == definition.color):
                    shape = "beveled_box"
                actor = solid(shape, center, size)
                if definition.variant == "pcb_enclosed_trs" and shape == "cylinder":
                    actor.SetOrientation(0,0,90)
                if definition.shape == "resistor" and shape == "cylinder":
                    actor.SetOrientation(0, 0, 90)
                if definition.shape == "switch" and color == "#adbfc9":
                    position = part.properties["position"]
                    offset = position - (len(definition.states) + 1) / 2
                    actor.RotateY(12 * offset)
                actor.SetUserMatrix(matrix)
                self.add_actor(actor, key, color)
            if imported and visual_asset.dynamic_bands:
                w,d,h=definition.dimensions
                from .vector import resistor_bands
                for index,color in enumerate(resistor_bands(part)):
                    band=solid('cylinder',(w*(-.35+index*.7/max(1,len(resistor_bands(part))-1)),0,h/2),(d*1.012,d*1.012,w*.045));band.SetOrientation(0,0,90);band.SetUserMatrix(matrix);self.add_actor(band,key,color,'ceramic')
            if imported:
                from .component_markings import actors as marking_actors
                for ink in marking_actors(definition,part):
                    ink.SetUserMatrix(matrix);self.actors[ink]=(key,'#d3c79c' if definition.physical_package.mechanical.get('marking_style')=='tubular' else '#1e1b14');self.renderer.AddActor(ink)
                    self.base_rgb[ink]=ink.GetProperty().GetColor()
            for terminal_id, anchor in definition.terminals.items():
                mechanical = definition.physical_package.mechanical if definition.physical_package else {}
                actor = solid("beveled_box" if self.render_quality=="detailed" else "box", anchor, tuple(mechanical.get(f"terminal_{dimension}_mm", default)
                              for dimension, default in (("width",3.2),("depth",2.5),("height",1.3))))
                if visual_asset and visual_asset.terminal_style=='eyelet' and self.render_quality=='detailed':
                    size=tuple(mechanical.get(f'terminal_{dimension}_mm',default) for dimension,default in (('width',3.2),('depth',2.5),('height',.7)))
                    actor=solid('tab_plate' if terminal_id not in ('case_ground','shield') else 'sphere',anchor,size)
                if visual_asset and visual_asset.terminal_style=='pin' and self.render_quality=='detailed':actor=solid('sphere',anchor,(.65,.65,.65))
                if terminal_id in authored_terminals:
                    from .model_assets import centered_terminal_mapper
                    mapper,prop=authored_terminals[terminal_id];original=tuple(mechanical.get('cad_anchor_'+terminal_id+'_'+axis,anchor[i]) for i,axis in enumerate('xyz'))
                    actor=vtkActor();actor.SetMapper(centered_terminal_mapper(mapper,original));actor.SetPosition(*anchor);actor.GetProperty().DeepCopy(prop)
                actor.SetUserMatrix(matrix)
                self.add_actor(actor,key,'#b5bec1' if terminal_id in authored_terminals or (visual_asset and visual_asset.terminal_style=='pin') else '#edbf63')
                self.terminal_actors[actor] = (key, terminal_id)
                if self.show_solder:
                    solder=solid('sphere',(anchor[0],anchor[1],anchor[2]+.5),(2.2,2.2,1.2))
                    solder.SetUserMatrix(matrix);solder.PickableOff();self.add_actor(solder,key,'#a5b1b7','solder')
                label = vtkBillboardTextActor3D()
                label.SetObjectName("terminal_label")
                label.SetInput(part.name+' / '+terminal_id if project.assembly else
                               terminal_id if self.inspection_mode else definition.compact_terminal_label(terminal_id))
                x, y, z = part.transform(anchor)
                label.SetPosition(x, y, z + 3)
                label.GetTextProperty().SetFontSize(11)
                label.GetTextProperty().SetColor(*rgb("#edbf63"))
                label.SetVisibility(self.labels_visible)
                label.PickableOff()
                (self.annotation_renderer if self.inspection_mode else self.renderer).AddActor(label)
                self.labels.append(label)
                if definition.shape in ("resistor", "cap") and not part.passive_leads:
                    x, y, z = anchor
                    body_x = max(-definition.dimensions[0] / 2, min(x, definition.dimensions[0] / 2))
                    lead = tube([(body_x,max(-definition.dimensions[1]/2,min(y,definition.dimensions[1]/2)),max(0,min(z,definition.dimensions[2]))),(x,y,z)],.6)
                    if definition.properties.get('board_shape') or part.package_override and part.package_override.id.startswith('perf.axial.'):
                        mid = definition.dimensions[2]/2
                        lead = tube([(body_x,0,mid),(x,y,mid),(x,y,z)],.6)
                    lead.SetUserMatrix(matrix)
                    self.add_actor(lead, key, "#adbfc9")
            if board:
                ref=vtkBillboardTextActor3D()
                ref.SetInput(part.name)
                ref.SetObjectName("board_reference")
                ref.SetPosition(*part.transform((0,0,definition.dimensions[2]+1.2)))
                ref.GetTextProperty().SetFontSize(13)
                ref.GetTextProperty().SetJustificationToCentered()
                ref.GetTextProperty().SetColor(1,.96,.82)
                ref.GetTextProperty().SetBackgroundColor(.06,.1,.14)
                ref.GetTextProperty().SetBackgroundOpacity(.7)
                ref.PickableOff()
                self.renderer.AddActor(ref)
                self.labels.append(ref)
            for pin,lead in part.passive_leads.items():
                self.add_actor(tube(project.passive_lead_path(part,pin),lead.diameter_mm),key,"#bb784d" if lead.material.lower()=="copper" and lead.color=="#adbfc9" else lead.color,"copper" if lead.material.lower()=="copper" else "tinned_copper")
            cache(key,signature,self.labels[start_labels:],self.import_warnings[start_warnings:])
        for key, wire in project.wires.items():
            signature=(tuple(project.wire_path(wire)),wire.model_dump_json(),self.render_quality,self.advanced_materials)
            if reuse(key,signature):continue
            wire_labels=[]
            path=tuple(tuple(p) for p in project.wire_path(wire))
            from .physical_wires import physical_strokes
            for color,mapper,material_id in physical_strokes(project,wire,wire_mappers,self.render_quality!='simplified'):
                actor=vtkActor();actor.SetMapper(mapper)
                self.add_actor(actor,key,color,material_id)
            if wire.label_visible and wire.label:
                from .wire_geometry import point_at,length
                label=vtkBillboardTextActor3D();label.SetInput(wire.label)
                x,y,z=point_at(path,length(path)/2);label.SetPosition(x,y,z+3)
                label.GetTextProperty().SetFontSize(12);label.GetTextProperty().SetColor(*rgb(wire.color))
                label.PickableOff();self.renderer.AddActor(label);wire_labels.append(label)
            cache(key,signature,wire_labels)
        from .physical_wires import cable_strokes
        for key,cable in project.cables.items():
            signature=(cable.model_dump_json(),tuple(project.cable_path(cable)),self.render_quality,self.advanced_materials)
            if reuse(key,signature):continue
            for color,mapper,material_id in cable_strokes(project,cable,wire_mappers,self.render_quality!='simplified'):
                actor=vtkActor();actor.SetMapper(mapper);self.add_actor(actor,key,color,material_id)
            cache(key,signature,[])
        for key in old_cache.keys()-self.render_cache.keys():detach(key);self.component_poses.pop(key,None)
        self.wire_mode = self.wire_mode
        self.renderer.ResetCameraClippingRange()
        self.highlight(selection)

    def highlight(self, key, group=()):
        states={}
        for actor,(owner,color) in self.actors.items():
            accent='#64e4d4' if owner==key or owner in group else '#f1adfa' if owner in self.trace_wires or self.terminal_actors.get(actor) in self.trace_net else None
            source=getattr(self,'active_source',None)
            if source and self.terminal_actors.get(actor)==(source.component_id,source.terminal_id):accent='#64e4d4'
            from .materials import linear_color
            value=(linear_color(accent) if actor.GetProperty().GetInterpolation()==3 else rgb(accent)) if accent else self.base_rgb.get(actor,rgb(color))
            target=(value,.28 if owner==key else .12)
            if self.last_highlights.get(actor)!=target:
                actor.GetProperty().SetColor(*target[0]);actor.GetProperty().SetAmbient(target[1])
            states[actor]=target
        self.last_highlights=states
        self.draw()

    def draw(self):
        if self._finalized:return
        if self.started and self.isVisible():
            self.GetRenderWindow().Render()

    def interaction_detail(self,active,redraw=True):
        """Large-scene drag detail changes only body meshes; release restores exact idle mappers."""
        if not active:
            for actor,mapper in self.interaction_originals.items():actor.SetMapper(mapper)
            changed=bool(self.interaction_originals);self.interaction_originals.clear()
            if changed and redraw:self.draw()
            return
        if self.inspection_mode or self.render_quality!='detailed' or not hasattr(self,'project') or len(self.project.components)<100:return
        from .model_assets import engineering_mapper
        for actor in self.actors:
            if actor.GetObjectName()=='production_body' and actor not in self.interaction_originals:
                mapper=actor.GetMapper();self.interaction_originals[actor]=mapper;actor.SetMapper(engineering_mapper(mapper))

    def layout_terminal_labels(self):
        """Screen-space offsets preserve physical anchors and pick geometry at every zoom."""
        if not self.inspection_mode or not getattr(self,'labels_visible',False):return
        if hasattr(self,'project') and len(self.project.components)==1:
            width,height=self.GetRenderWindow().GetSize();columns=[[],[]]
            for label in self.labels:
                self.renderer.SetWorldPoint(*label.GetPosition(),1);self.renderer.WorldToDisplay();x,y,_=self.renderer.GetDisplayPoint()
                columns[int(x>=width/2)].append((y,x,label))
            for side,items in enumerate(columns):
                items.sort(key=lambda item:item[0]);spacing=min(18,(height-32)/max(1,len(items)))
                low=max(16,min((items[0][0] if items else 16),height-16-spacing*len(items)))
                for i,(y,x,label) in enumerate(items):
                    text_width=max(24,len(label.GetInput())*6.5)
                    target_x=8 if side==0 else max(width/2,width-text_width-8)
                    label.GetTextProperty().SetJustificationToLeft();label.SetDisplayOffset(round(target_x-x),round(low+i*spacing-y))
            return
        occupied=[]
        for label in getattr(self,'labels',[]):
            if label.GetObjectName()!='terminal_label' or not label.GetVisibility():continue
            self.renderer.SetWorldPoint(*label.GetPosition(),1);self.renderer.WorldToDisplay();x,y,_=self.renderer.GetDisplayPoint()
            width=max(24,len(label.GetInput())*6.5);offset=0
            for candidate in (0,18,-18,36,-36,54,-54,72,-72,90,-90,108,-108):
                rect=(x-width/2,y+candidate,x+width/2,y+candidate+15)
                if not any(rect[0]<b[2]+4 and rect[2]>b[0]-4 and rect[1]<b[3]+2 and rect[3]>b[1]-2 for b in occupied):offset=candidate;break
            label.SetDisplayOffset(0,offset);occupied.append((x-width/2,y+offset,x+width/2,y+offset+15))

    def fit(self, reset=False):
        camera = self.renderer.GetActiveCamera()
        if reset:
            camera.SetFocalPoint(0, 0, 0)
            camera.SetPosition(0.65, -1, 1.1)
            camera.SetViewUp(0, 0, 1)
        if getattr(self,"board_size",()) and self.project.assembly.board:
            cols,rows=self.board_size
            self.renderer.ResetCamera(-4,(cols-1)*2.54+4,-4,(rows-1)*2.54+4,-8,14)
            camera.Zoom(1.13)
        else:
            self.renderer.ResetCamera()
        self.fit_pending = False
        self.draw()

    def Finalize(self):
        if getattr(self,'_finalized',False):return
        self._finalized=True
        for observer in self.observer_ids:self.style.RemoveObserver(observer)
        self.renderer.RemoveObserver(self.label_layout_observer)
        self.picker.InitializePickList()
        super().Finalize()

    def terminal_labels(self, visible):
        self.labels_visible = visible
        for label in self.labels:
            if label.GetObjectName()!='board_reference':
                label.SetVisibility(visible)
        self.draw()

    def projection(self, parallel):
        camera = self.renderer.GetActiveCamera()
        if parallel and not camera.GetParallelProjection():
            import math
            camera.SetParallelScale(camera.GetDistance() * math.tan(math.radians(camera.GetViewAngle()/2)))
        camera.SetParallelProjection(parallel)
        self.draw()
