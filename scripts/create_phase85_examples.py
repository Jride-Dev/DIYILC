"""Regenerate portable, provisional examples from authored structured fixtures."""
from pathlib import Path
from diyilc.model import save,catalog
from diyilc.schematic_import import read_source
from diyilc.schematic_layout import generate_project,compare_source

root=Path(__file__).resolve().parents[1]/'src/diyilc/assets/schematics'
for path in sorted(root.glob('*.xml')):
    ir=read_source(path)
    if path.stem=='C_primary_booster':
        ir.components['R1'].package_choice='res-4700';ir.components['R1'].pin_map={'1':'a','2':'b'}
    project=generate_project(ir,catalog(),True,preset='amplifier' if path.stem.startswith('F') else 'guitar' if path.stem.startswith(('G','H')) else 'general')
    assert compare_source(project)['connectivity_match'];save(project,path.with_suffix('.diyilc'))
