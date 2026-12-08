"""Immutable release metadata for the single active distribution."""
import argparse,json,subprocess,platform,hashlib
from pathlib import Path
from datetime import datetime,timezone
from importlib.metadata import version
p=argparse.ArgumentParser();p.add_argument('--output',required=True);p.add_argument('--smoke',required=True);p.add_argument('--tests');args=p.parse_args()
from diyilc import VERSION
exe=Path('dist/DIYILC/DIYILC.exe');smoke=json.loads(Path(args.smoke).read_text(encoding='utf-8'));assert smoke['success']
import xml.etree.ElementTree as ET
test_result='passed by build script'
if args.tests:
 tree=ET.parse(args.tests);suites=list(tree.getroot().iter('testsuite'));test_result={k:sum(int(s.get(k,0)) for s in suites) for k in ('tests','failures','errors','skipped')}
record={'application_version':VERSION,'git_commit':subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),'built_at_utc':datetime.now(timezone.utc).isoformat(),'python':platform.python_version(),'dependencies':{name:version(name) for name in ('PySide6','PySide6-Pdf','vtk','pydantic','pyinstaller','pypdf','opencv-python-headless','rapidocr','onnxruntime')},'regression_tests':test_result,'source_changes':subprocess.check_output(['git','status','--short','--','src','scripts','assets','tests','pyproject.toml','AGENTS.md'],text=True).splitlines(),'active_executable':str(exe.resolve()),'sha256':hashlib.sha256(exe.read_bytes()).hexdigest().upper(),'distribution_bytes':sum(p.stat().st_size for p in exe.parent.rglob('*') if p.is_file()),'smoke':smoke}
Path(args.output).write_text(json.dumps(record,indent=2)+'\n',encoding='utf-8');Path('docs/active_release.json').write_text(json.dumps(record,indent=2)+'\n',encoding='utf-8')
