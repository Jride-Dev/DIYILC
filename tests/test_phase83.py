"""Distinct construction, documented variant differences and independent circuits."""
import hashlib,json
from pathlib import Path
import pytest
from diyilc.model import catalog,Project,Terminal,Wire,save,load
from diyilc.phase83 import registry,make_demo
from diyilc.phase83_specs import recipes
from diyilc.electrical import analyze
from diyilc.model_assets import load_parts

@pytest.mark.parametrize('recipe',recipes(),ids=lambda r:r['id'])
def test_detailed_asset_contract(recipe,tmp_path):
    r=next(a for a in registry()['assets'] if a['id']==recipe['id']);root=Path(__file__).resolve().parents[1]
    assert (root/r['source_file']).stat().st_size>5000
    raw=(root/'src/diyilc/assets/production'/r['file']).read_bytes();assert hashlib.sha256(raw).hexdigest()==r['sha256']
    assert r['triangles']<150000 and r['bytes']<6_000_000
    d=catalog()[r['definition_id']];p=Project();part=p.add(d.definition_id,d,10,20);asset=p.visual_model(part);maps=load_parts(asset)
    bounds=[mapper.GetBounds() for mapper,_ in maps]
    actual=[f(b[i] for b in bounds) for i,f in enumerate((min,max,min,max,min,max))]
    assert max(abs(a-b) for a,b in zip(actual,r['cad_bounds_mm']))<.1
    assert {m.GetObjectName().split(':',1)[1] for m,_ in maps if m.GetObjectName().startswith('terminal:')}==set(d.terminals)
    for m,_ in maps:
        if m.GetObjectName().startswith('terminal:'):
            pin=m.GetObjectName().split(':',1)[1];b=m.GetBounds();center=tuple((b[2*i]+b[2*i+1])/2 for i in range(3));assert center==pytest.approx(d.terminals[pin],abs=.05)
    if r['coil_count']:
        pickup=d.engineering.pickup;assert len(pickup.coils)==r['coil_count']
        assert len({c.id for c in pickup.coils})==r['coil_count']
        assert all(c.magnetic_polarity=='unknown' for c in pickup.coils)
    assert d.engineering.properties['terminal_positions_mm'].status=='PROVISIONAL'
    before=set(d.terminals);part.place(40,60,90);save(p,tmp_path/'part.diyilc');q=load(tmp_path/'part.diyilc');assert q==p and set(q.definition_for(part).terminals)==before

def test_sixteen_original_geometries_and_variant_differences():
    from diyilc.phase82 import registry as previous
    from diyilc.production_assets import registry as original
    assets=registry()['assets'];assert len(assets)==16
    hashes={r['geometry_hash'] for r in assets};assert len(hashes)==16
    assert not hashes & {r['geometry_hash'] for r in previous()['assets']+original()['assets']}
    by={r['kind']:r for r in assets};assert any('tapered dogear mounting wing' in n for n in by['dogear']['part_bounds_mm'])
    assert not any('dogear' in n for n in by['soapbar']['part_bounds_mm'])
    tv=[r for r in assets if r['kind']=='filtertron'];assert tv[0]['body_dimensions_mm'][2]==15.875 and tv[1]['body_dimensions_mm'][2]==19.05
    assert tv[0]['pitch']==9.652 and tv[1]['pitch']==pytest.approx(10.3124)
    jazz=[r for r in assets if r['kind']=='jazz'];assert jazz[0]['body_dimensions_mm'][0]==91.44 and jazz[1]['body_dimensions_mm'][0]==pytest.approx(94.107)
    assert jazz[0]['mounts']!=jazz[1]['mounts']
    assert sum('continuous steel rail' in n for n in by['rails']['part_bounds_mm'])==2
    assert sum('separate split half cover' in n for n in by['precision']['part_bounds_mm'])==2
    assert not any('pole screw' in n for n in by['mini']['part_bounds_mm'])

def test_manufacturer_circuit_mapping_and_no_implicit_ground_bonds():
    defs=catalog()
    for suffix in ('dm_dp122','dm_dp415'):
        d=defs['production83.pickup.'+suffix];p=d.engineering.pickup
        assert len(d.terminals)==4 and 'shield' not in d.terminals
        assert [(c.terminal_id,c.color_name) for c in p.conductors]==[('coil_a_start','red'),('coil_a_finish','black'),('coil_b_start','green'),('coil_b_finish','white')]
    stack=defs['production83.pickup.dm_dp415'].engineering.pickup;assert stack.construction=='stacked_hum_canceling' and len(stack.coils)==2
    for suffix,ground in [('fender_pv65_jaguar_n','claw_ground'),('fender_pv64_tele_neck','cover_ground'),('fender_pv64_tele_bridge','baseplate_ground')]:
        d=defs['production83.pickup.'+suffix];p=Project();a=p.add(d.definition_id,d,0,0)
        assert ground in d.terminals and not d.engineering.pickup.internal_connections
        assert analyze(p).nets # Logical graph exists independent of contact in the renderer.
        other=p.add(d.definition_id,d,0,0);assert len(analyze(p).nets)==2*len(analyze(Project.model_validate({**p.model_dump(),'components':{a.id:a.model_dump()}})).nets)

def test_switch_contact_matrix_and_wire_movement(tmp_path):
    d=catalog()['production83.switch.switchcraft12010x'];assert d.states==[[('output','neck')],[('output','neck'),('output','bridge')],[('output','bridge')]]
    p=Project();a=p.add(d.definition_id,d,0,0);b=p.add(d.definition_id,d,100,0)
    w=Wire(source=Terminal(component_id=a.id,terminal_id='output'),destination=Terminal(component_id=b.id,terminal_id='frame_ground'));p.wires[w.id]=w
    nets=analyze(p).nets;a.place(30,20,90);assert analyze(p).nets==nets
    save(p,tmp_path/'switch.diyilc');assert load(tmp_path/'switch.diyilc')==p

def test_realistic_installations_have_independent_cable_members(tmp_path):
    p=make_demo();assert len(p.components)==28 and len(p.cables)==2
    assert any(c.name.startswith('P90') for c in p.cables.values())
    for cable in p.cables.values():assert len(set(cable.conductors.values()))==len(cable.conductors)
    nets=analyze(p).nets
    for a in p.components.values():a.place(a.position[0]+3,a.position[1]+4,90)
    assert analyze(p).nets==nets
    save(p,tmp_path/'installation.diyilc');assert load(tmp_path/'installation.diyilc')==p

def test_export_preserves_sharp_cover_normals():
    import importlib.util
    path=Path(__file__).resolve().parents[1]/'scripts/modeling/export_glb.py';spec=importlib.util.spec_from_file_location('phase83_export_check',path);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    # Adjacent perpendicular faces must not turn a flat cover into a shaded ramp.
    vertices=[(0,0,0),(1,0,0),(1,1,0),(0,1,0),(0,0,1),(1,0,1)]
    points,faces,normals=module.crease_normals(vertices,[(0,1,2),(0,2,3),(0,4,5),(0,5,1)])
    assert len(points)>len(vertices)
    assert all(sorted(abs(v) for v in n)==pytest.approx([0,0,1]) for n in normals)

