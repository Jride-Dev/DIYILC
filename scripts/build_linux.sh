#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
python3 -m venv .venv
. .venv/bin/activate
python -m pip install '.[desktop,build]'
python -m pytest
python -m PyInstaller --noconfirm --clean --windowed --onedir --name DIYILC --collect-data diyilc scripts/launcher.py
printf '%s\n' "$PWD/dist/DIYILC/DIYILC"
