"""Physical cable construction and independent electrical terminations."""
import copy,math
import pytest
from diyilc.model import Project,Terminal,Wire,catalog,save,load
from diyilc.electrical import analyze
from diyilc.wire_library import wire_library,add_assembly,nominal_diameter
from diyilc.cable_ui import preview_project

@pytest.mark.parametrize('key',list(wire_library()))
def test_every_wire_library_preset_has_valid_independent_portable_model(key):
 p=preview_project(wire_library()[key]);p.check_references()
 assert Project.model_validate_json(p.model_dump_json())==p

def fixture_cable(key='four_conductor_pickup'):
 item=wire_library()['cable.physical.generic.'+key];p=preview_project(item);return p,next(iter(p.cables.values()))

@pytest.mark.parametrize('awg,diameter',[(10,2.588),(18,1.024),(22,.644),(26,.405),(36,.127),(40,.0799)])
def test_awg_nominal_standard_spots_and_full_editor_range(awg,diameter):
 assert nominal_diameter(awg)==pytest.approx(diameter,abs=.001)
 assert all(nominal_diameter(n)>nominal_diameter(n+1) for n in range(10,40))

def test_common_cable_route_keeps_all_conductors_and_shield_isolated(tmp_path):
 p,c=fixture_cable();assert len(c.conductors)==5 and len(set(c.conductors))==5
 nets=analyze(p).nets;wire=p.wires[c.conductor_wire_ids[0]]
 assert all(p.endpoint(w.source) in p.wire_path(w) for w in p.wires.values())
 for a in p.wires.values():
  for b in p.wires.values():
   if a is not b:assert (b.source.component_id,b.source.terminal_id) not in analyze(p).net_for((a.source.component_id,a.source.terminal_id))
 c.jacket_end=(50,14,9);wire.destination_breakout_controls=[(55,20,7)];assert (55,20,7) in p.wire_path(wire)
 paths=[p.conductor_bundle_path(c,p.wires[key]) for key in c.conductor_wire_ids]
 assert len({tuple(path) for path in paths})==4
 assert all(math.dist(path[-1],c.jacket_end)<c.jacket_diameter_mm/2 for path in paths)
 p.components[wire.destination.component_id].place(90,25,90)
 assert p.wire_path(wire)[-1]==p.endpoint(wire.destination) and analyze(p).nets==nets
 save(p,tmp_path/'cable.diyilc');assert load(tmp_path/'cable.diyilc')==p
 assert load(tmp_path/'cable.diyilc').cables[c.id].conductors==c.conductors

def test_optional_subshield_never_joins_center_and_route_segments_are_physical_only():
 item=copy.deepcopy(wire_library()['cable.physical.generic.coaxial']);item.cable.subshield_count=1
 p=preview_project(item);c=next(iter(p.cables.values()));assert len(c.conductors)==3
 center=p.wires[c.conductor_wire_ids[0]];sub=p.wires[c.subshield_wire_ids[0]]
 assert (sub.source.component_id,sub.source.terminal_id) not in analyze(p).net_for((center.source.component_id,center.source.terminal_id))
 old=analyze(p).nets;c.controls=[(20,20,20),(40,20,20)];assert analyze(p).nets==old
 center.source_breakout_controls=[(2,8,4)];assert (2,8,4) in p.wire_path(center)

def test_wire_and_cable_body_relative_routes_follow_movement():
 p,c=fixture_cable();reference=next(iter(p.components.values()));c.routing_reference_component=reference.id
 before=p.cable_path(c);reference.position=(10,20,30)
 assert p.cable_path(c)==[tuple(v+d for v,d in zip(point,(10,20,30))) for point in before]
 # A standalone conductor may have several physical segments without new electrical IDs.
 p2=preview_project(wire_library()['wire.generic.pvc.22.solid']);w=next(iter(p2.wires.values()));ref=next(iter(p2.components.values()))
 w.routing_reference_component=ref.id;w.routing_segments=[[(10,2,3)],[(20,5,3),(30,6,3)]]
 ref.position=(5,0,0);assert (15,2,3) in p2.wire_path(w) and len(p2.wires)==1

def test_wire_physical_materials_dimensions_stripes_and_meshes():
 from diyilc.physical_wires import physical_strokes,cable_strokes
 from diyilc.viewport import wire_mappers
 for key,expected in [('wire.generic.cloth.black','cloth'),('wire.generic.silicone.22','silicone'),('wire.generic.bare.tinned_copper.solid','tinned_copper')]:
  p=preview_project(wire_library()[key]);w=next(iter(p.wires.values()))
  meshes=list(physical_strokes(p,w,wire_mappers));assert expected in {m for _,_,m in meshes}
  assert all(mapper.GetInput().GetNumberOfPoints() for _,mapper,_ in meshes)
  if expected=='cloth':assert len(meshes)>len(list(physical_strokes(p,w,wire_mappers,False)))
  if expected=='tinned_copper':assert all(m!='pvc' for _,_,m in meshes)
 p,c=fixture_cable('braided');assert 'braid' in {m for _,_,m in cable_strokes(p,c,wire_mappers)}
 w=next(iter(p.wires.values()));old=analyze(p).nets;w.stripe_type='spiral';w.stripe_color='#ff0000';w.diagram_style='dashed';w.display_thickness_mm=4
 assert analyze(p).nets==old

def test_verified_and_provisional_specs_are_separate():
 b=wire_library()['wire.belden.8524'];assert b.specs[0]['strand_count']==7 and b.specs[0]['minimum_bend_radius_mm']==16
 assert b.specs[0]['insulation_mm']==pytest.approx(1.6256)
 g=wire_library()['wire.gavitt.cloth.black'];assert g.verification=='VERIFIED_SECONDARY_FIELDS' and 'strand_count' not in g.specs[0]
 assert {x.category for x in wire_library().values()}=={'Cloth Push-Back','PVC Hookup','Silicone','Bare Conductors','Braided Shield','Single-Conductor Shielded','Dual-Conductor Shielded','Dual-Conductor Unshielded','Four-Conductor Pickup Cable','Multi-Conductor Cable','Custom Cable'}
