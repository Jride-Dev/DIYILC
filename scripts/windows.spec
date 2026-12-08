# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_data_files,copy_metadata
from pathlib import Path
root = Path(SPECPATH).parent

datas = []
datas += collect_data_files('diyilc')
datas += collect_data_files('rapidocr')
for dependency in ('PySide6','vtk','rapidocr','onnxruntime'):
    datas += copy_metadata(dependency)
datas += [(str(root/'build/build_info.json'),'.')]
datas += [(str(path),'docs/beta') for path in (root/'docs/beta').glob('*.md')]


a = Analysis(
    [str(root / 'scripts' / 'launcher.py')],
    pathex=[str(root / 'src')],
    binaries=[],
    datas=datas,
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    # tqdm.gui references plotting only inside its unused GUI constructor.
    # OCR uses local arrays and no plotting/progress window.
    excludes=['matplotlib'],
    noarchive=False,
    optimize=0,
)
# Windows provides the unversioned ICU API used by Qt. A host PATH may contain
# an incompatible third-party icuuc.dll (e.g. Poppler's version-suffixed exports).
# Do not shadow the operating system's ICU forwarder inside the frozen app.
a.binaries = [entry for entry in a.binaries if entry[0].lower() != 'icuuc.dll']
# The importer uses imgproc only. Do not ship OpenCV's optional 41 MB video backend.
a.binaries = [entry for entry in a.binaries if not Path(entry[0]).name.lower().startswith('opencv_videoio_ffmpeg')]
a.datas = [entry for entry in a.datas if not Path(entry[0]).name.lower().startswith('opencv_videoio_ffmpeg')]
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='DIYILC',
    icon=str(root/'src/diyilc/assets/branding/DIYILC.ico'),
    version=str(root/'build/windows_version.txt'),
    uac_admin=False,
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='DIYILC',
)
