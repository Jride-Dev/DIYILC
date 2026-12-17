"""Hand-authored circuits. Expected terminal pairs never come from the recognizer."""
from pathlib import Path
import pytest
from diyilc.compensation import inspect, impedance, reflected_load
from diyilc.compensation_ui import technical, routes
from diyilc.electrical import analyze
from diyilc.model import save,load
from diyilc.schematic_import import read_source,source_reference
from diyilc.schematic_layout import generate_project
from diyilc.visual_review import VisualCandidate,VisualSession,reconstruct

EXAMPLE = Path(__file__).parents[1]/'src/diyilc/assets/schematics/rc-output.xml'


def circuit(tmp_path,pair=('A','B'),intent='',extra='',params='',cap='C',target='Output_Transformer'):
    roles = {'A':'PRI1','B':'PRI2','M':'CT','S':'8ohm','G':'COM','X':'unknown'}
    path = tmp_path/'stage.xml'
    pins = ''.join(f'<pin num="{k}" name="{v}"/>' for k,v in roles.items())
    path.write_text(f"""<export>
    <components>
      <comp ref="R7"><libsource lib="Device" part="R"/><value>2k2</value>
        <fields><field name="Function">{intent}</field><field name="Power">1W</field>
        <field name="Dissipation">2W</field><field name="Stress source">Fixture A</field></fields></comp>
      <comp ref="C8"><libsource lib="Device" part="{cap}"/><value>22nF</value>
        <fields><field name="Voltage">50V</field><field name="Peak voltage">200V</field></fields></comp>
      <comp ref="Z"><libsource lib="Device" part="{target}"/><value>Test</value><fields>{params}</fields></comp>
    </components>
    <libparts>
      <libpart lib="Device" part="R"><pins><pin num="1"/><pin num="2"/></pins></libpart>
      <libpart lib="Device" part="{cap}"><pins><pin num="1"/><pin num="2"/></pins></libpart>
      <libpart lib="Device" part="{target}"><pins>{pins}</pins></libpart>
    </libparts>
    <nets>
      <net code="1" name="left"><node ref="R7" pin="1"/><node ref="Z" pin="{pair[0]}"/></net>
      <net code="2" name="right"><node ref="Z" pin="{pair[1]}"/><node ref="C8" pin="2"/></net>
      <net code="3" name="mid"><node ref="R7" pin="2"/><node ref="C8" pin="1"/>{extra}</net>
    </nets></export>""",encoding='utf-8')
    return generate_project(read_source(path),acknowledged=True)


@pytest.mark.parametrize('pair,tag,location,purpose',[
    ('AB','Snubber','primary','Primary RC snubber'),
    ('BA','Conjunctive filter','primary','Conjunctive filter'),
    ('AB','','primary','Primary damping or corrective filter • intent unresolved'),
    ('AB','Zobel','primary','Primary damping or corrective filter • intent unresolved'),
    ('AM','Conjunctive filter','partial primary','Purpose unresolved'),
    ('SG','Zobel','secondary','Secondary Zobel candidate'),
    ('GS','','secondary','Secondary RC • intent unresolved'),
    ('GS','Snubber','secondary','Purpose unresolved'),
    ('AS','Zobel','unresolved winding','Purpose unresolved'),
    ('XG','Zobel','unresolved winding','Purpose unresolved')])
def test_location(tmp_path,pair,tag,location,purpose):
    p = circuit(tmp_path,pair,tag)
    before = p.model_dump_json()
    group, = inspect(p).groups
    assert group.location == 'Z '+location and group.purpose == purpose
    assert group.refs == ('R7','C8') and group.values == pytest.approx((2200,22e-9))
    assert group.ids == tuple(p.imported_schematic.component_ids[k] for k in group.refs)
    assert p.model_dump_json() == before and not p.assembly
    graph = analyze(p)
    tid = p.imported_schematic.component_ids['Z']
    assert len({graph.net_for((tid,t)) for t in 'ABMSGX'}) == 6
    path = tmp_path/'group.diyilc'
    save(p,path)
    restored = load(path)
    assert inspect(restored).groups[0].purpose == purpose
    assert set(inspect(restored).groups[0].wires) == set(group.wires)


def test_ratings_and_polarity(tmp_path):
    g, = inspect(circuit(tmp_path,cap='C_Polarized')).groups
    assert sum('exceeds' in s for s in g.checks)==2
    assert any('Polarized' in s for s in g.checks)
    assert any('independent' in s for s in g.checks)


def test_not_series_or_not_output(tmp_path):
    assert not inspect(circuit(tmp_path,extra='<node ref="Z" pin="M"/>')).groups
    g, = inspect(circuit(tmp_path,target='Conn_01x06',intent='Zobel')).groups
    assert g.purpose=='Purpose unresolved'
    p = circuit(tmp_path)
    p.wires.pop(next(k for k,w in p.wires.items() if w.label=='mid'))
    assert not inspect(p).groups


def test_tap_specific_evidence_only(tmp_path):
    params = '<field name="Expected RC pins">S,G</field>'
    assert not inspect(circuit(tmp_path,params=params)).questions
    params += '<field name="Design reference">Test drawing rev B</field>'
    p = circuit(tmp_path,params=params)
    before = p.model_dump_json()
    assert 'rev B' in inspect(p).questions[0]
    assert before == p.model_dump_json()
    assert not inspect(circuit(tmp_path,pair='GS',params=params)).questions


def test_example_feedback_load_and_edit():
    p = generate_project(read_source(EXAMPLE),acknowledged=True)
    g, = inspect(p).groups
    assert g.location=='T1 secondary' and len(g.wires)==5
    info = technical(p,g,1000)
    assert 'NFB' in info and 'feedback label' in info and 'SPK_RETURN (signal)' in info
    assert '4375+1250j' in info and '4375+1250j' not in technical(p,g,2000)
    assert 'chassis_ground' not in info
    part = p.components[g.ids[0]]
    part.place(20,30,90)
    assert str(part.position) in routes(p,g)
    for k in g.wires:
        assert str(p.wire_path(p.wires[k])) in routes(p,g)
    part.properties['resistance_ohms'] = 19
    edited, = inspect(p).groups
    assert edited.values[0]==19 and edited.status.startswith('Provisional')
    assert edited.purpose=='Purpose unresolved'


def test_branch_only():
    assert impedance(10,1e-6,1000)==pytest.approx(10-159.15494309j)
    assert impedance(10,1e-6,10000)==pytest.approx(10-15.915494309j)
    assert reflected_load(10,8+4j)==800+400j
    for value in (0,-1,float('nan'),float('inf')):
        with pytest.raises(ValueError): impedance(10,1e-6,value)
        with pytest.raises(ValueError): reflected_load(value,8)


def test_flat_speaker_schematic(tmp_path):
    file = tmp_path/'speaker.kicad_sch'
    def symbol(kind,length):
        return f'(symbol "Device:{kind}" (pin passive line (at 0 0 0) (name "~")(number "1")) (pin passive line (at {length} 0 0) (name "~")(number "2")))'
    def instance(ref,kind,value,x,y):
        return f'(symbol (lib_id "Device:{kind}")(at {x} {y} 0)(unit 1)(property "Reference" "{ref}")(property "Value" "{value}"))'
    file.write_text(f"""(kicad_sch (lib_symbols {symbol('R',10)} {symbol('C',10)} {symbol('Speaker',20)})
    {instance('Ra','R','15R',0,0)} {instance('Ca','C','1u',10,0)} {instance('LS','Speaker','driver',0,20)}
    (wire (pts (xy 0 0)(xy 0 20))) (wire (pts (xy 20 0)(xy 20 20))))""")
    g, = inspect(generate_project(read_source(file),acknowledged=True)).groups
    assert g.purpose == 'Loudspeaker impedance compensation'


@pytest.mark.parametrize('suffix',['pdf','png'])
def test_visual_confirmation(suffix,tmp_path):
    # Draw an independent two-branch document, then supply explicit human review records.
    from reportlab.pdfgen.canvas import Canvas
    import cv2
    import numpy as np
    path = tmp_path/('annotation.'+suffix)
    segments = [(20,40,60,40),(120,40,180,40),(220,40,270,40),(270,40,270,120),
                (270,120,180,120),(120,120,20,120),(20,120,20,40)]
    boxes = {'R':(60,30,60,20),'C':(180,30,40,20),'L':(120,110,60,20)}
    if suffix=='pdf':
        canvas = Canvas(str(path),pagesize=(300,160))
        for a,b,c,d in segments:
            canvas.line(a,160-b,c,160-d)
        for label,(x,y,w,h) in boxes.items():
            canvas.rect(x,160-y-h,w,h)
            canvas.drawString(x+4,160-y-15,label)
        canvas.save()
    else:
        image = np.full((160,300),255,dtype=np.uint8)
        for a,b,c,d in segments:
            cv2.line(image,(a,b),(c,d),0)
        for label,(x,y,w,h) in boxes.items():
            cv2.rectangle(image,(x,y),(x+w,y+h),0)
            cv2.putText(image,label,(x+4,y+15),cv2.FONT_HERSHEY_SIMPLEX,.45,0)
        path.write_bytes(cv2.imencode('.png',image)[1].tobytes())
    source = read_source(path).source
    session = VisualSession()
    for ref,kind,value in [('R','resistor','10R'),('C','capacitor','100n'),('L','loudspeaker','speaker')]:
        x,y,w,h = boxes[ref]
        session.candidates[ref] = VisualCandidate(id=ref,reference=ref,kind=kind,value=value,bounds=boxes[ref],
            pins={'1':(x,y+10),'2':(x+w,y+10)},functions={'1':'unknown','2':'unknown'},state='CONFIRMED')
    for a,b in [('R1','L1'),('R2','C1'),('C2','L2')]:
        session.candidates[a] = VisualCandidate(id=a,category='path',state='CONFIRMED',
            endpoints=[(a[0],a[1]),(b[0],b[1])])
    def review():
        return inspect(generate_project(reconstruct(source,session),acknowledged=True))
    assert review().groups[0].purpose == 'Loudspeaker impedance compensation'
    session.candidates['R2'].state='REJECTED'
    assert not review().groups
    session.provisional=True
    session.candidates['R2'].state='UNRESOLVED'
    assert review().status.startswith('Blocked') and not review().groups


def test_native_network_review(tmp_path):
    from diyilc.desktop import Window,QApplication
    from diyilc.compensation_exercise import exercise
    app = QApplication.instance() or QApplication([])
    w = Window()
    w.show()
    app.processEvents()
    try:
        assert exercise(w,tmp_path)['project_unchanged']
    finally:
        w.clean = w.project.model_dump_json()
        w.close()
        app.processEvents()
