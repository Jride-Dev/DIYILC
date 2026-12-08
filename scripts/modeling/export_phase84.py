"""New original advanced package exports; earlier batches remain byte-identical."""
import sys,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'src'))
import export_glb as e
from diyilc.phase84_specs import recipes
e.PALETTE.update({'pot_green':('#275b50',0,.6),'shaft_cream':('#c6c1a5',0,.6),'switch_black':('#202428',0,.55),'glass_epoxy':('#a79361',0,.8),'phosphor_bronze':('#b49b6d',.85,.45),'chrome':('#b9c8d0',1,.18),'aluminum':('#a4adb4',.85,.43),'film_yellow':('#d8c53a',0,.62),'film_seam':('#b2a12d',0,.7),'epoxy_end':('#786746',0,.78)})
models={a['id']:a for a in json.loads((ROOT/'build/modeling/phase84_meshes.json').read_text())};assets=[]
for r in recipes():
    if r['id'] not in models:continue
    model=models[r['id']];a=e.export({**model,'id':'phase84.'+r['id']},linearize_colors=True,triangle_budget=35000,preserve_creases=True);a.update(r)
    a.update(id=r['id'],source_file='assets/source/phase84.'+r['id']+'.FCStd',thumbnail='phase84.'+r['id']+'.png',batch='phase84',verification='PARTIAL_FIELDS; PROVISIONAL_FINE_GEOMETRY',license='Original DIYILC CAD; no third-party CAD/photos bundled',coordinate_system=dict(units='mm',origin='XY package center; z=0 at can underside / blade datum / Neutrik PCB terminal tips; extensions may lie below',forward='-Y',rotation='intrinsic X/Y/Z'))
    a['part_bounds_mm']={p['name']:[f(v[i] for v in p['vertices_mm']) for i,f in ((0,min),(0,max),(1,min),(1,max),(2,min),(2,max))] for p in model['parts']}
    assets.append(a);print(a['id'],a['triangles'],a['bytes'],flush=True)
assert len({a['geometry_hash'] for a in assets})==len(assets)
(e.OUT/'phase84_registry.json').write_text(json.dumps(dict(revision=1,source_units='mm',export_units='m',assets=assets),indent=2)+'\n')
