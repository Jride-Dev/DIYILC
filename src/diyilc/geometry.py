"""Shared mm geometry profiles and conservative procedural detail selection."""
import math
from functools import lru_cache
from vtkmodules.vtkCommonCore import vtkPoints
from vtkmodules.vtkCommonDataModel import vtkPolyData,vtkCellArray
from vtkmodules.vtkFiltersCore import vtkPolyDataNormals,vtkTriangleFilter
from vtkmodules.vtkRenderingCore import vtkPolyDataMapper

@lru_cache(maxsize=128)
def profile_mapper(kind,size):
    w,d,h=size
    if kind=='resistor_body':
        radius=d/2
        profile=[(-w/2,0),(-w/2,radius*.68),(-w*.42,radius*.92),(-w*.32,radius),(w*.32,radius),(w*.42,radius*.92),(w/2,radius*.68),(w/2,0)]
    elif kind=='tab_plate':
        profile=[(-h/2,1),(-h/2,0),(h/2,0),(h/2,1)]
    elif kind in ('ring','nut_ring'):
        radius=w/2;inner=radius*.64
        profile=[(-h/2,inner),(-h/2,radius),(h/2,radius),(h/2,inner)]
    else:
        radius=w/2;b=min(.3,h*.12,radius*.1)
        profile=[(-h/2,0),(-h/2,radius-b),(-h/2+b,radius),(h/2-b,radius),(h/2,radius-b),(h/2,0)]
    segments=6 if kind=='nut_ring' else 32
    points=vtkPoints();cells=vtkCellArray()
    for z,radius in profile:
        for j in range(segments):
            angle=j*math.tau/segments
            if kind=="tab_plate":
                r=min(w,d)*.22 if radius else 1/max(abs(math.cos(angle))/(w/2),abs(math.sin(angle))/(d/2))
                points.InsertNextPoint(r*math.cos(angle),r*math.sin(angle),z);continue
            x,y=radius*math.cos(angle),radius*math.sin(angle)
            points.InsertNextPoint(z,x,y*h/d if kind=='resistor_body' else y*d/w) if kind=='resistor_body' else points.InsertNextPoint(x,y*d/w,z)
    for i in range(len(profile)):
        for j in range(segments):
            cells.InsertNextCell(4)
            for n in (i*segments+j,i*segments+(j+1)%segments,((i+1)%len(profile))*segments+(j+1)%segments,((i+1)%len(profile))*segments+j):cells.InsertCellPoint(n)
    mesh=vtkPolyData();mesh.SetPoints(points);mesh.SetPolys(cells)
    triangles=vtkTriangleFilter();triangles.SetInputData(mesh)
    normals=vtkPolyDataNormals();normals.SetInputConnection(triangles.GetOutputPort());normals.SetFeatureAngle(45);normals.ConsistencyOn();normals.AutoOrientNormalsOn();normals.Update()
    mapper=vtkPolyDataMapper();mapper.SetInputData(normals.GetOutput());return mapper


def detail_solids(definition,part,base,level='detailed'):
    if level=='simplified':yield from base;return
    manufacturer=bool(definition.manufacturer_product)
    pickup=definition.engineering.pickup if definition.engineering else None
    tab_centers={part.position for part in pickup.physical_parts if part.kind=="mounting_tab"} if pickup else set()
    for shape,center,size,color in base:
        if not manufacturer and shape=="box" and center in tab_centers:shape="tab_plate"
        if shape=='box' and definition.shape in ('cap','pickup','switch','jack'):shape='beveled_box'
        if shape=='cylinder' and definition.shape=='resistor' and color==definition.color:
            shape='resistor_body';size=(size[2],size[0],definition.dimensions[2])
        if shape=='cylinder' and definition.shape=='pot':shape='rimmed_cylinder'
        yield shape,center,size,color
    if definition.shape=='pot' and not manufacturer:
        w,d,h=definition.dimensions;mechanical=definition.physical_package.mechanical
        depth=float(mechanical.get('housing_depth_mm',h*.65));bd=float(mechanical.get('bushing_diameter_mm',10));bushing=float(mechanical.get('bushing_length_mm',h*.2))
        yield 'ring',(0,0,depth+.5),(bd*1.3,bd*1.3,.7),'#adbfc9'
        yield 'nut_ring',(0,0,depth+1.5),(bd*1.4,bd*1.4,1.2),'#adbfc9'
        for z in (depth+2.5,depth+3.4,depth+4.3):
            if z<depth+bushing:yield 'ring',(0,0,z),(bd*1.025,bd*1.025,.25),'#a7a99f'
        yield 'beveled_box',(0,d*.52,depth*.3),(w*.75,4,1.6),'#603d28'
        for angle in (45,135,225,315):
            a=math.radians(angle);yield 'box',(math.cos(a)*w*.46,math.sin(a)*d*.46,depth*.82),(2,2,depth*.3),'#a7a99f'
    # No unverified crimps, threads or mounting hardware are added to manufacturer records.
