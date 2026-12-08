"""Camera controls and field-level evidence for the shared selectable 3D viewport."""
from PySide6.QtWidgets import QDialog,QVBoxLayout,QHBoxLayout,QPushButton,QLabel,QCheckBox,QComboBox
from PySide6.QtCore import QTimer
from .viewport import Viewport
from .model import Project

class ComponentInspector(QDialog):
    def __init__(self,definition,parent=None):
        super().__init__(parent);self.setWindowTitle(definition.name+' — component inspection')
        layout=QVBoxLayout(self);bar=QHBoxLayout();layout.addLayout(bar)
        self.viewport=Viewport();self.viewport.inspection_mode=True;self.project=Project();self.part=self.project.add(definition.definition_id,definition,0,0)
        for name in ('Front','Rear','Top','Bottom','Perspective'):
            button=QPushButton(name);button.clicked.connect(lambda checked=False,n=name:self.view(n));bar.addWidget(button)
        options=QHBoxLayout();layout.addLayout(options)
        self.labels=QCheckBox('Terminal labels');self.labels.setChecked(True);self.labels.toggled.connect(self.viewport.terminal_labels);options.addWidget(self.labels)
        self.quality=QComboBox();self.quality.addItems(['Realistic','Engineering','Inspection']);self.quality.setCurrentIndex(2);self.quality.currentIndexChanged.connect(self.render_mode);options.addWidget(self.quality)
        self.pin_selector=QComboBox();self.pin_selector.addItem('Select a terminal',None)
        for pin in definition.terminals:self.pin_selector.addItem(definition.terminal_label(pin),pin)
        self.pin_selector.currentIndexChanged.connect(lambda _:self.select_pin(self.pin_selector.currentData()));options.addWidget(self.pin_selector,1)
        self.dimensions=QCheckBox('Dimensions (mm)');options.addWidget(self.dimensions)
        layout.addWidget(self.viewport)
        e=definition.engineering;manufacturer=definition.manufacturer_product
        caption=f"{definition.name}\nPackage: {' × '.join(f'{n:g}' for n in definition.dimensions)} mm; full assembly bounds include tabs, leads and protrusions.\n"
        caption+=('Manufacturer: '+manufacturer.manufacturer_id.removeprefix('manufacturer.').replace('_',' ')+' / '+manufacturer.part_number+'\n') if manufacturer else 'Generic construction\n'
        caption+='Evidence: '+(e.verification_summary if e else 'Unverified')+'. '+definition.dimension_source
        if definition.visual_asset_id:
            from .production_assets import asset_record
            b=asset_record(definition.visual_asset_id)['cad_bounds_mm']
            caption+='\nComplete authored assembly bounds: '+' × '.join(f'{b[2*i+1]-b[2*i]:.2f}' for i in range(3))+' mm (includes cable stubs and protrusions).'
        self.info=QLabel(caption);self.info.setWordWrap(True);layout.addWidget(self.info)
        self.selected_terminal=QLabel('Left drag: full orbit • middle drag: pan • wheel: zoom • click a terminal to select');layout.addWidget(self.selected_terminal)
        self.viewport.wire_mode=True
        self.viewport.terminal.connect(lambda pin:self.pin_selector.setCurrentIndex(self.pin_selector.findData(pin.terminal_id)))
        self.viewport.terminal_labels(True);self.viewport.sync(self.project,None);QTimer.singleShot(0,lambda:self.view('Perspective'))
        from vtkmodules.vtkRenderingAnnotation import vtkCubeAxesActor
        self.axes=vtkCubeAxesActor();self.axes.SetCamera(self.viewport.renderer.GetActiveCamera());self.axes.SetBounds(*self.viewport.renderer.ComputeVisiblePropBounds());self.axes.SetXTitle('X (mm)');self.axes.SetYTitle('Y (mm)');self.axes.SetZTitle('Z (mm)');self.axes.SetVisibility(False);self.axes.PickableOff();self.viewport.renderer.AddActor(self.axes)
        for i in range(3):self.axes.GetTitleTextProperty(i).SetColor(.8,.85,.9);self.axes.GetLabelTextProperty(i).SetColor(.8,.85,.9)
        self.dimensions.toggled.connect(lambda visible:(self.axes.SetVisibility(visible),self.viewport.draw()))

    def select_pin(self,pin):
        for actor,(_,name) in self.viewport.terminal_actors.items():
            actor.GetProperty().SetColor(*((.22,.9,.78) if name==pin else self.viewport.base_rgb[actor]));actor.GetProperty().SetAmbient(.45 if name==pin else .12)
        for label in self.viewport.labels:label.GetTextProperty().SetBold(label.GetInput()==pin)
        if pin:self.selected_terminal.setText('Selected terminal: '+pin+' — electrical anchor unchanged')
        self.viewport.draw()

    def view(self,name):
        renderer=self.viewport.renderer;b=renderer.ComputeVisiblePropBounds();center=[(b[i*2]+b[i*2+1])/2 for i in range(3)];span=max(b[i*2+1]-b[i*2] for i in range(3))
        direction={'Front':(0,-1,0),'Rear':(0,1,0),'Top':(0,0,1),'Bottom':(0,0,-1),'Perspective':(1,-1,.8)}[name]
        cam=renderer.GetActiveCamera();cam.SetFocalPoint(*center);cam.SetPosition(*(center[i]+direction[i]*span*2 for i in range(3)));cam.SetViewUp(0,1,0) if name in ('Top','Bottom') else cam.SetViewUp(0,0,1)
        cam.SetParallelProjection(name!='Perspective');renderer.ResetCamera();renderer.ResetCameraClippingRange();self.viewport.draw()

    def render_mode(self,index):
        self.viewport.render_quality='simplified' if index==1 else 'detailed';self.viewport.advanced_materials=index!=1;self.viewport.inspection_mode=index==2
        self.viewport.sync(self.project,None);self.viewport.terminal_labels(self.labels.isChecked())
        self.select_pin(self.pin_selector.currentData())

    def done(self,result):
        self.viewport.Finalize();super().done(result)
