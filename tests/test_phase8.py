"""Pipeline, electrical integrity, coordinate and manifest tests for original CAD references."""
import json,hashlib
from pathlib import Path
import pytest
from diyilc.production_assets import registry,make_phase8_demo
from diyilc.model import Project,catalog,Terminal,save,load
from diyilc.model_assets import load_parts
from diyilc.electrical import analyze,element_connections
ROOT=Path(__file__).parents[1]


def test_exact_manifest_targets_and_no_recolored_geometry_counts():
    manifest=json.loads((ROOT/'docs/phase8_asset_manifest.json').read_text(encoding='utf-8'))
    assert len(manifest['assets'])==100 and len({r['id'] for r in manifest['assets']})==100
    assert {category:sum(r['category']==category for r in manifest['assets']) for category in ('potentiometer','capacitor','resistor','pickup','switch','jack')}=={'potentiometer':15,'capacitor':20,'resistor':15,'pickup':30,'switch':12,'jack':8}
    assets=registry()['assets'];assert len(assets)==6 and len({a['geometry_hash'] for a in assets})==6
    assert manifest['completed_count']<=6
    for row in manifest['assets']:
        for field in ('geometry_completion','material_completion','terminal_accuracy','dimensional_accuracy','electrical_mapping','source_verification','application_integration','screenshot_approval','performance_testing'):assert field in row

@pytest.mark.parametrize('item',registry()['assets'],ids=lambda a:a['id'])
def test_real_glb_source_assets_units_materials_and_terminals(item,tmp_path):
    path=ROOT/'src/diyilc/assets/production'/item['file'];assert path.is_file()
    assert hashlib.sha256(path.read_bytes()).hexdigest()==item['sha256']
    assert (ROOT/item['source_file']).is_file()
    d=catalog()['production.'+item['id']];p=Project();part=p.add(d.definition_id,d,0,0)
    assert not d.manufacturer_product and p.visual_model(part).production_id==item['id']
    assert set(d.terminals)==set(item['terminals'])
    parts=load_parts(p.visual_model(part));bounds=[mapper.GetBounds() for mapper,_ in parts]
    actual=[fn(b[i] for b in bounds) for i,fn in zip(range(6),(min,max,min,max,min,max))]
    assert actual==pytest.approx(item['source_bounds_mm'],abs=.05)
    assert actual==pytest.approx(item['cad_bounds_mm'],abs=.15)
    assert sum(mapper.GetInput().GetNumberOfCells() for mapper,_ in parts)<200000
    assert all(mapper.GetInput().GetPointData().GetNormals() is not None for mapper,_ in parts)
    assert all(0<=prop.GetMetallic()<=1 and 0<=prop.GetRoughness()<=1 for _,prop in parts)
    terminals=list(d.terminals);before=set(terminals);part.place(30,10,90)
    assert set(p.definition_for(part).terminals)==before
    save(p,tmp_path/'model.diyilc');assert load(tmp_path/'model.diyilc').model_dump()==p.model_dump()


def test_cad_passive_leads_remain_elements_with_independent_bodies():
    p=make_phase8_demo();nets=analyze(p).nets
    for part in p.components.values():
        if not part.passive_leads:continue
        original=p.definition_for(part).dimensions;values=part.properties.copy()
        p.position_body_along_span(part.id,.2)
        assert p.definition_for(part).dimensions==original and part.properties==values
        pins=list(part.passive_leads)
        assert (part.id,pins[1]) not in analyze(p).net_for((part.id,pins[0]))
        assert any(e.source[0]==part.id and e.kind in ('capacitive','resistive') for e in element_connections(p))
    assert analyze(p).nets==nets


def test_production_switch_every_position_preserves_existing_contact_matrix():
    d=catalog()['production.switch.blade5_open'];base=catalog()['switch.blade.5way.strat'];assert d.states==base.states
    p=Project();part=p.add(d.definition_id,d,0,0)
    for position,pairs in enumerate(base.states,1):
        part.properties['position']=position
        for a,b in pairs:assert (part.id,b) in analyze(p).net_for((part.id,a))
    assert len(d.terminals)==8 and set(d.terminals)==set(base.terminals)


def test_storage_policy_uses_staging_and_single_active_path():
    script=(ROOT/'scripts/build_windows.ps1').read_text(encoding='utf-8')
    assert "dist\\DIYILC" in script and 'staging-' in script and 'rollback-' in script
    assert script.index('Invoke-DistributionSmoke $candidateExe')<script.index('Move-Item -LiteralPath $candidate -Destination $activeRoot')
    assert 'dist/phase' not in script
    for path in (ROOT/'scripts').glob('build*windows.ps1'):
        if path.name=='build_windows.ps1':continue
        assert 'build_windows.ps1' in path.read_text(encoding='utf-8')


def test_production_assets_are_deduplicated_in_project_snapshots():
    p=Project();d=catalog()['production.potentiometer.24_split']
    parts=[p.add(d.definition_id,d,i*30,0) for i in range(5)]
    assert len(p.model_assets)==1 and all(part.model_asset is None for part in parts)
    payload=p.model_dump_json();assert payload.count('data_base64')==1
    reopened=Project.model_validate_json(payload)
    assert all(reopened.visual_model(part).sha256==p.visual_model(parts[0]).sha256 for part in reopened.components.values())


def test_cad_node_roles_are_preserved_for_generic_lever_pose():
    p=Project();d=catalog()['production.switch.blade5_open'];part=p.add(d.definition_id,d,0,0)
    labels={mapper.GetObjectName() for mapper,_ in load_parts(p.visual_model(part))}
    assert {'neutral lever blade','molded lever tip'}<=labels


def test_realistic_lod_is_cached_without_altering_source_model_or_node_roles():
    from diyilc.model_assets import realistic_lod
    p=Project();d=catalog()['production.potentiometer.24_split'];part=p.add(d.definition_id,d,0,0)
    parts=load_parts(p.visual_model(part));before=sum(m.GetInput().GetNumberOfCells() for m,_ in parts)
    reduced=[realistic_lod(m) for m,_ in parts]
    assert sum(m.GetInput().GetNumberOfCells() for m in reduced)<before
    assert sum(m.GetInput().GetNumberOfCells() for m,_ in parts)==before
    assert all(realistic_lod(m) is reduced[i] for i,(m,_) in enumerate(parts))
    assert [m.GetObjectName() for m in reduced]==[m.GetObjectName() for m,_ in parts]
