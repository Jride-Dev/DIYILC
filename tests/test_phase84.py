"""Advanced controls: independent circuit expectations and original physical assets."""
import hashlib
from pathlib import Path
import pytest
from diyilc.model import Project,Terminal,catalog,save,load
from diyilc.phase84 import registry,make_demo,blend_transfer
from diyilc.electrical import analyze,element_connections
from diyilc.model_assets import load_parts,render_parts

@pytest.mark.parametrize('row',registry()['assets'],ids=lambda r:r['id'])
def test_original_package_roundtrip_and_all_quality_bounds(row,tmp_path):
    root=Path(__file__).resolve().parents[1];d=catalog()[row['definition_id']];p=Project();part=p.add(d.definition_id,d,10,20)
    assert (root/row['source_file']).stat().st_size>5000
    assert hashlib.sha256((root/'src/diyilc/assets/production'/row['file']).read_bytes()).hexdigest()==row['sha256']
    asset=p.visual_model(part)
    for options in ({},{'inspection':True},{'engineering':True}):
        meshes=render_parts(asset,**options)
        bounds=[f(m.GetBounds()[i] for m,_ in meshes) for i,f in enumerate((min,max,min,max,min,max))]
        assert bounds==pytest.approx(row['cad_bounds_mm'],abs=.1)
        terminals={m.GetObjectName().split(':',1)[1]:m for m,_ in meshes if m.GetObjectName().startswith('terminal:')}
        assert set(terminals)==set(d.terminals)
        for pin,m in terminals.items():assert tuple((m.GetBounds()[2*i]+m.GetBounds()[2*i+1])/2 for i in range(3))==pytest.approx(d.terminals[pin],abs=.05)
    nets=analyze(p).nets;part.place(25,30,90);assert analyze(p).nets==nets
    save(p,tmp_path/'part.diyilc');assert load(tmp_path/'part.diyilc')==p

def test_twelve_distinct_geometries_and_uncounted_no_load_proxy():
    from diyilc.phase82 import registry as r82
    from diyilc.phase83 import registry as r83
    from diyilc.production_assets import registry as old
    assets=registry()['assets'];hashes={r['geometry_hash'] for r in assets}
    assert len(assets)==len(hashes)==12
    assert not hashes & {r['geometry_hash'] for r in old()['assets']+r82()['assets']+r83()['assets']}
    defs=catalog();a=defs['production84.potentiometer.fender_noload'];b=defs['production82.potentiometer.bourns_pdb241_gtr02']
    assert a.visual_asset_id==b.visual_asset_id
    assert a.engineering.properties['visible_appearance'].status=='PROVISIONAL'

@pytest.mark.parametrize('suffix,radius',[('bourns_pushpull',8.5),('cts_pushpush',11.9),('cts_concentric',11.9),('bourns_blend',8.5)])
def test_new_pot_case_ground_is_on_exterior_can_surface(suffix,radius):
    d=catalog()['production84.potentiometer.'+suffix]
    assert d.terminals['case_ground'][1]==pytest.approx(-radius-.15)
    row=next(r for r in registry()['assets'] if r['definition_id']==d.definition_id)
    b=row['part_bounds_mm']['terminal:case_ground']
    assert b[2]<-radius and b[3]==pytest.approx(-radius,abs=.01)

@pytest.mark.parametrize('suffix,poles,positions', [('switch.oak51973','ab',4),('switch.fender_super','abcd',5),('switch.oak51970','abcd',5)])
def test_blades_logical_pole_isolation_without_claiming_factory_orientation(suffix,poles,positions):
    d=catalog()['production84.'+suffix];p=Project();a=p.add(d.definition_id,d,0,0)
    assert d.engineering.properties['contact_matrix'].status=='PROVISIONAL'
    for position in range(1,positions+1):
        a.properties['position']=position;result=analyze(p)
        assert len(result.switch_contacts)==len(poles)
        for pole in poles:
            common=(a.id,f'pole_{pole}_common');assert set(result.net_for(common))=={common,(a.id,f'pole_{pole}_throw_{position}')}

@pytest.mark.parametrize('suffix,expected',[
 ('bourns_pushpull',[[('switch_a_common','switch_a_throw_1'),('switch_b_common','switch_b_throw_1')],[('switch_a_common','switch_a_throw_2'),('switch_b_common','switch_b_throw_2')]]),
 ('cts_pushpush',[[('switch_common','switch_throw_1')],[('switch_common','switch_throw_2')]])])
def test_push_controls_separate_pot_track_from_switch(suffix,expected):
    d=catalog()['production84.potentiometer.'+suffix];p=Project();a=p.add(d.definition_id,d,0,0)
    assert d.states==expected
    for position,pairs in enumerate(expected,1):
        a.properties['position']=position;result=analyze(p)
        assert {(x[1],y[1]) for x,y in result.switch_contacts}==set(pairs)
        assert result.net_for((a.id,'wiper'))==((a.id,'wiper'),)
        assert len([e for e in element_connections(p) if e.kind=='resistive'])==1

@pytest.mark.parametrize('suffix',['cts_concentric','bourns_blend'])
def test_dual_gangs_are_independent(suffix):
    d=catalog()['production84.potentiometer.'+suffix];p=Project();a=p.add(d.definition_id,d,0,0)
    tracks=[e for e in element_connections(p) if e.kind=='resistive']
    assert [(e.source[1],e.destination[1]) for e in tracks]==[('lug_1','lug_3'),('gang_b_lug_1','gang_b_lug_3')]
    assert all(len(net)==1 for net in analyze(p).nets)

def test_documented_mn_curve_and_no_load_stop():
    assert [blend_transfer(x) for x in (0,.25,.5,.75,1)]==[(0,1),(.5,1),(1,1),(1,.5),(1,0)]
    with pytest.raises(ValueError):blend_transfer(1.01)
    d=catalog()['production84.potentiometer.fender_noload'];p=Project();a=p.add(d.definition_id,d,0,0)
    assert len([e for e in element_connections(p) if e.kind=='resistive_wiper'])==1
    a.properties['at_no_load_stop']=True
    assert not any(e.kind=='resistive_wiper' for e in element_connections(p))
    assert len([e for e in element_connections(p) if e.kind=='resistive'])==1

def test_neutrik_documented_normals_and_unbonded_barrel():
    defs=catalog();d=defs['production84.jack.neutrik_nmj6hcd2'];p=Project();a=p.add(d.definition_id,d,0,0)
    assert d.states==[[('tip','tip_normal'),('ring','ring_normal'),('sleeve','sleeve_normal')],[]]
    assert d.terminals=={'tip':(-6.395,-8.115,0),'tip_normal':(-6.395,8.115,0),'ring':(-.045,-8.115,0),'ring_normal':(-.045,8.115,0),'sleeve':(6.305,-8.115,0),'sleeve_normal':(6.305,8.115,0)}
    assert len(analyze(p).switch_contacts)==3;a.properties['position']=2;assert len(analyze(p).nets)==6
    d=defs['production84.jack.switchcraft152b'];p=Project();p.add(d.definition_id,d,0,0);assert len(analyze(p).nets)==3

def test_polarity_fixed_bodies_direct_leads_and_portable_installations(tmp_path):
    p=make_demo();assert len(p.components)==16 and len(p.wires)==2
    assert not analyze(p).invalid_endpoints
    assert not any('body overlap' in warning for warning in p.placement_warnings())
    part=next(a for a in p.components.values() if a.definition_id=='production84.capacitor.nichicon_uvr');d=p.definition_for(part)
    assert set(d.terminals)=={'positive','negative'} and d.properties['capacitance_farads']==220e-6
    assert d.terminals['negative'][0]>0
    r=next(r for r in registry()['assets'] if r['kind']=='electrolytic');assert r['part_bounds_mm']['negative polarity sleeve stripe'][0]>0
    nets=analyze(p).nets;dims=d.dimensions;values=part.properties.copy()
    p.position_body_along_span(part.id,.2);part.position=(*part.position[:2],55)
    assert p.definition_for(part).dimensions==dims and part.properties==values and analyze(p).nets==nets
    save(p,tmp_path/'installation.diyilc');assert load(tmp_path/'installation.diyilc')==p

def test_tv_pairs_only_do_not_invent_physical_row_or_ground_bond():
    d=catalog()['production83.pickup.tv_classic_neck'];e=d.engineering
    assert e.properties['documented_four_conductor_pairs'].value==[['red','white'],['black','green']]
    assert all(c.magnetic_polarity=='unknown' for c in e.pickup.coils)
    assert not e.pickup.internal_connections
