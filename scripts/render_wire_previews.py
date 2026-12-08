"""Actual VTK physical-wire comparison; no photographic or generated image assets."""
from pathlib import Path
from PySide6.QtWidgets import QApplication
from vtkmodules.vtkRenderingCore import vtkBillboardTextActor3D,vtkWindowToImageFilter
from vtkmodules.vtkIOImage import vtkPNGWriter
from diyilc.model import Project,catalog,Terminal
from diyilc.wire_library import wire_library,add_assembly
from diyilc.viewport import Viewport

root=Path(__file__).resolve().parents[1];app=QApplication([]);p=Project();defs=catalog();d=next(d for d in defs.values() if d.shape=='junction')
rows=[('Cloth push-back','wire.generic.cloth.yellow'),('PVC hookup','wire.generic.pvc.22.stranded'),('Silicone','wire.generic.silicone.22'),('Bare tinned copper','wire.generic.bare.tinned_copper.stranded'),('Metallic braided shield','cable.physical.generic.braided'),('Four cores + shield, jacket hidden','cable.physical.generic.four_conductor_pickup')]
for i,(label,key) in enumerate(rows):
 item=wire_library()[key];pairs=[]
 for j in range(len(item.specs)+int(item.shielded)):
  a=p.add(d.definition_id,d,0,i*14+j*2);b=p.add(d.definition_id,d,75,i*14+j*2)
  pairs.append((Terminal(component_id=a.id,terminal_id=next(iter(d.terminals))),Terminal(component_id=b.id,terminal_id=next(iter(d.terminals)))))
 assembly=add_assembly(p,item,pairs,start=(15,i*14,3),end=(60,i*14,3))
 if item.cable and len(item.specs)==4:assembly.jacket_material='none'
v=Viewport();v.resize(1100,850);v.show();v.sync(p,None);app.processEvents()
for i,(label,_) in enumerate(rows):
 text=vtkBillboardTextActor3D();text.SetInput(label);text.SetPosition(35,i*14-5,6);text.GetTextProperty().SetFontSize(18);text.GetTextProperty().SetColor(.85,.9,.95);v.renderer.AddActor(text)
camera=v.renderer.GetActiveCamera();camera.SetPosition(37,35,200);camera.SetFocalPoint(37,35,0);camera.SetViewUp(0,1,0);camera.ParallelProjectionOn();camera.SetParallelScale(48);v.renderer.ResetCameraClippingRange();v.draw();app.processEvents()
capture=vtkWindowToImageFilter();capture.SetInput(v.GetRenderWindow());capture.ReadFrontBufferOff();capture.Update();writer=vtkPNGWriter();writer.SetFileName(str(root/'docs/phase81_wire_materials.png'));writer.SetInputConnection(capture.GetOutputPort());writer.Write();v.Finalize();v.close()
