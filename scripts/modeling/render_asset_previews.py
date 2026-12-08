"""Four-view visual QA rendered through DIYILC's actual GUI/VTK pipeline, not product photos."""
import json,math,sys
from pathlib import Path
from PySide6.QtWidgets import QApplication,QDockWidget
from PySide6.QtGui import QImage,QPainter,QColor,QFont
from PySide6.QtCore import Qt
from vtkmodules.vtkRenderingCore import vtkWindowToImageFilter
from vtkmodules.vtkIOImage import vtkPNGWriter
from diyilc.desktop import Window
from diyilc.model import Project,catalog,Terminal
from diyilc.production_assets import registry as reference_registry
PHASE84='--phase84' in sys.argv
PHASE83='--phase83' in sys.argv
PHASE82='--phase82' in sys.argv
if PHASE84:
    from diyilc.phase84 import registry
elif PHASE83:
    from diyilc.phase83 import registry
elif PHASE82:
    from diyilc.phase82 import registry
else:registry=reference_registry
from diyilc.model_assets import load_parts
ROOT=Path(__file__).resolve().parents[2];prefix='phase8_4' if PHASE84 else 'phase8_3' if PHASE83 else 'phase82' if PHASE82 else 'phase8';OUT=ROOT/('docs/'+prefix+'_visual');OUT.mkdir(parents=True,exist_ok=True)
app=QApplication([]);window=Window();window.show()
for dock in window.findChildren(QDockWidget):dock.hide()
window.modes.setCurrentText('3D Layout');window.viewport.setFixedSize(512,512);window.set_render_quality(2);app.processEvents()
rows=[]
for item in registry()['assets']:
    p=Project();d=catalog()[('production84.' if PHASE84 else 'production83.' if PHASE83 else 'production82.' if PHASE82 else 'production.')+item['id']];part=p.add(d.definition_id,d,0,0)
    window.clean=window.project.model_dump_json();window.replace(p);window.set_render_quality(2);app.processEvents()
    if window.viewport.import_warnings:raise RuntimeError(window.viewport.import_warnings)
    maps=load_parts(p.visual_model(part));bounds=[mapper.GetBounds() for mapper,_ in maps]
    actual=[f(b[i] for b in bounds) for i,f in zip(range(6),(min,max,min,max,min,max))]
    expected=item['cad_bounds_mm'];error=max(abs(a-b) for a,b in zip(actual,expected))
    if error>.1:raise RuntimeError('Export scale mismatch '+item['id'])
    for actor,(owner,pin) in window.viewport.terminal_actors.items():
        pos=actor.GetUserMatrix().MultiplyPoint((*actor.GetPosition(),1))[:3]
        assert all(abs(a-b)<1e-7 for a,b in zip(pos,p.endpoint(Terminal(component_id=owner,terminal_id=pin))))
    renderer=window.viewport.renderer;scene=renderer.ComputeVisiblePropBounds();center=[(scene[i*2]+scene[i*2+1])/2 for i in range(3)];span=max(scene[i*2+1]-scene[i*2] for i in range(3));camera=renderer.GetActiveCamera()
    views=[('front',(0,-1,0),(0,0,1)),('back',(0,1,0),(0,0,1)),('top',(0,0,1),(0,1,0)),('quarter',(1,-1,.8),(0,0,1))]
    if PHASE83 or PHASE84:views.append(('terminals',(0,1,-.5),(0,0,1)))
    for name,direction,up in views:
        window.viewport.terminal_labels(name=='terminals' if PHASE83 or PHASE84 else True)
        camera.SetFocalPoint(*center);camera.SetPosition(*(center[i]+direction[i]*span*2 for i in range(3)));camera.SetViewUp(*up);camera.SetParallelProjection(name!='quarter');renderer.ResetCamera();camera.Zoom(.9);renderer.ResetCameraClippingRange();window.viewport.draw();app.processEvents()
        capture=vtkWindowToImageFilter();capture.SetInput(window.viewport.GetRenderWindow());capture.ReadFrontBufferOff();capture.Update()
        writer=vtkPNGWriter();writer.SetFileName(str(OUT/(item['id']+'-'+name+'.png')));writer.SetInputConnection(capture.GetOutputPort());writer.Write()
        scalars=capture.GetOutput().GetPointData().GetScalars();assert any(scalars.GetRange(i)[1]-scalars.GetRange(i)[0]>20 for i in range(3))
    (ROOT/'src/diyilc/assets/production'/item['thumbnail']).write_bytes((OUT/(item['id']+'-quarter.png')).read_bytes())
    rows.append({'id':item['id'],'gui_loaded':True,'four_views_rendered':True,'terminal_ids':list(d.terminals),'terminal_alignment_checked':True,'maximum_scale_error_mm':error,'visual_approval':'PENDING_REVIEW','manufacturer_accuracy':item.get('verification','NOT_CLAIMED; generic provisional construction')})
    print('Rendered four views: '+item['id'],flush=True)

def sheet(filename,columns,views):
    cells=[(item,view) for item in registry()['assets'] for view in views];width=columns*360;height=math.ceil(len(cells)/columns)*395
    image=QImage(width,height,QImage.Format.Format_RGB32);image.fill(QColor('#1b242f'));paint=QPainter(image);paint.setFont(QFont('Segoe UI',10));paint.setPen(QColor('#e2e8ef'))
    for i,(item,view) in enumerate(cells):
        x=(i%columns)*360;y=(i//columns)*395;source=QImage(str(OUT/(item['id']+'-'+view+'.png')))
        paint.drawImage(x,y,source.scaled(360,360,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation));paint.drawText(x+8,y+377,item['id']+' / '+view)
    paint.end();image.save(str(ROOT/'docs'/filename))
sheet(prefix+'_contact_sheet.png',3,['quarter']);sheet(prefix+'_four_view_sheet.png',4,['front','back','top','quarter'])
if PHASE83 or PHASE84:sheet(prefix+'_terminal_sheet.png',4,['terminals'])
(OUT/'validation.json').write_text(json.dumps(rows,indent=2)+'\n',encoding='utf-8');window.clean=window.project.model_dump_json();window.close()
