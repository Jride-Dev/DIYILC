"""Read-only preservation/cleanup inventory; never deletes artifacts."""
import hashlib,json,subprocess
from pathlib import Path

root=Path(__file__).resolve().parents[1]
def git(*args):return subprocess.check_output(['git',*args],cwd=root,text=True).strip()
paths=git('ls-files','assets/source','src/diyilc/assets/production').splitlines()
originals=[p for p in paths if Path(p).suffix.lower() in ('.fcstd','.blend','.glb')]
changed=git('diff','7429f95','--name-only','--','assets/source','src/diyilc/assets/production').splitlines()
assert not changed,changed
user=root/'tests/testing.diyilc';userhash=hashlib.sha256(user.read_bytes()).hexdigest().upper()
assert userhash=='F579E670B81C5A27FE9119FC818747071B1303E25A85C8ACE57A5CB51C4B0236'
generated=root/'build/phase85-validation';files=list(generated.rglob('*')) if generated.exists() else []
inventory={'path':str(generated),'bytes':sum(p.stat().st_size for p in files if p.is_file()),'file_count':sum(p.is_file() for p in files),'purpose':'Phase 8.5 pytest-generated fixtures and temporary screenshots; source tests and durable release evidence are elsewhere','tracked':False,'regenerable':True,'continued_need':'Retain until staged and active release acceptance and durable evidence copies pass','status':'Inventoried; no deletion performed by this script'}
result={'baseline':'7429f95','original_cad_retained':sum(Path(p).suffix.lower()=='.fcstd' for p in originals),'original_glbs_retained':sum(Path(p).suffix.lower()=='.glb' for p in originals),'modified_original_assets':changed,'original_assets':[{'path':p,'sha256':hashlib.sha256((root/p).read_bytes()).hexdigest()} for p in originals],'user_project':{'path':'tests/testing.diyilc','sha256':userhash,'preserved':True,'committed':False},'new_accepted_geometry':0,'cumulative_accepted_geometry':46,'cleanup_inventory':[inventory],'preserved_research':['build/phase85-research','build/phase6-research'],'earlier_fixture_root':'build/phase841-test-artifacts (pre-existing; retained)'}
(root/'docs/phase8_5_preservation_audit.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
print(json.dumps({k:result[k] for k in ('original_cad_retained','original_glbs_retained','modified_original_assets','new_accepted_geometry')}))
