import FreeCAD,Part,sys,json
from pathlib import Path
Path('F:/DIYILC/build/freecad_environment.json').write_text(json.dumps({'version':FreeCAD.Version(),'python':sys.version,'part_module':bool(Part.makeBox(1,1,1).isValid())},indent=2))
print('FreeCAD probe complete')
