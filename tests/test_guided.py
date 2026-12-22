"""Guided decisions use the same source session, footprints and readiness gates."""
import base64
from pathlib import Path
import pytest
from diyilc import guided as g,board,readiness as rd
from diyilc.model import save,load
from diyilc.visual_review import VisualSession,VisualCandidate,reconstruct
from diyilc.schematic_import import source_reference,read_source


@pytest.fixture
def dot(tmp_path):
    v=VisualSession(provisional=True)
    center=(100,100)
    ends=[(50,100),(150,100),(100,160)]
    segments=[[list(center),list(end)] for end in ends]
    attachments=[]
    for i,pt in enumerate(ends):
        c=VisualCandidate(category="component",reference=f"J{i+1}",kind="pin_header",pins={"1":pt},
                          functions={"1":"passive"},state="CONFIRMED")
        v.candidates[c.id]=c
        attachments.append(dict(component=c.id,pin="1",source_anchor=list(pt)))
    ids=list(v.candidates)
    for i in (0,1):
        c=VisualCandidate(category="path",state="CONFIRMED",endpoints=[(ids[i],"1"),(ids[i+1],"1")],
            points=[ends[i],center,ends[i+1]],evidence=dict(attachments=attachments,source_segments=segments))
        v.candidates[c.id]=c
    c=VisualCandidate(category="junction",points=[center],state="UNRESOLVED",
          evidence=dict(incident_source_segments=segments,classification="LIKELY CONNECTED",
                        core_radius_pixels=5,line_thickness_pixels=2))
    v.candidates[c.id]=c
    ir=reconstruct(source_reference("test.png",b"test","png","manual_assisted"),v)
    p=board.build(ir,{r:"post" for r in ir.components})
    reference=tmp_path/"reference.json"
    reference.write_text('{"nets":[["J1:1","J2:1","J3:1"]]}')
    rd.record(p,"@reference",rd.read_reference(p,reference))
    return p,c.id


def test_covered_dot_keeps_all_contacts_and_can_reopen(dot,tmp_path):
    p,k=dot
    result=g.auto_review(p)
    assert len(rd.pending(p.imported_schematic.ir.visual_review))==1
    v=result.imported_schematic.ir.visual_review
    assert not rd.pending(v)
    assert v.candidates[k].evidence["guided_review"]["automatic"]
    assert v.candidates[k].decision=="covered"
    assert result.wires==p.wires and result.components==p.components
    assert any(row.status=="Automatically covered" for row in rd.inspect(result))
    result.assembly.board.review_position="0/"+k
    dest=tmp_path/"board.diyilc"
    save(result,dest)
    reopened=load(dest)
    assert reopened==result and not g.stale(reopened)
    changed=g.answer(reopened,[k],"Not sure")
    assert len(rd.pending(changed.imported_schematic.ir.visual_review))==1
    assert g.auto_review(changed) is changed
    assert not changed.assembly.instructions


@pytest.mark.parametrize("fault",["unlabeled","crossing","weak","gap","conflict","unknown","prior","another_page"])
def test_never_confirm_from_partition_alone(dot,fault):
    p,k=dot
    v=p.imported_schematic.ir.visual_review
    c=v.candidates[k]
    if fault=="unlabeled":p.assembly.board.reference={}
    if fault=="crossing":c.category="crossing"
    if fault=="weak":c.evidence["core_radius_pixels"]=2.5
    if fault=="gap":c.evidence["incident_source_segments"]=[[(101,99),(60,98)]]
    if fault=="conflict":c.evidence["conflicts"]=["disagreement"]
    if fault=="unknown":c.evidence["classification"]="UNRESOLVED"
    if fault=="prior":c.corrections.append("User requested review")
    if fault=="another_page":c.page=1
    assert g.auto_review(p) is p


def test_reference_withdrawal_reopens(dot):
    p,k=dot
    result=g.auto_review(p)
    result.assembly.board.reference={}
    assert [c.id for c in g.stale(result)]==[k]
    assert any(x.candidate==k and x.severity==rd.BLOCK for x in rd.inspect(result))
    assert rd.pending(g.auto_review(result).imported_schematic.ir.visual_review)


def test_symbol_group_requires_same_page_tip_and_symbol():
    v=VisualSession(pages={0:{"auto_trace":{"label_assignments":[
        {"domain":"power","component":"a","pin":"1","evidence":{"symbol_bounds":[10,10,12,12]}}]}}})
    for kind,point in (("junction",(16,12)),("path",(16,12)),("path",(16,12)),("path",(18,14))):
        c=VisualCandidate(category=kind,points=[point,(17,18)],state="UNRESOLVED",
            evidence={"classification":"LIKELY UNCONNECTED","fragment":True})
        v.candidates[c.id]=c
    assert sorted(len(group) for group in g.source_sets(v))==[1,3]
    c=list(v.candidates.values())[1]
    c.evidence["attached_terminals"]=[["a","1"]]
    assert sorted(len(group) for group in g.source_sets(v))==[1,1,2]


@pytest.fixture
def audio():
    ir=read_source(Path(board.__file__).parent/"assets/schematics/board_audio.xml")
    return board.build(ir,{r:board.options(c)[0] for r,c in ir.components.items()})


def test_footprint_is_not_a_rating(audio):
    assert ("R1","R2") in g.part_groups(audio)
    assert not g.identical_parts(audio,"R1")
    assert not g.identical_parts(audio,"C2")
    candidate=g.choose(audio,["C1","C2"],"ceramic")
    assert candidate.wires==audio.wires
    assert candidate.assembly.board.packages["C2"]=="ceramic"
    assert candidate.assembly.board.packages["C3"]=="film"
    assert not candidate.assembly.board.reviews
    with pytest.raises(ValueError):g.choose(audio,["C1","R2"],"ceramic")
    with pytest.raises(ValueError):g.choose(audio,["U1"],"LM386N-4")
    assert not audio.assembly.instructions


def test_evidence_compatibility_and_invalidation(audio,tmp_path):
    entry=rd.evidence(audio,"C1","Test specimen",16,5)
    entry.manufacturer="Fixture"
    entry.part_number="Test 1"
    entry.datasheet="example drawing"
    entry.mounting="through hole"
    entry.package="film"
    entry.dimensions=(8,4,7)
    with pytest.raises(ValueError):g.assign(audio,"C1",entry,["C2"])
    p=g.assign(audio,"C1",entry)
    p.assembly.board.review_part="C1"
    p.assembly.board.review_position="1/C1"
    path=tmp_path/"progress.diyilc"
    save(p,path)
    after=load(path)
    assert after==p and rd.valid_review(after,"C1")
    assert not rd.valid_review(g.choose(after,["C1"],"ceramic"),"C1")
    assert not after.assembly.instructions


def test_crossings_are_navigation_only(audio):
    before=audio.model_dump()
    locations=g.crossings(audio)
    assert locations and all(a!=b and z!=u for _,a,b,z,u in locations)
    assert audio.model_dump()==before
    assert board.validate(audio)


def test_native_crop_and_zoom(dot):
    from PySide6.QtCore import QBuffer,QIODevice,Qt,QPoint
    from PySide6.QtGui import QImage
    from PySide6.QtWidgets import QApplication
    from PySide6.QtTest import QTest
    from diyilc.guided_ui import Crop
    app=QApplication.instance() or QApplication([])
    img=QImage(200,200,QImage.Format.Format_RGB32)
    img.fill(Qt.GlobalColor.white)
    buf=QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    img.save(buf,"PNG")
    p,key=dot
    view=Crop()
    view.resize(440,360)
    view.show()
    try:
        app.processEvents()
        view.show_mark({"original_png":base64.b64encode(buf.data()),"width":200,"height":200},
                       [p.imported_schematic.ir.visual_review.candidates[key]])
        assert len(view.scene().items())==5
        assert view.region.contains(100,100)
        assert view.transform().m11()>1
        QTest.mousePress(view.viewport(),Qt.MouseButton.LeftButton,pos=QPoint(140,140))
        QTest.mouseMove(view.viewport(),QPoint(180,170))
        QTest.mouseRelease(view.viewport(),Qt.MouseButton.LeftButton,pos=QPoint(180,170))
        assert not view.grab().isNull()
    finally:view.close()
