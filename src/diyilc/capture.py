"""Capture the native Qt shell with its actual VTK framebuffer."""
from pathlib import Path
from PySide6.QtGui import QImage,QPainter
from vtkmodules.vtkRenderingCore import vtkWindowToImageFilter
from vtkmodules.vtkIOImage import vtkPNGWriter

def capture_window(window,path):
 path=Path(path);window.viewport.draw()
 frame=vtkWindowToImageFilter();frame.SetInput(window.viewport.GetRenderWindow());frame.ReadFrontBufferOff();frame.Update()
 vtk_path=path.with_name(path.stem+'-3d.png');writer=vtkPNGWriter();writer.SetFileName(str(vtk_path));writer.SetInputConnection(frame.GetOutputPort());writer.Write()
 image=window.grab();painter=QPainter(image);position=window.viewport.mapTo(window,window.viewport.rect().topLeft());painter.drawImage(position,QImage(str(vtk_path)));painter.end();image.save(str(path))
