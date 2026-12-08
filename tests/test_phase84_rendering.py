"""Independent draw batching, transform reuse and electrical/picking invariants."""
import pytest
from PySide6.QtWidgets import QApplication
from diyilc.model import Project,catalog,Terminal,Wire
from diyilc.desktop import Window
from diyilc.model_assets import load_parts,render_parts

def test_material_batches_preserve_meshes_bounds_and_individual_terminals():
    p=Project();d=catalog()['production83.pickup.tv_classic_neck'];part=p.add(d.definition_id,d,0,0);asset=p.visual_model(part)
    full=load_parts(asset);batches=render_parts(asset)
    assert len(batches)<len(full)/2
    expected={m.GetObjectName() for m,_ in full if m.GetObjectName().startswith('terminal:')}
    assert {m.GetObjectName() for m,_ in batches if m.GetObjectName().startswith('terminal:')}==expected
    def bounds(parts):return [f(m.GetBounds()[i] for m,_ in parts) for i,f in enumerate((min,max,min,max,min,max))]
    assert bounds(batches)==pytest.approx(bounds(full),abs=.1)
    assert bounds(render_parts(asset,engineering=True))==pytest.approx(bounds(full),abs=.1)

def test_move_rename_and_wire_update_preserve_unrelated_actors_and_meshes():
    app=QApplication.instance() or QApplication([]);w=Window();w.show();w.modes.setCurrentText('Split View');p=Project();defs=catalog();d=defs['production83.pickup.tv_classic_neck'];a=p.add(d.definition_id,d,0,0);b=p.add(d.definition_id,d,120,0)
    wire=Wire(source=Terminal(component_id=a.id,terminal_id='shield'),destination=Terminal(component_id=b.id,terminal_id='shield'));p.wires[wire.id]=wire;w.replace(p);app.processEvents()
    try:
        before={k:tuple((actor,actor.GetMapper()) for actor,(owner,_) in w.viewport.actors.items() if owner==k) for k in (a.id,b.id,wire.id)}
        a.place(20,30,90);w.refresh()
        for k in (a.id,b.id):assert tuple((actor,actor.GetMapper()) for actor,(owner,_) in w.viewport.actors.items() if owner==k)==before[k]
        for actor,(owner,pin) in w.viewport.terminal_actors.items():
            actual=actor.GetUserMatrix().MultiplyPoint((*actor.GetPosition(),1))[:3];assert actual==pytest.approx(p.endpoint(Terminal(component_id=owner,terminal_id=pin)))
        a.name='metadata only';w.refresh(geometry=False)
        assert tuple((actor,actor.GetMapper()) for actor,(owner,_) in w.viewport.actors.items() if owner==b.id)==before[b.id]
        p.components.pop(a.id);p.wires.clear();w.refresh();assert all(owner!=a.id for owner,_ in w.viewport.actors.values())
    finally:w.clean=w.project.model_dump_json();w.close();app.processEvents()

def test_modified_visual_transform_does_not_inherit_catalog_appearance():
    p=Project();d=catalog()['production83.pickup.tv_classic_neck'];part=p.add(d.definition_id,d,0,0)
    assert p.definition_for(part) is p.definitions[d.definition_id]
    p.model_assets[part.model_asset_ref].offset_mm=(1,0,0)
    assert p.definition_for(part).engineering.properties['visible_appearance'].status=='PROVISIONAL'

def test_large_scene_interaction_restores_idle_meshes_and_keeps_terminal_mappers():
    app=QApplication.instance() or QApplication([]);w=Window();w.show();p=Project();d=catalog()['production84.potentiometer.bourns_pushpull']
    for i in range(100):p.add(d.definition_id,d,(i%10)*40,(i//10)*40)
    w.replace(p);w.modes.setCurrentText('3D Layout');app.processEvents();v=w.viewport
    try:
        originals={a:a.GetMapper() for a in v.actors};v.interaction_detail(True);assert v.interaction_originals
        for a,mapper in originals.items():
            assert a.GetMapper().GetBounds()==pytest.approx(mapper.GetBounds(),abs=.01)
            if a in v.terminal_actors:assert a.GetMapper() is mapper
        v.interaction_detail(False);assert all(a.GetMapper() is m for a,m in originals.items())
        w.set_render_quality(2);v.interaction_detail(True);assert not v.interaction_originals
    finally:w.clean=w.project.model_dump_json();w.close();app.processEvents()
