"""Detailed CAD batches preserve independently sourced electrical behavior and portable anchors."""
import json,hashlib
from pathlib import Path
import pytest
from diyilc.phase82 import registry,make_demo
from diyilc.model import Project,catalog,Terminal,save,load
from diyilc.production_assets import model_binding
from diyilc.model_assets import load_parts,decode_asset
from diyilc.component_markings import marking_lines,capacitor_code
from diyilc.electrical import analyze
ROOT=Path(__file__).parents[1]

@pytest.mark.parametrize('item',registry()['assets'],ids=lambda r:r['id'])
def test_every_phase82_original_glb_scale_terminal_mesh_and_function(item,tmp_path):
 d=catalog()['production82.'+item['id']];base=catalog()[item['base']];p=Project();part=p.add(d.definition_id,d,0,0);asset=p.visual_model(part)
 path=ROOT/'src/diyilc/assets/production'/item['file'];assert hashlib.sha256(path.read_bytes()).hexdigest()==item['sha256']
 assert (ROOT/item['source_file']).is_file() and (ROOT/'src/diyilc/assets/production'/item['thumbnail']).is_file()
 meshes=load_parts(asset);labels={m.GetObjectName() for m,_ in meshes};assert {'terminal:'+pin for pin in d.terminals}<=labels
 bounds=[m.GetBounds() for m,_ in meshes];actual=[f(b[i] for b in bounds) for i,f in zip(range(6),(min,max,min,max,min,max))]
 assert actual==pytest.approx(item['cad_bounds_mm'],abs=.1)
 assert sum(m.GetInput().GetNumberOfCells() for m,_ in meshes)<200000
 assert all(m.GetInput().GetPointData().GetNormals() is not None for m,_ in meshes)
 assert set(d.terminals)==set(base.terminals) and d.states==base.states
 if base.engineering and base.engineering.pickup:
  assert d.engineering.pickup.coils==base.engineering.pickup.coils
  assert d.engineering.pickup.conductors==base.engineering.pickup.conductors
  assert d.engineering.pickup.internal_connections==base.engineering.pickup.internal_connections
 part.place(10,20,90);save(p,tmp_path/'detailed.diyilc');assert load(tmp_path/'detailed.diyilc')==p

def test_twelve_real_geometry_hashes_and_no_original_reference_replacements():
 from diyilc.production_assets import registry as old_registry
 items=registry()['assets'];assert len(items)==12 and len({a['geometry_hash'] for a in items})==12
 assert len([d for k,d in catalog().items() if k.startswith('production82.') and d.manufacturer_product])==7
 assert len(old_registry()['assets'])==6
 assert not ({a['geometry_hash'] for a in items}&{a['geometry_hash'] for a in old_registry()['assets']})
 # Distinct constructions, not one scaled full-size pot or one reused pickup mesh.
 alpha=next(a for a in items if 'alpha16' in a['id']);bourns=next(a for a in items if 'bourns' in a['id'])
 assert set(alpha['part_bounds_mm'])!=set(bourns['part_bounds_mm'])
 for key in ('pickup.x2n_dp102','pickup.sh4_jb'):
  item=next(a for a in items if a['id']==key);a=item['part_bounds_mm']['bobbin upper flange 0'];b=item['part_bounds_mm']['bobbin upper flange 1'];assert a[3]<b[2]
  names=[m.GetObjectName() for m,_ in load_parts(model_binding(key))]
  if 'x2n' in key:assert len([n for n in names if n.startswith('continuous wide blade')])==2 and not any('adjustable slotted screw' in n for n in names)
  else:assert len([n for n in names if n.startswith('adjustable slotted screw')])==6 and len([n for n in names if n.startswith('flush cylindrical slug')])==6

def test_srgb_material_factors_and_markings_match_instance_values():
 from diyilc.materials import linear_color
 assert linear_color('#808080')==pytest.approx((.21586,)*3,abs=1e-5)
 asset=model_binding('pickup.x2n_dp102');payload=decode_asset(asset.data_base64,'glb')
 black=next(m for m in payload['materials'] if m['name']=='bobbin_black')['pbrMetallicRoughness']
 assert max(black['baseColorFactor'][:3])<.02 and black['metallicFactor']==0
 assert capacitor_code(22e-9,10)=='223K'
 d=catalog()['production82.capacitor.cde225p_223_400'];p=Project();part=p.add(d.definition_id,d,0,0)
 assert marking_lines(d,part)[1]==['CDE225P400V','223K']
 part.properties['capacitance_farads']=47e-9
 assert marking_lines(d,part)[1]==['INSTANCE400V','473K']
 for key in ('capacitor.disc75','capacitor.vintage_paper_tubular'):
  d=catalog()['production82.'+key];part=p.add(d.definition_id,d,0,0)
  assert not any(maker in ' '.join(marking_lines(d,part)[1]) for maker in ('CDE','SPRAGUE','VISHAY'))

def test_three_installed_passives_keep_dimensions_and_electrical_graph(tmp_path):
 p=make_demo();nets=analyze(p).nets;parts=[c for c in p.components.values() if c.passive_leads];assert len(parts)==3
 for part in parts:
  dims=p.definition_for(part).dimensions;values=part.properties.copy();terminals=[lead.attachment.model_copy() for lead in part.passive_leads.values()]
  p.position_body_along_span(part.id,.2);part.position=(*part.position[:2],45)
  for pin in part.passive_leads:part.passive_leads[pin].controls=[(40,40,50)]
  assert p.definition_for(part).dimensions==dims and part.properties==values
  assert [lead.attachment for lead in part.passive_leads.values()]==terminals
 assert analyze(p).nets==nets
 save(p,tmp_path/'installations.diyilc');assert load(tmp_path/'installations.diyilc')==p

def test_drawing_variant_choices_are_explicit_and_not_combined():
 from diyilc.phase82_specs import recipes
 r={a['id']:a for a in recipes()}
 b=r['potentiometer.bourns_pdb241_gtr02'];assert b['shaft']=='plain' and b['shaft_diameter']==6.35 and b['bushing']==9.5
 assert catalog()['production82.'+b['id']].physical_package.mechanical['shaft_type']=='solid'
 c=r['potentiometer.cts_450g_split'];assert c['shaft']=='split' and c['shaft_diameter']==6 and c['shaft_total']==12.7
 assert not r['potentiometer.alpha16_style'].get('manufacturer')
 assert not r['jack.switchcraft11_style'].get('manufacturer')
 assert r['resistor.mrs25']['verified_dimensions']['body_length_max_mm']==6.5
