"""One public version authority, and immutable metadata embedded at freeze time."""
import json,platform,sys,subprocess,re
from functools import lru_cache
from pathlib import Path
from importlib.metadata import version,PackageNotFoundError
from . import VERSION

def version_fields():
    match=re.fullmatch(r'(\d+)\.(\d+)\.(\d+)(?:-(alpha|beta|rc)\.(\d+))?',VERSION)
    if not match:raise ValueError('Unsupported release version')
    major,minor,patch=map(int,match.group(1,2,3));stage=match[4];revision=int(match[5] or 0)
    if max(major,minor,patch,revision)>999:raise ValueError('Version field exceeds supported range')
    return {'version':VERSION,'windows_version':f'{major}.{minor}.{patch}.{revision}','release_order':major*100_000_000+minor*1_000_000+patch*10_000+{'alpha':1,'beta':2,'rc':3,None:4}[stage]*1000+revision}

@lru_cache(maxsize=1)
def build_info():
    metadata={};frozen=getattr(sys,'frozen',False)
    if frozen:
        path=Path(sys._MEIPASS)/'build_info.json'
        if path.exists() and path.stat().st_size<64000:metadata=json.loads(path.read_text(encoding='utf-8'))
    else:
        try:metadata['source_commit']=subprocess.check_output(['git','rev-parse','HEAD'],cwd=Path(__file__).resolve().parents[2],text=True,timeout=2,creationflags=0x08000000 if sys.platform=='win32' else 0).strip()
        except (OSError,subprocess.SubprocessError):metadata['source_commit']='unavailable'
    deps={}
    for name in ('PySide6','vtk','rapidocr','onnxruntime'):
        try:deps[name]=version(name)
        except PackageNotFoundError:deps[name]='unavailable'
    installed=frozen and (Path(sys.executable).parent/'installation.json').is_file()
    return {**metadata,'application_version':VERSION,'build_version_matches':metadata.get('application_version',VERSION)==VERSION,'source_commit':metadata.get('source_commit','unavailable'),'build_date_utc':metadata.get('build_date_utc','development'),'platform':platform.platform(),'python':platform.python_version(),'dependencies':deps,'package_format':'Inno Setup per-machine / PyInstaller onedir' if installed else 'PyInstaller onedir' if frozen else 'Python source','signing_status':metadata.get('signing_status','unsigned')}
