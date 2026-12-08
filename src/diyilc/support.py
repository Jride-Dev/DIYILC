"""Explicit, offline diagnostic and feedback export; never attaches projects."""
import json,zipfile,tempfile,os
from pathlib import Path
from .release_info import build_info
from .user_data import log_dir,validate_user_destination

def _archive(destination,entries):
    destination=validate_user_destination(destination);destination.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=destination.parent,delete=False) as stream:temporary=Path(stream.name)
    try:
        with zipfile.ZipFile(temporary,'w',compression=zipfile.ZIP_DEFLATED) as archive:
            for name,data in entries:archive.writestr(name,data)
        temporary.replace(destination)
    finally:temporary.unlink(missing_ok=True)
    return destination

def export_diagnostics(destination,selected=()):
    entries=[('system.json',json.dumps(build_info(),indent=2).encode())];total=0;folder=log_dir().resolve()
    for name in dict.fromkeys(selected):
        if Path(name).name!=name or not (name.endswith('.log') or name.startswith('application.log.')):raise ValueError('Select a diagnostic log filename')
        path=folder/name
        if path.is_symlink() or path.resolve().parent!=folder:raise ValueError('Log must remain inside the log folder')
        size=path.stat().st_size;total+=size
        if size>5_000_000 or total>20_000_000:raise ValueError('Selected logs exceed export limits')
        with path.open('rb') as stream:data=stream.read(5_000_001)
        if len(data)>5_000_000:raise ValueError('Selected log grew beyond export limits')
        entries.append(('logs/'+name,data))
    return _archive(destination,entries)

def export_feedback(destination,fields,screenshot=None,diagnostics=None):
    required=('summary','steps','expected','actual');clean={key:str(fields.get(key,'')).strip() for key in required}
    if any(not value or len(value)>20000 for value in clean.values()):raise ValueError('Complete all four fields (maximum 20,000 characters each)')
    entries=[('feedback.json',json.dumps({**clean,'application':build_info()},indent=2).encode())]
    if screenshot:
        path=Path(screenshot)
        if path.suffix.lower() not in ('.png','.jpg','.jpeg') or path.stat().st_size>10_000_000:raise ValueError('Choose a PNG/JPEG screenshot under 10 MB')
        from PySide6.QtGui import QImageReader
        reader=QImageReader(str(path))
        if bytes(reader.format()).lower() not in (b'png',b'jpeg',b'jpg'):raise ValueError('Screenshot content must be PNG or JPEG')
        size=reader.size()
        if not reader.canRead() or size.width()*size.height()>12_000_000:raise ValueError('Screenshot is invalid or exceeds 12 megapixels')
        entries.append(('screenshot'+path.suffix.lower(),path.read_bytes()))
    if diagnostics:
        path=Path(diagnostics)
        if path.suffix.lower()!='.zip' or path.stat().st_size>25_000_000 or not zipfile.is_zipfile(path):raise ValueError('Choose a diagnostics ZIP under 25 MB')
        entries.append(('diagnostics.zip',path.read_bytes()))
    return _archive(destination,entries)
