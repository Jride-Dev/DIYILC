"""User-owned settings and local data, never an installed application directory."""
import json,os,sys,tempfile
from pathlib import Path

def config_dir():return Path(os.environ.get('APPDATA',str(Path.home()/'.config')))/'DIYILC'
def local_dir():return Path(os.environ.get('LOCALAPPDATA',str(Path.home()/'.local/share')))/'DIYILC'
def log_dir():return local_dir()/'logs'
def preferences():
    path=config_dir()/'preferences.json'
    if not path.exists():return {}
    if path.stat().st_size>64000:raise ValueError('Preferences exceed 64 KB; existing settings were preserved')
    value=json.loads(path.read_text(encoding='utf-8-sig'))
    if not isinstance(value,dict):raise ValueError('Preferences must be an object; existing settings were preserved')
    return value
def set_preference(key,value):
    data=preferences();data[key]=value;payload=json.dumps(data,ensure_ascii=False)
    if len(payload.encode('utf-8'))>64000:raise ValueError('Updated preferences exceed 64 KB; existing settings were preserved')
    folder=config_dir();folder.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=folder,delete=False) as stream:stream.write(payload);temporary=Path(stream.name)
    try:temporary.replace(folder/'preferences.json')
    finally:temporary.unlink(missing_ok=True)
def validate_user_destination(path):
    path=Path(path).resolve()
    roots=[]
    if getattr(sys,'frozen',False):roots.append(Path(sys.executable).resolve().parent)
    roots.extend(Path(os.environ[key]).resolve() for key in ('ProgramFiles','ProgramFiles(x86)') if os.environ.get(key))
    if any(path==root or root in path.parents for root in roots):raise ValueError('Choose a user folder outside the application installation, such as Documents')
    return path
