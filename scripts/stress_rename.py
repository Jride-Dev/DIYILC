"""Run from F:\\DIYILC with PYTHONPATH=src; input projects are never overwritten."""
import argparse,json,hashlib
from pathlib import Path
from PySide6.QtWidgets import QApplication
from diyilc.desktop import Window
from diyilc.diagnostics import install
from diyilc.model import load
from diyilc.phase81 import make_phase81_demo
from diyilc.rename_stress import exercise

p=argparse.ArgumentParser();p.add_argument('--project',type=Path);p.add_argument('--iterations',type=int,default=100);p.add_argument('--output',type=Path,default=Path('docs/phase81_rename_stress.json'));a=p.parse_args()
install();app=QApplication([]);w=Window();w.show()
original=hashlib.sha256(a.project.read_bytes()).hexdigest() if a.project else None
try:
 result=exercise(w,load(a.project) if a.project else make_phase81_demo(),a.iterations)
 if a.project:assert hashlib.sha256(a.project.read_bytes()).hexdigest()==original
 result['input_file_unchanged']=True
 a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8');print(json.dumps(result))
finally:
 w.clean=w.project.model_dump_json();w.close();app.processEvents()
