"""Portable, explicitly scaled model bindings. Import does not verify manufacturer dimensions."""
import base64,hashlib,json,struct,tempfile
from pathlib import Path
from functools import lru_cache
from typing import Literal
from pydantic import BaseModel,ConfigDict,Field,model_validator

class ModelAsset(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
    production_id: str | None = None
    terminal_style: Literal['default','eyelet','pin'] = 'default'
    dynamic_bands: bool = False
    scale_to_package: bool = False
    reference_dimensions_mm: tuple[float,float,float] | None = None
    name: str
    format: Literal['glb','gltf']
    data_base64: str
    units: Literal['mm','cm','m']='m'
    offset_mm: tuple[float,float,float]=(0,0,0)
    rotation_degrees: tuple[float,float,float]=(0,0,0)
    mode: Literal['replace_body','overlay']='replace_body'
    source_url: str=''
    license_note: str='User-provided model; no redistribution license established'

    @model_validator(mode='after')
    def validate_asset(self):
        if self.scale_to_package and (self.reference_dimensions_mm is None or any(v<=0 for v in self.reference_dimensions_mm)):raise ValueError("Scaled model needs positive reference body dimensions")
        payload=decode_asset(self.data_base64,self.format)
        if not isinstance(payload,dict):raise ValueError('Model JSON must be an object')
        if str(payload.get('asset',{}).get('version',''))!='2.0':raise ValueError('Only static glTF 2.0 assets are supported')
        for group in ('buffers','images'):
            for item in payload.get(group,[]):
                uri=item.get('uri','')
                if uri and not uri.startswith('data:'):raise ValueError('Model must be self-contained; embed external buffers/textures before importing')
        if any(payload.get(key) for key in ('animations','skins')):raise ValueError('Use a static model without animation or skinning')
        return self

    @property
    def sha256(self):return asset_hash(self.data_base64)


@lru_cache(maxsize=32)
def asset_hash(encoded):return hashlib.sha256(base64.b64decode(encoded)).hexdigest()

@lru_cache(maxsize=128)
def centered_terminal_mapper(mapper,anchor):
    """Keep authored solder geometry selectable around the same exact local anchor."""
    from vtkmodules.vtkCommonTransforms import vtkTransform
    from vtkmodules.vtkFiltersGeneral import vtkTransformFilter
    from vtkmodules.vtkRenderingCore import vtkPolyDataMapper
    from vtkmodules.vtkCommonDataModel import vtkPolyData
    transform=vtkTransform();transform.Translate(*(-v for v in anchor));f=vtkTransformFilter();f.SetInputData(mapper.GetInput());f.SetTransform(transform);f.Update()
    mesh=vtkPolyData();mesh.DeepCopy(f.GetOutput());out=vtkPolyDataMapper();out.SetInputData(mesh);out.SetObjectName(mapper.GetObjectName());return out


def decode_asset(encoded,format):
    if len(encoded)>12*1024*1024:raise ValueError('Model exceeds 8 MiB import budget')
    try:data=base64.b64decode(encoded,validate=True)
    except ValueError as error:raise ValueError('Invalid embedded model encoding') from error
    if len(data)>8*1024*1024:raise ValueError('Model exceeds 8 MiB import budget')
    if format=='glb':
        if len(data)<20 or data[:4]!=b'glTF' or struct.unpack_from('<I',data,4)[0]!=2:raise ValueError('Invalid GLB 2.0 header')
        if struct.unpack_from('<I',data,8)[0]!=len(data):raise ValueError('GLB length does not match payload')
        size,kind=struct.unpack_from('<II',data,12)
        if kind!=0x4e4f534a or 20+size>len(data):raise ValueError('Missing GLB JSON chunk')
        data=data[20:20+size]
    try:return json.loads(data)
    except (ValueError,UnicodeError) as error:raise ValueError('Invalid model JSON') from error


def asset_from_file(path,**options):
    path=Path(path)
    if path.stat().st_size>8*1024*1024:raise ValueError('Model exceeds 8 MiB import budget')
    return ModelAsset(name=path.name,format=path.suffix.lower().lstrip('.'),data_base64=base64.b64encode(path.read_bytes()).decode(),**options)


@lru_cache(maxsize=64)
def imported_parts(encoded,format,units,offset,rotation):
    import vtkmodules.vtkRenderingOpenGL2
    from vtkmodules.vtkIOImport import vtkGLTFImporter
    from vtkmodules.vtkRenderingCore import vtkRenderWindow,vtkPolyDataMapper,vtkProperty
    from vtkmodules.vtkCommonDataModel import vtkPolyData
    from vtkmodules.vtkCommonTransforms import vtkTransform
    from vtkmodules.vtkFiltersGeneral import vtkTransformFilter
    decode_asset(encoded,format)
    with tempfile.TemporaryDirectory(prefix='diyilc-model-') as directory:
        path=Path(directory,'body.'+format);path.write_bytes(base64.b64decode(encoded))
        importer=vtkGLTFImporter();window=vtkRenderWindow();window.SetOffScreenRendering(True)
        importer.SetRenderWindow(window);importer.SetFileName(str(path));importer.Update()
        renderer=importer.GetRenderer();actors=renderer.GetActors();actors.InitTraversal();result=[];cells=0
        from vtkmodules.vtkCommonCore import vtkIndent
        import xml.etree.ElementTree as ET
        hierarchy=ET.fromstring(importer.GetSceneHierarchy().SerializeToXML(vtkIndent()))
        labels={int(node.attrib['flat_actor_id']):node.attrib.get('label','') for node in hierarchy.iter() if 'flat_actor_id' in node.attrib}
        actor_index=0
        transform=vtkTransform();transform.Translate(*offset)
        for axis,value in reversed(list(enumerate(rotation))):getattr(transform,('RotateX','RotateY','RotateZ')[axis])(value)
        factor={'mm':1,'cm':10,'m':1000}[units];transform.Scale(factor,factor,factor)
        while (actor:=actors.GetNextActor()) is not None:
            node_label=labels.get(actor_index,'');actor_index+=1
            mapper=actor.GetMapper()
            if mapper is None:continue
            mapper.Update();original=mapper.GetInput()
            if original is None:continue
            node=vtkTransform();node.SetMatrix(actor.GetMatrix())
            node_filter=vtkTransformFilter();node_filter.SetInputData(original);node_filter.SetTransform(node);node_filter.Update()
            converted=vtkTransformFilter();converted.SetInputData(node_filter.GetOutput());converted.SetTransform(transform);converted.Update()
            mesh=vtkPolyData();mesh.DeepCopy(converted.GetOutput())
            if not mesh.GetNumberOfPoints():continue
            cells+=mesh.GetNumberOfCells()
            if cells>200000:raise ValueError('Imported model exceeds 200,000 cell budget; simplify it first')
            output=vtkPolyDataMapper();output.SetInputData(mesh);output.SetObjectName(node_label);prop=vtkProperty();prop.DeepCopy(actor.GetProperty())
            for name in ('albedoTex','normalTex','materialTex','emissiveTex','anisotropyTex','coatNormalTex'):
                texture=prop.GetTexture(name)
                image=texture.GetInput() if texture else None
                if image and max(image.GetDimensions()[:2])>1024:
                    from vtkmodules.vtkImagingCore import vtkImageResize
                    dims=image.GetDimensions();factor=1024/max(dims[:2]);resize=vtkImageResize();resize.SetInputData(image);resize.SetResizeMethodToOutputDimensions();resize.SetOutputDimensions(max(1,round(dims[0]*factor)),max(1,round(dims[1]*factor)),1);resize.Update();texture.SetInputData(resize.GetOutput())
            result.append((output,prop))
        window.Finalize()
        importer.SetRenderWindow(None)
        del importer
        import gc
        gc.collect()
    if not result:raise ValueError('Model contains no supported surface geometry')
    return tuple(result)


def load_parts(asset):
    return imported_parts(asset.data_base64,asset.format,asset.units,asset.offset_mm,asset.rotation_degrees)


@lru_cache(maxsize=128)
def grouped_render_parts(encoded,format,units,offset,rotation):
    """Batch identical material surfaces per component; terminal and moving meshes stay separate."""
    from vtkmodules.vtkFiltersCore import vtkAppendPolyData
    from vtkmodules.vtkRenderingCore import vtkPolyDataMapper
    groups={};separate=[]
    for mapper,prop in imported_parts(encoded,format,units,offset,rotation):
        name=mapper.GetObjectName()
        textured=any(prop.GetTexture(n) for n in ('albedoTex','normalTex','materialTex','emissiveTex'))
        if name.startswith('terminal:') or name in ('neutral lever blade','molded lever tip') or textured:
            separate.append((mapper,prop));continue
        mapper=realistic_lod(mapper)
        key=(prop.GetColor(),prop.GetMetallic(),prop.GetRoughness(),prop.GetOpacity(),prop.GetInterpolation(),prop.GetAmbient(),prop.GetDiffuse(),prop.GetSpecular(),prop.GetSpecularPower())
        groups.setdefault(key,[]).append((mapper,prop))
    for i,values in enumerate(groups.values()):
        append=vtkAppendPolyData()
        for mapper,_ in values:append.AddInputData(mapper.GetInput())
        append.Update();mapper=vtkPolyDataMapper();mapper.SetInputData(append.GetOutput());mapper.SetObjectName('material batch '+str(i));separate.append((mapper,values[0][1]))
    return tuple(separate)


@lru_cache(maxsize=1024)
def engineering_mapper(mapper):
    """Coarse body mesh with the exact same local bounds; terminal meshes bypass this."""
    from vtkmodules.vtkFiltersCore import vtkDecimatePro,vtkPolyDataNormals
    from vtkmodules.vtkCommonTransforms import vtkTransform
    from vtkmodules.vtkFiltersGeneral import vtkTransformFilter
    from vtkmodules.vtkRenderingCore import vtkPolyDataMapper
    source=mapper.GetInput()
    if source.GetNumberOfCells()<150:return mapper
    decimate=vtkDecimatePro();decimate.SetInputData(source);decimate.SetTargetReduction(.8);decimate.PreserveTopologyOn();decimate.BoundaryVertexDeletionOff();decimate.Update()
    before=source.GetBounds();after=decimate.GetOutput().GetBounds();scale=[(before[2*i+1]-before[2*i])/(after[2*i+1]-after[2*i]) if after[2*i+1]>after[2*i] else 1 for i in range(3)]
    transform=vtkTransform();transform.Translate(*(before[2*i]-after[2*i]*scale[i] for i in range(3)));transform.Scale(*scale)
    apply=vtkTransformFilter();apply.SetInputConnection(decimate.GetOutputPort());apply.SetTransform(transform)
    normals=vtkPolyDataNormals();normals.SetInputConnection(apply.GetOutputPort());normals.SetFeatureAngle(35);normals.Update();out=vtkPolyDataMapper();out.SetInputData(normals.GetOutput());out.SetObjectName(mapper.GetObjectName());return out


def render_parts(asset,inspection=False,engineering=False):
    parts=load_parts(asset) if inspection or not asset.production_id else grouped_render_parts(asset.data_base64,asset.format,asset.units,asset.offset_mm,asset.rotation_degrees)
    return tuple((engineering_mapper(m) if not m.GetObjectName().startswith('terminal:') else m,p) for m,p in parts) if engineering else parts


@lru_cache(maxsize=1024)
def realistic_lod(mapper):
    """A cached display mesh; the original CAD/export mesh remains available in inspection mode."""
    source=mapper.GetInput()
    if source.GetNumberOfCells()<512:return mapper
    from vtkmodules.vtkFiltersCore import vtkDecimatePro,vtkPolyDataNormals
    from vtkmodules.vtkRenderingCore import vtkPolyDataMapper
    simplify=vtkDecimatePro();simplify.SetInputData(source);simplify.SetTargetReduction(.75);simplify.PreserveTopologyOn();simplify.BoundaryVertexDeletionOff();simplify.SetFeatureAngle(35);simplify.Update()
    normals=vtkPolyDataNormals();normals.SetInputData(simplify.GetOutput());normals.SetFeatureAngle(45);normals.ConsistencyOn();normals.AutoOrientNormalsOn();normals.Update()
    result=vtkPolyDataMapper();result.SetInputData(normals.GetOutput());result.SetObjectName(mapper.GetObjectName());return result

