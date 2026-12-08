"""Record six generic completions only against a validated active packaged release."""
import argparse,hashlib,json
from pathlib import Path

root=Path(__file__).resolve().parents[2]
parser=argparse.ArgumentParser();parser.add_argument('--release',default='docs/active_release.json');args=parser.parse_args()
release=json.loads((root/args.release).read_text(encoding='utf-8'))
assert release['application_version'].startswith('0.8.') and not release['source_changes']
assert release['regression_tests']['failures']==release['regression_tests']['errors']==0
assert hashlib.sha256(Path(release['active_executable']).read_bytes()).hexdigest().upper()==release['sha256']
smoke=release['smoke'];assert smoke['success'] and smoke['integrated_assets_tested']==6
tested={r['id']:r for r in smoke['assets']}
registry=json.loads((root/'src/diyilc/assets/production/registry.json').read_text(encoding='utf-8'))['assets']
visual=json.loads((root/'docs/phase8_visual/validation.json').read_text(encoding='utf-8'))
reviews={r['id']:r for r in visual}
manifest_path=root/'docs/phase8_asset_manifest.json';manifest=json.loads(manifest_path.read_text(encoding='utf-8'))
models={r['id']:r for r in registry}
assert len(models)==len(tested)==6 and len({r['geometry_hash'] for r in registry})==6
for row in manifest['assets']:
 if row['id'] not in models:continue
 item=models[row['id']];review=reviews[row['id']]
 assert all(tested[row['id']][key] for key in ('glb_present','thumbnail_present','all_quality_modes','individual_terminal_picking','rotation_and_roundtrip'))
 assert review['visual_approval']=='APPROVED_GENERIC_REFERENCE' and review['maximum_scale_error_mm']<.15
 assert (root/item['source_file']).is_file()
 assert hashlib.sha256((root/'src/diyilc/assets/production'/item['file']).read_bytes()).hexdigest()==item['sha256']
 for mode in ('realistic','engineering'):
  measurements=json.loads((root/f'docs/phase8_benchmark_{mode}.json').read_text(encoding='utf-8'))['measurements']
  assert [r['components'] for r in measurements]==[25,50,100,250]
 row.update(status='COMPLETED_GENERIC_REFERENCE',geometry_completion='COMPLETE_REFERENCE_BATCH',material_completion='COMPLETE_REFERENCE_PRESETS',terminal_accuracy='RUNTIME_ANCHORS_AND_PICKING_CHECKED; GENERIC_PROVISIONAL_MECHANICAL_COORDINATES',dimensional_accuracy='CAD_EXPORT_SCALE_CHECKED; PROVISIONAL_GENERIC_DIMENSIONS',electrical_mapping='INHERITED_FUNCTIONAL_TEMPLATE_CHECKED',source_verification='RESEARCH_REVIEWED; NOT_MANUFACTURER_VERIFIED',application_integration=True,screenshot_approval='APPROVED_GENERIC_REFERENCE',performance_testing=True,model_file='src/diyilc/assets/production/'+item['file'],source_file=item['source_file'],missing_information=['Manufacturer-specific dimensions, terminal coordinates and finishes are unverified','Generic reference acceptance does not certify a manufacturer product'],validated_release_sha256=release['sha256'])
manifest['completed_count']=sum(r['status']=='COMPLETED_GENERIC_REFERENCE' for r in manifest['assets'])
assert manifest['completed_count']==6
manifest['manufacturer_verified_count']=0
manifest['remaining_count']=94
manifest['phase_status']='PARTIAL_REFERENCE_BATCH; 100-ASSET_TARGET_NOT_COMPLETE'
manifest_path.write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
print('6 generic reference assets completed; 94 planned; 0 newly manufacturer-verified')
