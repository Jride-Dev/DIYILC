"""Perforated substrate and isolated copper annuli in project millimetres."""
from math import cos, sin, tau
from vtkmodules.vtkCommonCore import vtkPoints
from vtkmodules.vtkCommonDataModel import vtkCellArray, vtkPolyData
from vtkmodules.vtkRenderingCore import vtkActor, vtkPolyDataMapper, vtkBillboardTextActor3D
from .assembly import PITCH, SIZE, BOTTOM


def mesh(pads, columns=SIZE, rows=SIZE):
    points, cells = vtkPoints(), vtkCellArray()

    def quad(*vertices):
        cells.InsertNextCell(4)
        for v in vertices:
            cells.InsertCellPoint(points.InsertNextPoint(*v))

    for row in range(rows):
        for col in range(columns):
            def ring(i, radius, z):
                a = tau*i/24
                x, y = cos(a), sin(a)
                r = radius or PITCH/2/max(abs(x),abs(y))
                return col*PITCH+r*x, row*PITCH+r*y, z
            for i in range(24):
                j = i+1
                if pads:
                    z = BOTTOM-.02
                    quad(ring(i,.5,z), ring(j,.5,z), ring(j,.95,z), ring(i,.95,z))
                else:
                    quad(ring(i,.5,0), ring(i,0,0), ring(j,0,0), ring(j,.5,0))
                    quad(ring(i,.5,BOTTOM), ring(j,.5,BOTTOM), ring(j,0,BOTTOM), ring(i,0,BOTTOM))
                    quad(ring(i,.5,0), ring(j,.5,0), ring(j,.5,BOTTOM), ring(i,.5,BOTTOM))
    if not pads:
        a,b,c = -PITCH/2, (columns-.5)*PITCH, (rows-.5)*PITCH
        corners = [(a,a),(b,a),(b,c),(a,c)]
        for i, p in enumerate(corners):
            q = corners[(i+1)%4]
            quad((*p,0), (*p,BOTTOM), (*q,BOTTOM), (*q,0))
    data = vtkPolyData()
    data.SetPoints(points)
    data.SetPolys(cells)
    mapper = vtkPolyDataMapper()
    mapper.SetInputData(data)
    actor = vtkActor()
    actor.SetMapper(mapper)
    actor.GetProperty().SetColor(*((.91,.54,.23) if pads else (.09,.38,.31)))
    actor.PickableOff()
    return actor


def board_actors(columns=SIZE, rows=SIZE):
    yield mesh(False,columns,rows)
    yield mesh(True,columns,rows)
    for i in range(max(columns,rows)):
        labels=[]
        if i<columns:labels.append((str(i+1),i,-1))
        if i<rows:labels.append((chr(65+i),-1,i))
        for text,x,y in labels:
            label = vtkBillboardTextActor3D()
            label.SetInput(text)
            label.SetPosition(x*PITCH,y*PITCH,0)
            label.GetTextProperty().SetJustificationToCentered()
            label.GetTextProperty().SetVerticalJustificationToCentered()
            label.GetTextProperty().SetFontSize(13)
            label.PickableOff()
            yield label
