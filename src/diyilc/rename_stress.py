"""Repeatable native rename stress without saving over the input project."""
from time import perf_counter
from pathlib import Path
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication,QLineEdit,QScrollArea
from .model import save,load
from .electrical import analyze

def exercise(window,project,iterations=20,work=Path('build/rename-stress')):
 work=Path(work);work.mkdir(parents=True,exist_ok=True)
 window.clean=window.project.model_dump_json();window.replace(project);window.modes.setCurrentText('Split View');QApplication.processEvents()
 ids=[p.id for p in project.components.values() if project.definition_for(p).shape=='pot']
 if not ids:raise ValueError('Stress project needs a potentiometer')
 original=analyze(project).nets;attempts=0;start=perf_counter()
 for i in range(iterations):
  if i==iterations//2:
   save(window.project,work/'roundtrip.diyilc');window.clean=window.project.model_dump_json();window.replace(load(work/'roundtrip.diyilc'))
  for key in ids:
   if i%10==0:window.move(key,5,0,True)
   window.select(key);QApplication.processEvents();actors=set(window.viewport.actors)
   field=window.findChild(QLineEdit,'inspector.Name')
   area=next(s for s in window.findChildren(QScrollArea) if s.isAncestorOf(field));area.ensureWidgetVisible(field)
   window.activateWindow();QTest.mouseClick(field,Qt.MouseButton.LeftButton);QApplication.processEvents()
   field.selectAll();QTest.keyClicks(field,f'Stress potentiometer {i}')
   if i%2:QTest.mouseClick(window.search,Qt.MouseButton.LeftButton)
   else:QTest.keyClick(field,Qt.Key.Key_Return)
   QApplication.processEvents()
   assert window.project.components[key].name==f'Stress potentiometer {i}'
   assert set(window.viewport.actors)==actors
   assert analyze(window.project).nets==original
   attempts+=1
 return {'success':True,'rename_attempts':attempts,'potentiometers':len(ids),'split_view':True,'return_and_focus_out':True,'wired_components_and_movement':True,'save_reload':True,'native_geometry_preserved':True,'elapsed_seconds':round(perf_counter()-start,3),'limitation':'No original crash dump was available; passing stress does not prove the intermittent native crash eliminated.'}
