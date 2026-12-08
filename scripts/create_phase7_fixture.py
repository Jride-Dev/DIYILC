"""Small authored glTF fixture; source geometry is a 10x6x2 mm box body, not manufacturer CAD."""
import base64,json,struct
from pathlib import Path
vertices=[(-.005,-.003,0),(.005,-.003,0),(.005,.003,0),(-.005,.003,0),(-.005,-.003,.002),(.005,-.003,.002),(.005,.003,.002),(-.005,.003,.002)]
indices=[0,2,1,0,3,2,4,5,6,4,6,7,0,1,5,0,5,4,1,2,6,1,6,5,2,3,7,2,7,6,3,0,4,3,4,7]
data=b''.join(struct.pack('<fff',*v) for v in vertices)+struct.pack('<'+'H'*len(indices),*indices)
payload={'asset':{'version':'2.0','generator':'DIYILC authored test fixture'},'scene':0,'scenes':[{'nodes':[0]}],'nodes':[{'mesh':0}],
'meshes':[{'primitives':[{'attributes':{'POSITION':0},'indices':1,'material':0}]}],
'materials':[{'pbrMetallicRoughness':{'baseColorFactor':[.15,.25,.6,1],'metallicFactor':.1,'roughnessFactor':.35}}],
'buffers':[{'byteLength':len(data),'uri':'data:application/octet-stream;base64,'+base64.b64encode(data).decode()}],
'bufferViews':[{'buffer':0,'byteOffset':0,'byteLength':96,'target':34962},{'buffer':0,'byteOffset':96,'byteLength':72,'target':34963}],
'accessors':[{'bufferView':0,'componentType':5126,'count':8,'type':'VEC3','min':[-.005,-.003,0],'max':[.005,.003,.002]},{'bufferView':1,'componentType':5123,'count':36,'type':'SCALAR'}]}
path=Path('tests/fixtures/phase7_authored_body.gltf');path.write_text(json.dumps(payload),encoding='utf-8')
