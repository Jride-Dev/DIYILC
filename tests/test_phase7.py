"""Phase 7 mechanics/electrical integrity and genuine VTK model import contracts."""
import base64,json,struct
from pathlib import Path
import pytest
from pydantic import ValidationError
from diyilc.model import Project,catalog,Terminal,save,load
from diyilc.model_assets import ModelAsset,asset_from_file,load_parts
from diyilc.materials import MATERIALS,apply_material
from diyilc.geometry import profile_mapper,detail_solids
from diyilc.viewport import solid,solids,wire_mappers
from diyilc.phase7 import make_phase7_demo
from diyilc.electrical import analyze
from diyilc.wire_geometry import length

FIXTURE=Path(__file__).parent/'fixtures/phase7_authored_body.gltf'

@pytest.mark.parametrize('kind,size',[('resistor_body',(9,4,4)),('rimmed_cylinder',(24,24,10)),('ring',(12,12,1)),('nut_ring',(12,12,2))])
def test_shared_geometry_envelopes_normals_and_budget(kind,size):
    mapper=profile_mapper(kind,size);mesh=mapper.GetInput();bounds=mesh.GetBounds()
    assert [bounds[i*2+1]-bounds[i*2] for i in range(3)]==pytest.approx(size,rel=.14)
    assert mesh.GetPointData().GetNormals() is not None
    assert mesh.GetNumberOfCells()<1000
    assert mapper is profile_mapper(kind,size)

@pytest.mark.parametrize('name',list(MATERIALS))
def test_material_pbr_and_fallback(name):
    actor=solid('box',(0,0,0),(1,1,1));m=apply_material(actor,name)
    assert actor.GetProperty().GetMetallic()==m.metallic
    assert actor.GetProperty().GetRoughness()==m.roughness
    apply_material(actor,name,advanced=False)
    assert actor.GetProperty().GetInterpolationAsString()=='Phong'


def test_actual_gltf_import_units_offset_and_cache(tmp_path):
    asset=asset_from_file(FIXTURE,units='m',offset_mm=(10,20,3));parts=load_parts(asset)
    assert len(parts)==1 and parts[0][0].GetBounds()==pytest.approx((5,15,17,23,3,5))
    assert parts[0][1].GetMetallic()==pytest.approx(.1)
    assert load_parts(asset)[0][0] is parts[0][0]
    p=make_phase7_demo();part=next(c for c in p.components.values() if c.passive_leads);part.model_asset=asset
    before=analyze(p).nets;path=tmp_path/'model.diyilc';save(p,path);reopened=load(path)
    assert reopened.components[part.id].model_asset.sha256==asset.sha256
    assert analyze(reopened).nets==before
    assert reopened.definition_for(reopened.components[part.id]).engineering.properties['visible_appearance'].status=='PROVISIONAL'


def test_glb_binary_chunk_import(tmp_path):
    payload=json.loads(FIXTURE.read_text(encoding='utf-8'));binary=base64.b64decode(payload['buffers'][0].pop('uri').split(',')[1]);document=json.dumps(payload).encode();document+=b' '*((-len(document))%4);binary+=b'\0'*((-len(binary))%4)
    data=struct.pack('<III',0x46546c67,2,12+8+len(document)+8+len(binary))+struct.pack('<II',len(document),0x4e4f534a)+document+struct.pack('<II',len(binary),0x004e4942)+binary
    path=tmp_path/'body.glb';path.write_bytes(data);asset=asset_from_file(path)
    assert load_parts(asset)[0][0].GetBounds()==pytest.approx((-5,5,-3,3,0,2))

@pytest.mark.parametrize('payload',[{'asset':{'version':'1.0'}},{'asset':{'version':'2.0'},'buffers':[{'uri':'outside.bin'}]},{'asset':{'version':'2.0'},'images':[{'uri':'https://example.com/texture.png'}]},{'asset':{'version':'2.0'},'animations':[{}]},[]])
def test_unsupported_model_contract_rejected(payload):
    with pytest.raises(ValidationError):ModelAsset(name='invalid',format='gltf',data_base64=base64.b64encode(json.dumps(payload).encode()).decode())


def test_body_positioning_keeps_dimensions_bends_and_nets():
    p=make_phase7_demo();part=next(c for c in p.components.values() if c.passive_leads)
    original=p.definition_for(part).model_dump();bends=[list(l.controls) for l in part.passive_leads.values()];nets=analyze(p).nets;elevation=part.position[2]
    p.position_body_along_span(part.id,.2)
    assert p.body_span_fraction(part.id)==pytest.approx(.2)
    assert part.position[2]==elevation and [l.controls for l in part.passive_leads.values()]==bends
    assert p.definition_for(part).model_dump()==original and analyze(p).nets==nets
    with pytest.raises(ValueError):p.position_body_along_span(part.id,1.1)


def test_3d_wires_are_continuous_physical_diameter():
    p=make_phase7_demo();wire=next(iter(p.wires.values()));wire.diagram_style='dashed';wire.display_thickness_mm=8;wire.stripped_start_mm=3;wire.stripped_end_mm=3
    from diyilc.physical_wires import physical_strokes
    calls=[]
    def inspect(path,style):calls.append((path,dict(style)));return []
    list(physical_strokes(p,wire,inspect))
    assert len(calls)==3
    assert calls[0][1]['diagram_style']=='solid' and calls[0][1]['insulation_mm']==wire.insulation_mm
    assert calls[0][1]['display_thickness_mm'] is None
    assert sum(length(path) for path,_ in calls)==pytest.approx(length(p.wire_path(wire)))
    assert calls[1][1]['insulation_mm']==wire.conductor_mm


def test_manufacturer_detail_does_not_add_generic_hardware():
    d=catalog()['potentiometer.cts.450gt24k504b4s'];part=Project().add(d.definition_id,d,0,0)
    shapes=list(detail_solids(d,part,solids(d,part)))
    assert not any(kind in ('ring','nut_ring') for kind,*rest in shapes)
    assert d.dimensions==(23.8,23.8,11.3)
    assert list(solids(d,part))[0][2]==(23.8,23.8,11.3)
    assert d.engineering.properties['shaft_diameter_mm'].status=='VERIFIED_MANUFACTURER'
