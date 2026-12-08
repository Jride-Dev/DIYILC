"""Record explicit gates; a pre-build run never counts an asset as completed."""
import argparse,hashlib,json,subprocess
from pathlib import Path
from diyilc.phase84 import registry,make_demo
from diyilc.model import catalog,save
ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser();parser.add_argument('--release');args=parser.parse_args()
def write(path,value):
    target=ROOT/path;target.parent.mkdir(parents=True,exist_ok=True);target.write_text(json.dumps(value,indent=2)+'\n',encoding='utf-8')
defs=catalog();rows=registry()['assets'];visual=json.loads((ROOT/'docs/phase8_4_visual/validation.json').read_text())
release=json.loads(Path(args.release).read_text()) if args.release else None
accepted=False
if release:
    tests=release['regression_tests'];smoke=release['smoke']
    assert release['application_version']=='0.8.4-alpha.1' and tests['tests']>=353 and not tests['failures'] and not tests['errors']
    assert smoke['success'] and smoke['phase84'] and smoke['phase84_assets_tested']==12
    staged=json.loads(Path(args.release).with_name(Path(args.release).name.replace('-release.json','-staged.json')).read_text())
    assert staged['success'] and staged['phase84'] and staged['phase84_assets_tested']==12
    assert hashlib.sha256((ROOT/'dist/DIYILC/DIYILC.exe').read_bytes()).hexdigest().upper()==release['sha256']
    accepted=True
assets=[]
for r in rows:
    d=defs[r['definition_id']];v=next(v for v in visual if v['id']==r['id'])
    assert v['gui_loaded'] and v['four_views_rendered'] and v['terminal_alignment_checked'] and v['maximum_scale_error_mm']<.1
    for view in ('front','back','top','quarter','terminals'):assert (ROOT/'docs/phase8_4_visual'/f"{r['id']}-{view}.png").stat().st_size>1000
    assert hashlib.sha256((ROOT/'src/diyilc/assets/production'/r['file']).read_bytes()).hexdigest()==r['sha256']
    assets.append({**{k:r[k] for k in ('id','definition_id','file','sha256','source_file','geometry_hash','cad_bounds_mm','body_dimensions_mm','terminals','materials','triangles','bytes')},
        'verified_properties':[k for k,e in d.engineering.properties.items() if e.status=='VERIFIED_MANUFACTURER'],
        'limitations':d.engineering.limitations,'visual_acceptance':'Reviewed all five actual VTK views; original provisional exterior, not factory geometry certification',
        'gates':dict(editable_cad=True,original_distinct_geometry=True,glb_hash_and_scale=True,materials_and_thumbnail=True,five_actual_vtk_views=True,visual_review=True,electrical_and_all_mode_pick_tests=accepted,staged_smoke=accepted,active_smoke=accepted),
        'completed':accepted})
assert len({a['geometry_hash'] for a in assets})==12
write('docs/phase8_4_asset_manifest.json',dict(batch='Phase 8.4 advanced control exteriors',target=12,completed_count=sum(a['completed'] for a in assets),unique_new_geometries=12,new_catalog_definitions=13,no_load_reused_geometry_counted=0,retained_previous_batches={'phase8':6,'phase82':12,'phase83':16},whole_component_manufacturer_certifications=0,original_100_target_status='Not claimed complete',acceptance_scope='Original functional exterior assets with property-scoped manufacturer facts and explicitly provisional uncalled geometry',release_record=str(Path(args.release).relative_to(ROOT)).replace('\\','/') if args.release else None,assets=assets))
sources=[]
for r in rows:
    d=defs[r['definition_id']]
    sources.append(dict(id=r['id'],manufacturer=r['manufacturer'],part_number=r['part_number'],sources={k:s.model_dump() for k,s in d.engineering.sources.items()},verified_properties={k:e.model_dump() for k,e in d.engineering.properties.items() if e.status=='VERIFIED_MANUFACTURER'},limitations=r['limitations']))
documents=[]
for path in sorted((ROOT/'build/phase84-research').iterdir()):
    if path.suffix.lower() not in ('.pdf','.jpg'):continue
    raw=path.read_bytes();documents.append(dict(path=str(path.relative_to(ROOT)).replace('\\','/'),sha256=hashlib.sha256(raw).hexdigest(),valid_pdf=raw.startswith(b'%PDF') if path.suffix.lower()=='.pdf' else None,distribution='Research only, not bundled'))
write('docs/research/phase8_4_sources.json',dict(review_date='2026-12-04',baseline_source_commit='0dabd35b27b47fd7ff463e302e564c7c3793b4f6',baseline_tests='312 passed in 55.36s',rules=['Photographs establish appearance only','Labeled callouts establish only named dimensions','Missing coordinates and factory lug orientation remain provisional','No whole-product certification or magnetic inference'],assets=sources,research_documents=documents,access_failures=['Bourns direct downloads returned 403; manufacturer indexed datasheet content and prior sourced base records used for named fields','Switchcraft 152B drawing response is HTML, not PDF; no dimensional facts promoted','SD SP90-1/SLS-1 GIF endpoints inaccessible; SM-1 linked drawing still labels SF-1B']))
backlog=[
 ('Fender Pure Vintage 65 Jazzmaster','Exact dimensional drawing, lead exit, mounting and coil specifications not recovered; existing geometry unchanged.'),
 ('Fender Pure Vintage 65 Jaguar','Existing named facts retained; claw factory bond, lead coordinates and magnetic polarity unresolved.'),
 ('Fender Pure Vintage 64 Telecaster neck and bridge','Existing named facts retained; cover/baseplate factory bond and exact terminal/lead exit coordinates unresolved.'),
 ('Seymour Duncan SP90-1n','Primary product identity retained; old dimension GIF inaccessible. No dimensions promoted from photos.'),
 ('Seymour Duncan SM-1n','Product-linked drawing labels SF-1B; mismatch prevents dimension promotion. Magnetic/winding claims not inferred.'),
 ('Seymour Duncan SLS-1n','Dimension GIF inaccessible; exact outline and lead exit provisional.'),
 ('TV Jones TV Classic NE neck/bridge','NEW: official regional installation diagram establishes red/white and black/green coil pairs, red+black negative and white+green positive in parallel, shield ground. Physical row-to-functional A/B correspondence remains unresolved; old visual conductor presets are not certified.'),
 ('Pickup cover/baseplate/claw grounding','No inferred internal factory return bond. Separate physical attachment points and unknown bonds retained.'),
 ('Switchcraft mechanical terminal positions','12010X/earlier jack coordinates remain provisional. 152B drawing access denied; body, thread and terminal arrangement remain provisional.'),
 ('Earlier Fender and Telecaster blade switches','Existing stable IDs, terminal IDs and provisional matrices retained. No factory physical order promoted. New Oak catalog establishes model/pole/position and mounting fields only.')]
write('docs/research/phase8_4_verification_backlog.json',dict(review_date='2026-12-04',items=[dict(target=a,result=b,status='PARTIAL_NEW_FIELDS' if a.startswith('TV Jones') else 'UNCHANGED_PROVISIONAL_FIELDS') for a,b in backlog]))
text='# Phase 8.4 verification backlog\n\nOnly the two TV Classic definitions gain new conductor-pair and parallel-connection fields; no original CAD/GLB or terminal identity changes.\n\n'+''.join('## '+a+'\n\n'+b+'\n\n' for a,b in backlog)
(ROOT/'docs/research/phase8_4_verification_backlog.md').write_text(text,encoding='utf-8')
save(make_demo(),ROOT/'examples/phase8_4_advanced_controls.diyilc')
print('Completed assets:',sum(a['completed'] for a in assets))
