"""Generate transient freeze metadata; never edits the authoritative version."""
import json,subprocess,sys
from pathlib import Path
from datetime import datetime,timezone
from diyilc.release_info import version_fields
from PyInstaller.utils.win32.versioninfo import VSVersionInfo,FixedFileInfo,StringFileInfo,StringTable,StringStruct,VarFileInfo,VarStruct

root=Path(__file__).resolve().parents[1];output=root/'build';output.mkdir(exist_ok=True)
fields=version_fields();info={'application_version':fields['version'],'source_commit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip(),'build_date_utc':datetime.now(timezone.utc).isoformat(),'package_format':'PyInstaller onedir','signing_status':'unsigned'}
(output/'build_info.json').write_text(json.dumps(info,indent=2)+'\n')
numeric=tuple(map(int,fields['windows_version'].split('.')))
resource=VSVersionInfo(ffi=FixedFileInfo(filevers=numeric,prodvers=numeric,mask=0x3f,flags=2,OS=0x40004,fileType=1,subtype=0,date=(0,0)),kids=[StringFileInfo([StringTable('040904B0',[StringStruct(k,v) for k,v in {'CompanyName':'Jride-Dev','FileDescription':'DIYILC instrument electronics layout editor','FileVersion':fields['version'],'ProductVersion':fields['version'],'ProductName':'DIYILC Beta','OriginalFilename':'DIYILC.exe'}.items()])]),VarFileInfo([VarStruct('Translation',[1033,1200])])])
(output/'windows_version.txt').write_text(str(resource),encoding='utf-8')
