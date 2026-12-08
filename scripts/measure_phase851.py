"""Separate extraction, identification, manual electrical and performance metrics."""
import hashlib,json,time
from pathlib import Path
from PySide6.QtWidgets import QApplication
from diyilc.visual_document import analyze,propose
from diyilc.visual_review import VisualSession,VisualCandidate,reconstruct
from diyilc.schematic_import import source_reference
from diyilc.schematic_layout import generate_project,compare_source
from diyilc.model import catalog,save
from diyilc.generic_packages import generic_packages

root=Path(__file__).resolve().parents[1];corpus=root/'src/diyilc/assets/visual_corpus';app=QApplication.instance() or QApplication([]);records=[];manual=[];manifest=[]
for path in sorted(corpus.iterdir()):
    if path.suffix not in ('.pdf','.svg','.png','.jpg','.jpeg'):continue
    started=time.perf_counter();d=analyze(path.read_bytes(),path.suffix);candidates=propose(d);elapsed=(time.perf_counter()-started)*1000
    name='pedal' if path.stem in ('mixed','rotated') else path.stem.split('_')[0];oracle_path=corpus/(name+'.oracle.json');oracle=json.loads(oracle_path.read_text()) if oracle_path.exists() else None
    expected=oracle.get('components',{}) if oracle else {};identified=[c for c in candidates if c.category=='component' and c.reference]
    matched=[c for c in identified if c.reference in expected];kind_correct=[c for c in matched if c.kind==expected[c.reference]['kind']]
    native_tokens={t['text'].strip() for t in d['texts']};value_hits=sum(c['value'] in native_tokens for c in expected.values())
    record={'source':path.name,'classification':d['classification'],'native_text_items':len(d['texts']),'native_geometry_items':len(d['shapes']),'analysis_ms':round(elapsed,3),
            'component_reference_recall':len({c.reference for c in matched})/len(expected) if expected else None,'exact_symbol_kind_recall':len({c.reference for c in kind_correct})/len(expected) if expected else None,
            'identified_reference_precision':len(matched)/len(identified) if identified else None,'native_value_token_recall_without_ownership':value_hits/len(expected) if expected else None,
            'automatic_value_ownership_assignments':0,'automatic_terminal_recognition':0,'automatic_net_reconstruction_recall':0 if expected else None,'false_electrical_connections':0,
            'unresolved_candidates':sum(c.state in ('UNRESOLVED','PROPOSED') for c in candidates),'crossing_proposals':sum(c.category=='crossing' for c in candidates),'possible_dot_proposals':sum(c.category=='junction' for c in candidates),
            'junction_automatic_decision_accuracy':None,'junction_accuracy_reason':'No automatic connected/unconnected decisions; all geometric intersections require explicit conductor and junction review'}
    expected_class='VECTOR SVG' if path.suffix=='.svg' else 'MIXED PDF' if path.name=='mixed.pdf' else 'RASTER PDF' if path.stem.endswith('_scan') else 'VECTOR PDF' if path.suffix=='.pdf' else 'RASTER IMAGE'
    assert d['classification']==expected_class
    records.append(record);manifest.append({'source':path.name,'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'electrical_oracle':oracle_path.name if expected else None,'electrical_acceptance_performed':path.name in ('pedal.png','amplifier.pdf','guitar.svg'),'expected_extraction':expected_class})
for name,suffix in [('pedal','.png'),('amplifier','.pdf'),('guitar','.svg')]:
    guide=json.loads((corpus/(name+'.manual.json')).read_text());oracle=json.loads((corpus/(name+'.oracle.json')).read_text());session=VisualSession();ids={}
    for item in guide['components']:
        c=VisualCandidate(reference=item['reference'],kind=item['kind'],value=item['value'],pins=item['pins'],functions=item['functions'],bounds=item['bounds'],method='manual authored reconstruction',package_choice=item['package'],pin_map=item['pin_map']);session.candidates[c.id]=c;session.confirm(c.id);ids[c.reference]=c.id
    for route in guide['routes']:
        endpoints=[(ids[p.split(':')[0]],p.split(':')[1]) for p in route['endpoints']];c=VisualCandidate(category='path',points=route['points'],endpoints=endpoints,net_name=route['name'],domain=route['domain'],method='manual explicitly labeled net trace');session.candidates[c.id]=c;session.confirm(c.id)
    path=corpus/(name+suffix);ir=reconstruct(source_reference(path,path.read_bytes(),suffix[1:],'manual_assisted'),session)
    actual={frozenset(p.reference+':'+p.pin for p in n.pins) for n in ir.nets};expected={frozenset(n) for n in oracle['nets']};assert actual==expected
    assert {ref:c.value_text for ref,c in ir.components.items()}=={ref:c['value'] for ref,c in oracle['components'].items()}
    assert {ref:set(c.pins) for ref,c in ir.components.items()}=={ref:set(c['pins']) for ref,c in oracle['components'].items()}
    project=generate_project(ir,{**catalog(),**generic_packages()},True,preset='pedal' if name=='pedal' else name);assert compare_source(project)['connectivity_match'];save(project,corpus/(name+'.diyilc'))
    manual.append({'source':path.name,'components':len(ir.components),'reviewed_pin_count':sum(len(c.pins) for c in ir.components.values()),'nets':len(ir.nets),'component_values_match_oracle':True,'terminal_id_sets_match_oracle':True,'net_partition_match_independent_oracle':True,'false_connections_against_authored_oracle':0,'unresolved_after_complete_authored_review':0,'circuit_function_or_safety_verified':False,'manual_component_confirmations':len(ir.components),'manual_conductor_confirmations':len(guide['routes']),'gui_actions':'Measured separately by Qt exercise logs; these are authored-review counts, not automatic recognition accuracy'})
(corpus/'manifest.json').write_text(json.dumps({'version':1,'scope':'Authored connectivity fixtures; no manufacturer drawings or operating circuit/safety claims','sources':manifest},indent=2)+'\n',encoding='utf-8')
result={'version':1,'automatic_recognition_scope':'Geometric proposals and native reference-prefix hints only; no autonomous electrical graph or raster OCR','metrics_are_separate':True,'extraction_and_proposal_results':records,'manual_review_against_independent_authored_oracles':manual,'overall_schematic_accuracy':None,'limitations':['Native value tokens are not automatically assigned to components','Unclassified contour regions are not identified electrical symbols','Zero false automatic connections accompanies zero automatic net recall','Manual oracle matches concern these authored fixtures only; normal source-to-layout comparison is source-reviewed consistency checking','No offline OCR engine/model is bundled; raster text must be entered manually']}
(root/'docs/phase8_5_1_recognition_results.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8');print('Sources:',len(records),'manual circuits:',len(manual))
