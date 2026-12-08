"""Export original CAD tessellations to portable glTF 2.0 binary assets, with explicit mm->m conversion."""
import json,math,struct,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'src/diyilc/assets/production';OUT.mkdir(parents=True,exist_ok=True)
PALETTE={
'nickel':('#afb7bd',1,.32),'steel':('#7e858b',.85,.42),'brass':('#b3964e',1,.4),'tinned_copper':('#b5bec1',.85,.35),'copper':('#b47545',1,.38),
'phenolic':('#603d2a',0,.75),'bobbin_plastic':('#26282b',0,.52),'abs':('#202327',0,.55),'pvc':('#272b31',0,.65),'rubber':('#202328',0,.85),
'ceramic':('#a86e35',0,.6),'epoxy':('#9d6331',0,.5),'ink':('#282621',0,.8),'resistor_coating':('#76a2b1',0,.6),'winding_copper':('#77503a',.6,.55)}

def append_blob(blob,data):
    while len(blob)%4:blob.append(0)
    offset=len(blob);blob.extend(data);return offset,len(data)

def optimize(vertices,faces,target):
    if len(faces)<=target:return vertices,faces
    import numpy as np
    from vtkmodules.util.numpy_support import numpy_to_vtk,numpy_to_vtkIdTypeArray,vtk_to_numpy
    from vtkmodules.vtkCommonCore import vtkPoints
    from vtkmodules.vtkCommonDataModel import vtkPolyData,vtkCellArray
    from vtkmodules.vtkFiltersCore import vtkCleanPolyData,vtkDecimatePro
    points=vtkPoints();points.SetData(numpy_to_vtk(np.asarray(vertices,dtype=np.float64),deep=True))
    cells=vtkCellArray();cells.SetData(numpy_to_vtkIdTypeArray(np.arange(0,len(faces)*3+1,3,dtype=np.int64),deep=True),numpy_to_vtkIdTypeArray(np.asarray(faces,dtype=np.int64).ravel(),deep=True))
    mesh=vtkPolyData();mesh.SetPoints(points);mesh.SetPolys(cells)
    clean=vtkCleanPolyData();clean.SetInputData(mesh);clean.Update()
    decimate=vtkDecimatePro();decimate.SetInputData(clean.GetOutput());decimate.SetTargetReduction(1-target/len(faces));decimate.PreserveTopologyOn();decimate.BoundaryVertexDeletionOff();decimate.SetFeatureAngle(25);decimate.Update()
    out=decimate.GetOutput()
    return vtk_to_numpy(out.GetPoints().GetData()).tolist(),vtk_to_numpy(out.GetPolys().GetConnectivityArray()).reshape(-1,3).tolist()


def crease_normals(vertices,faces):
    """Keep flat stamped/cover faces flat while smoothing actual curved surfaces."""
    import numpy as np
    from vtkmodules.vtkCommonCore import vtkPoints
    from vtkmodules.vtkCommonDataModel import vtkCellArray,vtkPolyData
    from vtkmodules.vtkFiltersCore import vtkPolyDataNormals
    from vtkmodules.util.numpy_support import numpy_to_vtk,numpy_to_vtkIdTypeArray,vtk_to_numpy
    points=vtkPoints();points.SetData(numpy_to_vtk(np.asarray(vertices,dtype=np.float64),deep=True))
    cells=vtkCellArray();cells.SetData(numpy_to_vtkIdTypeArray(np.arange(0,len(faces)*3+1,3,dtype=np.int64),deep=True),numpy_to_vtkIdTypeArray(np.asarray(faces,dtype=np.int64).ravel(),deep=True))
    mesh=vtkPolyData();mesh.SetPoints(points);mesh.SetPolys(cells)
    normals=vtkPolyDataNormals();normals.SetInputData(mesh);normals.SetFeatureAngle(35);normals.SplittingOn();normals.ConsistencyOn();normals.AutoOrientNormalsOn();normals.Update();out=normals.GetOutput()
    return vtk_to_numpy(out.GetPoints().GetData()).tolist(),vtk_to_numpy(out.GetPolys().GetConnectivityArray()).reshape(-1,3).tolist(),vtk_to_numpy(out.GetPointData().GetNormals()).tolist()


def export(asset,linearize_colors=False,triangle_budget=40000,preserve_creases=False):
    raw_bounds=[f(point[i] for part in asset['parts'] for point in part['vertices_mm']) for i,f in ((0,min),(0,max),(1,min),(1,max),(2,min),(2,max))]
    binary=bytearray();views=[];access=[];meshes=[];nodes=[];materials=[];geometry=[];mins=[float('inf')]*3;maxs=[-float('inf')]*3
    def accessor(values,kind,component=5126):
        flat=[n for row in values for n in row] if kind!='SCALAR' else values
        fmt='f' if component==5126 else 'I';data=struct.pack('<'+fmt*len(flat),*flat);offset,size=append_blob(binary,data)
        view=len(views);views.append({'buffer':0,'byteOffset':offset,'byteLength':size})
        record={'bufferView':view,'componentType':component,'count':len(values),'type':kind}
        if kind=='VEC3':record.update(min=[min(v[i] for v in values) for i in range(3)],max=[max(v[i] for v in values) for i in range(3)])
        index=len(access);access.append(record);return index
    triangles=0
    total=sum(len(p['triangles']) for p in asset['parts'])
    for part in asset['parts']:
        optimized,faces=optimize(part['vertices_mm'],part['triangles'],max(128,round(triangle_budget*len(part['triangles'])/total)))
        part=dict(part,vertices_mm=optimized,triangles=faces)
        vertices=[[v/1000 for v in point] for point in part['vertices_mm']];faces=part['triangles'];triangles+=len(faces)
        normals=[[0.,0.,0.] for _ in vertices]
        for face in faces:
            a,b,c=[vertices[i] for i in face];u=[b[i]-a[i] for i in range(3)];v=[c[i]-a[i] for i in range(3)]
            n=[u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]]
            for vertex in face:
                for i in range(3):normals[vertex][i]+=n[i]
        for normal in normals:
            scale=math.sqrt(sum(n*n for n in normal)) or 1
            for i in range(3):normal[i]/=scale
        if preserve_creases:vertices,faces,normals=crease_normals(vertices,faces)
        for point in part['vertices_mm']:
            for i in range(3):mins[i]=min(mins[i],point[i]);maxs[i]=max(maxs[i],point[i])
        color,metallic,roughness=PALETTE[part['material']];rgb=[int(color[i:i+2],16)/255 for i in (1,3,5)]
        if linearize_colors:rgb=[v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4 for v in rgb]
        material=len(materials);materials.append({'name':part['material'],'pbrMetallicRoughness':{'baseColorFactor':[*rgb,1],'metallicFactor':metallic,'roughnessFactor':roughness}})
        meshes.append({'name':part['name'],'primitives':[{'attributes':{'POSITION':accessor(vertices,'VEC3'),'NORMAL':accessor(normals,'VEC3')},'indices':accessor([n for face in faces for n in face],'SCALAR',5125),'material':material}]})
        nodes.append({'name':part['name'],'mesh':len(meshes)-1});geometry.append([part['vertices_mm'],faces])
    document={'asset':{'version':'2.0','generator':'DIYILC original FreeCAD production pipeline'},'scene':0,'scenes':[{'nodes':list(range(len(nodes)))}],'nodes':nodes,'meshes':meshes,'materials':materials,'buffers':[{'byteLength':len(binary)}],'bufferViews':views,'accessors':access,'extras':{'source_units':'mm','export_units':'m','generic_provisional':True,'no_third_party_geometry':True}}
    encoded=json.dumps(document,separators=(',',':')).encode();encoded+=b' '*((-len(encoded))%4);binary.extend(b'\0'*((-len(binary))%4))
    glb=struct.pack('<III',0x46546c67,2,12+8+len(encoded)+8+len(binary))+struct.pack('<II',len(encoded),0x4e4f534a)+encoded+struct.pack('<II',len(binary),0x004e4942)+binary
    path=OUT/(asset['id']+'.glb');path.write_bytes(glb)
    assert triangles<200000 and len(glb)<8*1024*1024
    return {'id':asset['id'],'file':path.name,'triangles':triangles,'parts':len(nodes),'bytes':len(glb),'sha256':hashlib.sha256(glb).hexdigest(),'geometry_hash':hashlib.sha256(json.dumps(geometry,separators=(',',':')).encode()).hexdigest(),'cad_bounds_mm':raw_bounds,'source_bounds_mm':[value for pair in zip(mins,maxs) for value in pair],'source_file':'assets/source/'+asset['id']+'.FCStd','materials':sorted({p['material'] for p in asset['parts']}),'cad_notes':asset['notes'],'thumbnail':asset['id']+'.png'}

if __name__=='__main__':
    data=json.loads((ROOT/'build/modeling/reference_meshes.json').read_text(encoding='utf-8'))
    assets=[export(asset) for asset in data]
    manifest=json.loads((ROOT/'docs/phase8_asset_manifest.json').read_text(encoding='utf-8'))
    recipes={a['id']:a for a in manifest['assets'] if a.get('production_batch')=='reference_six'}
    anchors={
      'potentiometer.24_split':{'lug_1':[-6,15,2],'wiper':[0,15,2],'lug_3':[6,15,2],'case_ground':[0,-8.4,10]},
      'capacitor.disc_12':{'a':[-2.5,0,-2],'b':[2.5,0,-2]},
      'resistor.axial_metal_0p25':{'a':[-4.8,0,1.15],'b':[4.8,0,1.15]},
      'pickup.traditional_49':{pin:[x,24,2] for pin,x in zip(('coil_a_start','coil_a_finish','coil_b_start','coil_b_finish','shield'),(-8,-4,0,4,8))},
      'switch.blade5_open':{pin:[x,y,3] for y,pins in ((-11,('pole_a_throw_1','pole_a_throw_2','pole_a_throw_3','pole_a_common')),(11,('pole_b_common','pole_b_throw_1','pole_b_throw_2','pole_b_throw_3'))) for x,pin in zip((-7.5,-2.5,2.5,7.5),pins)},
      'jack.open_ts':{'tip':[-11,7,3],'sleeve':[7,7,3]}}
    for asset in assets:
        recipe=recipes[asset['id']];asset.update(base=recipe['base'],body_dimensions_mm=recipe['body_dimensions_mm'],terminals=anchors[asset['id']],verification='GENERIC_PROVISIONAL',license='Original DIYILC geometry; no third-party geometry/images')

    assets.sort(key=lambda a:list(recipes).index(a['id']))
    assert len({a['geometry_hash'] for a in assets})==len(assets)
    (OUT/'registry.json').write_text(json.dumps({'revision':1,'units':'m','source_units':'mm','assets':assets},indent=2)+'\n',encoding='utf-8')
    print(json.dumps([{k:a[k] for k in ('id','triangles','parts','bytes')} for a in assets],indent=2))
