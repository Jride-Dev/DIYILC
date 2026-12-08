"""Value-derived original surface ink; no invented serial/date codes or generic brand decals."""
import math
from functools import lru_cache
from vtkmodules.vtkRenderingFreeType import vtkVectorText
from vtkmodules.vtkCommonDataModel import vtkPolyData
from vtkmodules.vtkRenderingCore import vtkPolyDataMapper,vtkActor

def capacitor_code(value,tolerance):
 pf=value*1e12
 if pf<=0:return ''
 exponent=math.floor(math.log10(pf))-1;digits=round(pf/10**exponent)
 code=str(digits)+str(exponent) if 0<=exponent<=9 and 10<=digits<=99 and abs(digits*10**exponent-pf)<max(.01,pf*1e-6) else f'{value*1e9:g}nF'
 return code+{5:'J',10:'K',20:'M'}.get(tolerance,'')

def marking_lines(definition,part):
 style=definition.physical_package.mechanical.get('marking_style','none') if definition.physical_package else 'none'
 values=part.properties;cap=values.get('capacitance_farads',0);tol=values.get('tolerance_percent',0)
 if style=='cde225p':
  voltage=values.get('voltage_rating',0);identity='CDE225P' if values==definition.properties else 'INSTANCE'
  return style,[identity+(f'{voltage:g}V' if voltage else ''),capacitor_code(cap,tol)]
 if style=='disc':return style,[capacitor_code(cap,tol)]
 if style=='tubular':return style,[f'{cap*1e6:g}uF']
 if style in ('radial_electrolytic','axial_film'):return style,[f'{cap*1e6:g}uF' if cap>=1e-6 else f'{cap*1e9:g}nF',f"{values.get('voltage_rating',0):g}V"]
 return style,[]

@lru_cache(maxsize=128)
def ink_mapper(text,dims,style,index):
 text_source=vtkVectorText();text_source.SetText(text);text_source.Update();mesh=vtkPolyData();mesh.DeepCopy(text_source.GetOutput());bounds=mesh.GetBounds();w,d,h=dims
 if style in ('radial_electrolytic','axial_film'):
  # Curved ink needs small triangles: broad glyph faces otherwise chord through the can.
  from vtkmodules.vtkFiltersModeling import vtkLinearSubdivisionFilter
  subdivide=vtkLinearSubdivisionFilter();subdivide.SetInputData(mesh);subdivide.SetNumberOfSubdivisions(3);subdivide.Update();mesh.DeepCopy(subdivide.GetOutput())
 available=w*(.72 if style=='cde225p' else .64);scale=min(available/max(.01,bounds[1]-bounds[0]),h*(.14 if style=='cde225p' else .18))
 for i in range(mesh.GetNumberOfPoints()):
  px,py,_=mesh.GetPoint(i);x=(px-(bounds[0]+bounds[1])/2)*scale
  if style in ('tubular','axial_film'):
   y=(py-bounds[2])*scale+(1.1 if index==0 else -1.8);z=h/2+math.sqrt(max(.05,(d/2)**2-y*y))+.04
  else:
   z=(py-bounds[2])*scale+h*(.57 if index==0 else .28)
   y=-d/2-.04
   if style=='disc':y=-d/2*math.sqrt(max(.06,1-(x*x+(z-h/2)**2)/(w*w/4)))-.035
   if style=='radial_electrolytic':y=-math.sqrt(max(.1,(d/2)**2-x*x))-.07
  mesh.GetPoints().SetPoint(i,x,y,z)
 mesh.GetPoints().Modified();mapper=vtkPolyDataMapper();mapper.SetInputData(mesh);mapper.SetObjectName('value marking: '+text);return mapper

def actors(definition,part):
 style,lines=marking_lines(definition,part)
 for i,text in enumerate(lines):
  if not text:continue
  actor=vtkActor();actor.SetMapper(ink_mapper(text,tuple(definition.dimensions),style,i));actor.GetProperty().SetColor(*((.83,.78,.61) if style in ('tubular','radial_electrolytic') else (.12,.105,.08)));actor.GetProperty().SetAmbient(.3);actor.GetProperty().SetDiffuse(.6);actor.PickableOff();yield actor
