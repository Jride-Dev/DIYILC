"""Original assembly tessellations to linear-color GLB, mm source to meter storage."""
import sys,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'src'))
import export_glb as e
from diyilc.phase83_specs import recipes
e.PALETTE.update({'pickup_black':('#17191c',0,.48),'cream_plastic':('#d6ccb0',0,.48),'grey_fiber':('#38383b',0,.86),'coil_wrap':('#242024',0,.88),'epoxy_black':('#242329',0,.73),'nickel_cover':('#b6b8ac',1,.28),'chrome_cover':('#b9c9d1',1,.16),'pole_nickel':('#9da4aa',.92,.32),'dark_pole':('#2c3034',.7,.48),'braid_silver':('#b1b8b8',.9,.52),'cloth_cream':('#c6be9f',0,.93),'lead_red':('#aa3331',0,.6),'lead_black':('#191b20',0,.6),'lead_white':('#d7d2c6',0,.7),'lead_green':('#2a6d4c',0,.65)})
data={a['id']:a for a in json.loads((ROOT/'build/modeling/phase83_meshes.json').read_text())};assets=[]
for r in recipes():
    if r['id'] not in data:continue
    model=data[r['id']];a=e.export({**model,'id':'phase83.'+r['id']},linearize_colors=True,triangle_budget=35000,preserve_creases=True);a.update(r)
    a.update(source_file='assets/source/phase83.'+r['id']+'.FCStd',id=r['id'],thumbnail='phase83.'+r['id']+'.png',batch='phase83',verification='PARTIAL_FIELD_EVIDENCE; PROVISIONAL_FINE_GEOMETRY',coordinate_system=dict(units='mm',origin='XY cover center, underside z=0; split pair uses assembly center',forward='-Y',rotation='intrinsic X/Y/Z, Component.transform',mounting_plane='underside z=0; specific cover/bushing mounting surfaces in part bounds'),license='Original DIYILC CAD; third-party drawings and photos linked only')
    a['part_bounds_mm']={p['name']:[f(v[i] for v in p['vertices_mm']) for i,f in ((0,min),(0,max),(1,min),(1,max),(2,min),(2,max))] for p in model['parts']}
    assets.append(a);print(a['id'],a['triangles'],a['bytes'],flush=True)
assert len({a['geometry_hash'] for a in assets})==len(assets)
(e.OUT/'phase83_registry.json').write_text(json.dumps(dict(revision=1,source_units='mm',export_units='m',assets=assets),indent=2)+'\n',encoding='utf-8')
