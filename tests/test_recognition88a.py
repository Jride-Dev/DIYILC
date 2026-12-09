"""Independent symbol/ownership regressions; no electrical oracle is supplied to recognition."""
import base64
import hashlib
import json
from pathlib import Path
import pytest
from PySide6.QtWidgets import QApplication
from diyilc.visual_document import analyze,propose
from diyilc.recognition import recognize
from diyilc.recognition_geometry import detect_geometry
from diyilc.visual_review import VisualSession

ROOT=Path(__file__).parent/'fixtures/recognition88a'

@pytest.fixture(scope='module')
def app():return QApplication.instance() or QApplication([])

def fragment():
    d=analyze((ROOT/'lm386-fragment.svg').read_bytes(),'.svg')
    d['shapes']=[]  # Test raster geometry with independently supplied source text.
    return d

@pytest.mark.parametrize('text,kind,expected',[
 ('100nf','capacitor',1e-7),('0.1µF','capacitor',1e-7),('220uF','capacitor',220e-6),
 ('470uF','capacitor',470e-6),('4K7','resistor',4700),('100R','resistor',100),('350V','battery',350)])
def test_case_and_unicode_use_existing_normalizer(text,kind,expected):
    from diyilc.schematic_values import extract_value
    assert extract_value(text,kind)[0]==pytest.approx(expected)

def test_r5_cannot_borrow_nearby_capacitor_evidence(app):
    cs,stats=recognize(fragment(),'independent-fragment',False)
    c=next(c for c in cs if c.reference=='R5')
    assert c.kind=='resistor' and c.value=='100R'
    assert 'alternating' in c.evidence['recognition_evidence']['geometry']['method']
    assert c.evidence['body_bounds'][0]<155 and c.evidence['body_bounds'][1]<145
    assert all(c.state!='CONFIRMED' for c in cs)
    assert stats['automatic_confirmations']==0

def test_lm386_complete_region_not_reference_search_offset(app):
    cs,_=recognize(fragment(),'independent-fragment',False)
    for ref,x in [('U1',400),('U2',650)]:
        c=next(c for c in cs if c.reference==ref)
        assert c.kind=='ic' and c.value=='LM386'
        assert c.evidence['body_bounds'][0]==pytest.approx(x,abs=5)
        assert len(c.pins)==8
        assert not c.package_choice and not c.pin_map
        assert all(pin.startswith('source_') or any(t['text']==pin for t in fragment()['texts']) for pin in c.pins)

def test_reference_does_not_override_incompatible_geometry(app):
    svg=b'<svg xmlns="http://www.w3.org/2000/svg" width="240" height="180"><rect width="240" height="180" fill="white"/><path d="M30 100H90 M90 75V125 M105 75V125 M105 100H160" fill="none" stroke="black" stroke-width="2"/><text x="75" y="40">R5</text><text x="75" y="58">100R</text></svg>'
    d=analyze(svg,'.svg');d['shapes']=[]
    cs,_=recognize(d,'conflict',False);c=next(c for c in cs if c.reference=='R5')
    assert c.kind=='capacitor' and c.evidence['conflicts']
    assert any('CONFLICTING CLASSIFICATION' in s for s in c.unresolved)
    with pytest.raises(ValueError):VisualSession(candidates={c.id:c}).confirm_many([c.id])

def test_explicit_polarity_mark_is_preserved_as_separate_evidence(app):
    cs,_=recognize(fragment(),'polarity',False);c=next(c for c in cs if c.reference=='C11')
    assert c.kind=='polarized_capacitor'
    assert c.evidence['recognition_evidence']['geometry']['polarity_marks']
    assert set(c.functions.values())=={'positive','negative'}

def test_text_is_not_silently_owned_by_multiple_components(app):
    cs,stats=recognize(fragment(),'exclusive-ownership',False)
    tokens=[x['token'] for x in stats['ownership']]
    assert len(tokens)==len(set(tokens))
    for c in cs:
        if c.category=='component' and c.reference:
            assert {'ocr','reference','geometry','value','terminals','conductive_paths'}<=c.evidence['recognition_evidence'].keys()

@pytest.mark.parametrize('angle',[0,45,90,180,270])
def test_rotated_resistor_geometry_without_text(app,angle):
    svg=f'<svg xmlns="http://www.w3.org/2000/svg" width="200" height="200"><rect width="200" height="200" fill="white"/><path transform="translate(100 100) rotate({angle})" d="M-45 0H-30L-24 -10L-15 10L-6 -10L3 10L12 -10L21 0H45" stroke="black" stroke-width="2" fill="none"/></svg>'
    d=analyze(svg.encode(),'.svg');d['shapes']=[]
    bs,_=detect_geometry(d)
    assert any(b['kind']=='resistor' for b in bs)

def test_parallel_conductors_are_not_capacitors(app):
    svg=b'<svg xmlns="http://www.w3.org/2000/svg" width="200" height="150"><rect width="200" height="150" fill="white"/><path d="M30 60H150 M30 75H150" stroke="black" stroke-width="2"/></svg>'
    bs,_=detect_geometry(analyze(svg,'.svg'))
    assert not any(b['kind'] in ('capacitor','polarized_capacitor') for b in bs)

def test_original_image_and_coordinate_transform_are_preserved(app):
    d=fragment();original=d['original_png'];bs,stats=detect_geometry(d)
    assert d['original_png']==original and stats['original_pixels_unchanged']
    assert all(0<=b['bounds'][0]<d['width'] and 0<=b['bounds'][1]<d['height'] for b in bs)

def test_initial_contours_are_inspectable_geometry_not_components(app):
    d=fragment();d['texts']=[];cs=propose(d)
    assert not any(c.category=='component' for c in cs)
    retained=[c for c in cs if c.evidence.get('noncomponent_geometry')]
    assert retained and all(c.evidence['region_class']=='UNKNOWN' and c.evidence['suppressed'] for c in retained)

def test_new_evidence_save_reload_and_reviewed_correction(app):
    cs,_=recognize(fragment(),'save',False);s=VisualSession(candidates={c.id:c for c in cs})
    c=next(c for c in cs if c.reference=='R5');c.value='user-corrected';c.corrections.append('User corrected value')
    fresh,_=recognize(fragment(),'save',False);s.merge_recognition(fresh,0)
    assert s.candidates[c.id].value=='user-corrected'
    restored=VisualSession.model_validate_json(s.model_dump_json())
    assert restored.model_dump(mode='json')==s.model_dump(mode='json')

def test_unidentified_machine_terminal_hypotheses_do_not_pollute_reviewed_trace():
    from diyilc.visual_worker import trace_components
    from diyilc.visual_review import VisualCandidate
    c=VisualCandidate(id='unidentified',pins={'source_1':(10,10)},functions={'source_1':'unknown'},
        method='recognition: anonymous enclosure',evidence={'recognition_evidence':{'geometry':{'kind':'ic'}}})
    assert trace_components([c],[])==[]
    assert trace_components([],[c])==[]
    c.reference='U1';assert trace_components([c],[])[0].id==c.id

def test_actual_qt_suppressed_filter_and_family_correction(app):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QPushButton
    from diyilc.visual_ui import VisualWorkspace
    from diyilc.schematic_import import source_reference
    from diyilc.model import catalog
    from diyilc.visual_exercise import wait_loaded
    p=ROOT/'lm386-fragment.svg';dialog=VisualWorkspace(source_reference(p,p.read_bytes(),'svg','manual_assisted'),catalog())
    dialog.show();app.processEvents()
    try:
        wait_loaded(dialog);cs,_=recognize(fragment(),'qt',False)
        dialog.session=VisualSession(candidates={c.id:c for c in cs});dialog.refresh_tree()
        normal=dialog.tree.topLevelItemCount()
        QTest.mouseClick(dialog.filter,Qt.MouseButton.LeftButton);QTest.keyClick(dialog.filter,Qt.Key.Key_Home)
        for _ in range(dialog.filter.findText('Inspect suppressed geometry')):QTest.keyClick(dialog.filter,Qt.Key.Key_Down)
        QTest.keyClick(dialog.filter,Qt.Key.Key_Return);app.processEvents()
        assert dialog.tree.topLevelItemCount()>0
        dialog.filter.setCurrentText('Active decisions');c=next(c for c in cs if c.reference=='R5');dialog.select_candidate(c.id)
        assert 'Geometry:' in dialog.evidence_summary.text() and 'Terminals:' in dialog.evidence_summary.text()
        dialog.value.selectAll();QTest.keyClicks(dialog.value,'220R')
        QTest.mouseClick(dialog.findChild(QPushButton,'visual.apply'),Qt.MouseButton.LeftButton)
        assert dialog.session.candidates[c.id].value=='220R' and dialog.session.candidates[c.id].corrections
        QTest.mouseClick(dialog.findChild(QPushButton,'visual.undo'),Qt.MouseButton.LeftButton)
        assert dialog.session.candidates[c.id].value=='100R'
    finally:dialog.reject();app.processEvents()

def test_qt_review_generates_editable_views_and_save_reload(app,tmp_path):
    from diyilc.desktop import Window
    from diyilc.recognition88a_exercise import exercise
    w=Window();w.show();app.processEvents()
    try:
        result=exercise(w,ROOT/'lm386-fragment.svg',tmp_path/'authored')
        assert result['source_pin_counts']['U1']==8 and result['source_pin_counts']['U2']==8
        assert result['save_reload'] and result['confirmed_conductors']==0
        assert result['editable_views']==['Schematic','2D Layout','3D Layout']
    finally:w.clean=w.project.model_dump_json();w.close();app.processEvents()
