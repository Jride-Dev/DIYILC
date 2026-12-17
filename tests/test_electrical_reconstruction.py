"""Source-only invariants independent of the VH-ONE worksheet."""
import base64
import pytest
from diyilc.terminal_evidence import LM386, polarity, map_amplifier
from diyilc.visual_review import VisualCandidate as Candidate, VisualSession
from diyilc.net_trace import trace,refine_terminals
from diyilc.source_checks import inspect_page,checked_batch
from diyilc.visual_worker import trace_components


def drawing():
    import cv2
    import numpy as np
    image=np.full((100,160),255,np.uint8)
    cv2.line(image,(10,50),(150,50),0,2)
    cv2.line(image,(80,10),(80,90),0,2)
    return dict(page=0,width=320,height=200,shapes=[],texts=[],
                original_png=base64.b64encode(cv2.imencode(".png",image)[1]).decode())


@pytest.mark.parametrize("end",[(8,0),(-8,0),(0,8),(0,-8),(6,6)])
def test_marks_follow_contact_axis(end):
    pins={"a":(0,0),"b":end}
    assert polarity(pins,[end])=={"a":"negative","b":"positive"}
    assert not polarity(pins,[(end[0]/2,end[1]/2)])
    assert not polarity(pins,[(0,0),end])
    assert not polarity(pins,[])


@pytest.mark.parametrize("kind",["capacitor","polarized_capacitor","resistor","potentiometer","transformer"])
def test_crossing_does_not_replace_body_pins(kind):
    pins={"a":(148,100),"b":(172,100)}
    if kind in ("transformer","potentiometer"):
        pins["tap"]=(160,80)
    part=Candidate(kind=kind,bounds=(148,80,24,40),pins=pins,evidence={"recognition_evidence":{"geometry":{"terminals":list(pins.values())}}})
    assert refine_terminals(drawing(),[part],[])[0].pins==pins


@pytest.mark.parametrize("word",["HH","BYPASS","GND","+9V"])
def test_unanchored_ocr_cannot_join_contacts(word):
    parts=[Candidate(reference=str(i),pins={"a":p},bounds=(-20,-20,1,1))
           for i,p in enumerate(((20,100),(300,100),(160,20),(160,180)))]
    words=[dict(text=word,position=p,bounds=(*p,8,8)) for p in [(20,100),(300,100)]]
    result,stats=trace(drawing(),parts,words,"other",False,False)
    assert not stats["label_assignments"] and not any(c.net_name for c in result)
    assert stats["pixel_to_source"]==[2,2]
    assert not any(c.state=="CONFIRMED" for c in result)


def test_partial_lm386_keeps_unseen_pins_out_of_connectivity():
    c=Candidate(reference="U6",kind="ic",value="LM386",pins={"5":(6,7)},functions={"5":"unknown"})
    map_amplifier(c,{},None,1,1)
    assert c.functions=={"5":"output"} and not c.package_choice
    assert c.evidence["expected_source_functions"]==LM386 and len(LM386)==8
    assert c.pins=={"5":(6,7)}


def test_review_does_not_resurrect_rejections_or_accept_missing_values():
    c=Candidate(kind="capacitor",reference="C8",state="REJECTED",pins={"x":(1,2)})
    assert not trace_components([c],[])
    s=VisualSession(candidates={c.id:c})
    s.merge_recognition([c.model_copy(update={"state":"PROPOSED"})],0)
    restored=VisualSession.model_validate_json(s.model_dump_json())
    assert restored.candidates[c.id].state=="REJECTED"
    assert not checked_batch(restored,0)
    c.state="PROPOSED"
    assert inspect_page(VisualSession(candidates={c.id:c}),0)[2][c.id]


def test_short_and_grounded_positive_are_flagged():
    c=Candidate(kind="polarized_capacitor",reference="C3",value="10uF",
                pins={"a":(1,2),"b":(2,2)},functions={"a":"positive","b":"negative"})
    group=Candidate(category="text",domain="signal_ground",net_name="GND",
                    evidence={"record_type":"net_group","terminals":[[c.id,"a"],[c.id,"b"]],"members":[]})
    session=VisualSession(candidates={x.id:x for x in (c,group)})
    issues=inspect_page(session,0)[2][c.id]
    assert len(issues)>=2 and not checked_batch(session,0)
    assert session.candidates[c.id].functions["a"]=="positive"


def test_numbered_stubs_require_repeated_ownership():
    parts=[Candidate(reference=str(i),pins={"1":p},bounds=(-20,-20,1,1))
           for i,p in enumerate(((20,100),(300,100)))]
    words=[dict(text="GND",position=(x,120),bounds=(x-6,108,20,16)) for x in (20,300)]
    for count in (1,2):
        result,stats=trace(drawing(),parts,words[:count],"port",False,False)
        assert len(stats["label_assignments"])==(2 if count==2 else 0)
        assert all(c.state!="CONFIRMED" for c in result)


def test_open_series_rc_and_untraced_speaker_need_review():
    r=Candidate(reference="R2",kind="resistor",value="10R",pins={"a":(0,0),"b":(1,1)})
    c=Candidate(reference="C1",kind="capacitor",value="47n",pins={"a":(4,4),"b":(5,5)})
    j=Candidate(reference="J2",kind="pin_header",evidence={"port_caption":{"text":"8 ohm speaker"}})
    n=Candidate(category="text",evidence={"record_type":"net_group","terminals":[[r.id,"b"],[c.id,"a"]],"members":[]})
    issues=inspect_page(VisualSession(candidates={x.id:x for x in (r,c,j,n)}),0)[2]
    assert "series resistor" in " ".join(issues[r.id])
    assert "speaker lead" in " ".join(issues[j.id])
