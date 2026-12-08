import base64,json,subprocess,sys
from pathlib import Path
import pytest
from PySide6.QtWidgets import QApplication
from diyilc.visual_document import analyze,extract_svg,page_range,propose
from diyilc.visual_review import VisualSession,VisualCandidate,reconstruct
from diyilc.schematic_import import source_reference
from diyilc.schematic_layout import generate_project,compare_source
from diyilc.model import catalog,save,load
from diyilc.generic_packages import generic_packages

ROOT=Path(__file__).parents[1]/'src/diyilc/assets/visual_corpus'

@pytest.fixture(scope='module')
def app():return QApplication.instance() or QApplication([])

@pytest.mark.parametrize('filename,classification',[('pedal.pdf','VECTOR PDF'),('pedal_scan.pdf','RASTER PDF'),('pedal.svg','VECTOR SVG'),('pedal.png','RASTER IMAGE'),('pedal_low.jpg','RASTER IMAGE'),('pedal_rotated.png','RASTER IMAGE'),('mixed.pdf','MIXED PDF'),('rotated.pdf','VECTOR PDF')])
def test_visual_format_extraction(app,filename,classification):
    path=ROOT/filename;d=analyze(path.read_bytes(),path.suffix,options={'threshold':True,'grayscale':True})
    assert d['classification']==classification
    assert base64.b64decode(d['original_png']).startswith(b'\x89PNG')
    assert d['raster_segments'];assert d['raster_regions']
    assert all(c.state!='CONFIRMED' for c in propose(d))
    if classification.startswith('VECTOR'):assert d['texts'] and d['shapes']

def test_multipage_and_transforms(app):
    d=analyze((ROOT/'pedal.pdf').read_bytes(),'.pdf',1)
    assert d['page_count']==2;assert any('CHASSIS' in t['text'] for t in d['texts'])
    assert page_range('1-2,2',2)==[0,1]
    with pytest.raises(ValueError):page_range('0-20',2)
    w,h,shapes,texts=extract_svg((ROOT/'transforms.svg').read_bytes())
    assert (w,h)==(100,80);assert shapes[0]['points']==[(10,10),(30,20)]
    assert texts[0]['position']==(14,18)

@pytest.mark.parametrize('svg',['<svg><script>alert(1)</script></svg>','<svg><image href="https://evil/image"/></svg>','<!DOCTYPE svg [<!ENTITY xx SYSTEM "file:///secret">]><svg/>','<svg><path d="M 1 1" style="fill:url(file:///secret)"/></svg>','<svg><g transform="nonsense(1)"/></svg>'])
def test_unsafe_svg_rejected(svg):
    with pytest.raises(ValueError):extract_svg(svg.encode())

def reviewed(name):
    guide=json.loads((ROOT/(name+'.manual.json')).read_text());session=VisualSession();refs={}
    for item in guide['components']:
        c=VisualCandidate(reference=item['reference'],kind=item['kind'],value=item['value'],functions=item['functions'],pins=item['pins'],bounds=item['bounds'],method='manual authored acceptance',package_choice=item['package'],pin_map=item['pin_map'])
        session.candidates[c.id]=c;session.confirm(c.id);refs[c.reference]=c.id
    for item in guide['routes']:
        endpoints=[(refs[v.split(':')[0]],v.split(':')[1]) for v in item['endpoints']]
        c=VisualCandidate(category='path',points=item['points'],endpoints=endpoints,net_name=item['name'],domain=item['domain'],method='manual explicitly labeled net trace');session.candidates[c.id]=c;session.confirm(c.id)
    return session

@pytest.mark.parametrize('name,suffix',[('pedal','.png'),('amplifier','.pdf'),('guitar','.svg')])
def test_reviewed_electrical_oracles(name,suffix,tmp_path):
    path=ROOT/(name+suffix);source=source_reference(path,path.read_bytes(),suffix[1:],'manual_assisted');session=reviewed(name);ir=reconstruct(source,session)
    oracle=json.loads((ROOT/(name+'.oracle.json')).read_text())
    assert {frozenset(p.reference+':'+p.pin for p in n.pins) for n in ir.nets}=={frozenset(n) for n in oracle['nets']}
    assert {ref:c.value_text for ref,c in ir.components.items()}=={ref:c['value'] for ref,c in oracle['components'].items()}
    project=generate_project(ir,{**catalog(),**generic_packages()},True)
    report=compare_source(project);assert report['connectivity_match'],report
    assert not report['independently_verified'];assert report['comparison_basis'].startswith('SOURCE-REVIEWED')
    save(project,tmp_path/'review.diyilc');p=load(tmp_path/'review.diyilc');assert p.model_dump()==project.model_dump()
    assert p.imported_schematic.ir.source.sha256==source.sha256
    if name=='amplifier':assert any('High-voltage' in warning for warning in report['warnings'])
    if name=='guitar':assert sum(bool(d.visual_asset_id) for d in p.definitions.values())>=3

def test_uncertain_candidates_never_become_nets():
    session=reviewed('pedal');c=VisualCandidate(category='path',points=[(0,0),(100,100)],state='UNRESOLVED');session.candidates[c.id]=c
    source=source_reference('test.png',b'test','png','manual_assisted')
    with pytest.raises(ValueError,match='provisional'):reconstruct(source,session)
    session.provisional=True;ir=reconstruct(source,session)
    assert ir.visual_review.unresolved_count()==1;assert len(ir.components)==7

def test_crossing_and_gap_decisions():
    session=reviewed('pedal');routes=[c for c in session.candidates.values() if c.category=='path'][:2]
    routes[0].points=[(0,10),(20,10)];routes[1].points=[(10,0),(10,20)]
    junction=VisualCandidate(category='crossing',routes=[c.id for c in routes],points=[(10,10)])
    session.candidates[junction.id]=junction
    with pytest.raises(ValueError,match='connected or unconnected'):session.confirm(junction.id)
    junction.decision='unconnected';session.confirm(junction.id)
    source=source_reference('cross.png',b'cross','png','manual_assisted');before=reconstruct(source,session)
    junction.decision='connected';session.confirm(junction.id);after=reconstruct(source,session)
    assert len(after.nets)==len(before.nets)-1
    junction.points=[(11,11)]
    with pytest.raises(ValueError,match='gaps'):session.confirm(junction.id)

def test_worker_memory_and_parse_error(tmp_path):
    path=tmp_path/'request.json';out=tmp_path/'out.json';path.write_text(json.dumps({'source':base64.b64encode(b'bad').decode(),'suffix':'.pdf'}))
    result=subprocess.run([sys.executable,'-m','diyilc.visual_worker',str(path),str(out)],timeout=15,capture_output=True)
    assert result.returncode==1;assert not json.loads(out.read_text())['success']

def test_image_limits_before_decode(app,tmp_path):
    from PIL import Image
    path=tmp_path/'wide.png';Image.new('1',(12001,10)).save(path)
    with pytest.raises(ValueError,match='dimensions'):analyze(path.read_bytes(),'.png')

def test_jpeg_alias_deskew_and_page_rotation(app):
    d=analyze((ROOT/'pedal_low.jpg').read_bytes(),'.jpeg');assert d['width']==650
    d=analyze((ROOT/'pedal_rotated.png').read_bytes(),'.png');assert abs(abs(d['deskew_angle'])-12)<2
    d=analyze((ROOT/'rotated.pdf').read_bytes(),'.pdf');assert (d['width'],d['height'])==pytest.approx((720,1000))
    assert all(-1<=p[0]<=721 and -1<=p[1]<=1001 for shape in d['shapes'] for p in shape['points'])

def test_generic_models_never_count_as_manufacturer_assets():
    library=generic_packages();assert len(library)==10
    from diyilc.viewport import solids
    for d in library.values():
        assert d.manufacturer_product is None and d.visual_asset_id is None
        assert 'provisional' in d.dimension_source
        assert len(list(solids(d)))>1

def test_crossing_proposals_and_dots_are_never_electrically_confirmed(app):
    d=analyze((ROOT/'crossings.svg').read_bytes(),'.svg');candidates=propose(d)
    crossings=[c for c in candidates if c.category=='crossing'];assert len(crossings)==2
    assert all(c.decision=='unknown' and c.state=='UNRESOLVED' for c in crossings)
    assert any(c.category=='junction' for c in candidates)

def test_ground_labels_keep_distinct_review_domains():
    session=reviewed('pedal');paths=[c for c in session.candidates.values() if c.category=='path']
    # Same label, distinct domain: an explicit user label never overrides its domain.
    paths[0].net_name=paths[1].net_name='REFERENCE';paths[0].domain='chassis_ground';paths[1].domain='protective_earth'
    source=source_reference('domains.svg',b'domains','svg','manual_assisted');ir=reconstruct(source,session)
    assert any(n.domain=='chassis_ground' for n in ir.nets);assert any(n.domain=='protective_earth' for n in ir.nets)

def test_unselected_page_is_preserved_but_not_reconstructed():
    session=reviewed('pedal');extra=VisualCandidate(page=1,reference='R99',state='UNRESOLVED');session.candidates[extra.id]=extra
    source=source_reference('pages.pdf',b'pages','pdf','manual_assisted');ir=reconstruct(source,session)
    assert len(ir.components)==7 and extra.id in ir.visual_review.candidates
    session.selected_pages=[0,1]
    with pytest.raises(ValueError,match='provisional'):reconstruct(source,session)

def test_no_connect_and_confirmed_route_cannot_both_be_accepted():
    session=reviewed('pedal');route=next(c for c in session.candidates.values() if c.category=='path');nc=VisualCandidate(category='no_connect',endpoints=route.endpoints[:1]);session.candidates[nc.id]=nc
    with pytest.raises(ValueError,match='conflicts'):session.confirm(nc.id)
    route.state='REJECTED';session.confirm(nc.id)
    with pytest.raises(ValueError,match='conflicts'):session.confirm(route.id)

def test_transparent_png_keeps_original_alpha_and_detects_ink(app,tmp_path):
    from PIL import Image,ImageDraw
    path=tmp_path/'transparent.png';image=Image.new('RGBA',(400,200),(0,0,0,0));draw=ImageDraw.Draw(image);draw.line([(20,100),(380,100)],fill=(0,0,0,255),width=3);draw.rectangle((80,50,160,150),outline=(0,0,0,255),width=2);image.save(path)
    original=path.read_bytes();d=analyze(original,'.png',options={'threshold':True});assert d['raster_segments'];assert path.read_bytes()==original
    import io
    preview=Image.open(io.BytesIO(base64.b64decode(d['original_png'])));assert preview.getpixel((0,0))[3]==0
