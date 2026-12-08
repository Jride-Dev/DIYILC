# Developer guide

[Documentation](../README.md) · [Contributing](../../CONTRIBUTING.md) · [Publishing](publication.md)

Validated platform: Python 3.14, Windows x64. pyproject.toml permits Python >=3.12, but other combinations have not passed beta acceptance. Installed baseline: PySide6 6.12.0, PySide6-Pdf 6.12.0.140, VTK 9.7.2, OpenCV-headless 5.1.0.95, RapidOCR 3.10.0 and ONNX Runtime 1.32.0. Read pyproject.toml for dependency constraints; optional wheel compatibility must be checked.

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e '.[desktop,recognition,build]'
$env:PYTHONPATH = Join-Path $PWD 'src'
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe scripts/validate_public_docs.py
.\.venv\Scripts\python.exe -m diyilc gui
```

Recognition is optional and lazy loaded. Do not download model weights during normal startup. Preserve offline model provenance/notices. See src/diyilc/assets/recognition/model_manifest.json.

## Source map

- src/diyilc: project/electrical model, catalog, Qt desktop and VTK renderer.
- visual_ui.py, visual_review.py, visual_worker.py, net_review.py: existing visual-import architecture.
- src/diyilc/assets: production GLBs, registries, corpora and dependency notices.
- assets/source: original editable CAD.
- tests and fixtures: regressions and independent annotations; examples: demonstrations.
- scripts: build/validation/evidence; installer: Inno Setup; docs: guides/research/history.

Keep stable component/terminal IDs and schema compatibility. Reuse the existing graph; machine proposals are distinct from confirmation. Match surrounding Python conventions and avoid unrelated refactors.

## Evidence and release checks

Run focused tests for behavior changes, then the complete suite for release. Frozen beta baseline: 604 tests. UI changes need actual Qt mouse/key tests. Electrical changes need independent terminal/net oracles and false-connection checks. Geometry changes need property-level manufacturer evidence, units, original CAD and acceptance gates. Photographs establish appearance, not dimensions; recolors/value-only variants do not add geometry counts.

All Windows builds use scripts/build_windows.ps1. Stage inside build, verify assets and smoke-test candidates before replacing dist/DIYILC. Restore the working distribution on activation failure. Keep one dist/DIYILC/DIYILC.exe. See [storage policy](../BUILD_STORAGE_POLICY.md) and [beta build](../BUILD_BETA.md). Documentation changes do not require rebuilding the frozen installer.
