"""Optimize twelve new originals without replacing the accepted six reference assets."""
import sys,json,os
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'src'))
import export_glb as exporter
exporter.PALETTE['dark_blade_finish']=('#171719',.1,.8)
from diyilc.phase82_specs import recipes
exporter.PALETTE.update({'satin_nickel':('#aeb6bd',.9,.43),'orange_polyester':('#d66719',0,.46),'ceramic_coat':('#bc8b52',0,.7),'aged_phenolic':('#3e3328',0,.84),'carbon_composition':('#604b3b',0,.83),'metal_film_coat':('#6b9ab0',0,.62),'bobbin_black':('#15181c',0,.46),'coil_tape':('#252325',0,.86),'dark_steel':('#42464a',.85,.4),'glass_epoxy':('#a18d58',0,.8),'phosphor_bronze':('#b59f78',.8,.42),'solder':('#b4bdc4',.9,.4)})
data=json.loads((ROOT/'build/modeling/phase82_meshes.json').read_text(encoding='utf-8'));models={r['id']:r for r in data};selected=os.environ.get('DIYILC_MODEL_FILTER');path=exporter.OUT/'phase82_registry.json';assets=json.loads(path.read_text())['assets'] if selected and path.exists() else []
for recipe in recipes():
 key=recipe['id']
 if selected and key!=selected:continue
 item=exporter.export({**models[key],'id':'phase82.'+key},linearize_colors=True,triangle_budget=60000);item.update(recipe)
 item['part_bounds_mm']={p['name']:[f(v[i] for v in p['vertices_mm']) for i,f in ((0,min),(0,max),(1,min),(1,max),(2,min),(2,max))] for p in models[key]['parts']}
 item.update(id=key,thumbnail='phase82.'+key+'.png',batch='phase82',source_file='assets/source/phase82.'+key+'.FCStd',verification='PARTIAL_FIELD_EVIDENCE; PROVISIONAL_SMALL_GEOMETRY',license='Original DIYILC CAD; external reference images and CAD are not bundled',coordinate_system={'units':'mm','origin':'XY package center at bottom z=0 unless explicit local terminal extends below','forward':'-Y','rotation':'right handed intrinsic roll X, pitch Y, yaw Z; same Component.transform as existing models','mounting_plane_z_mm':recipe['body_dimensions_mm'][2] if key.startswith(('potentiometer','switch')) else 0})
 assets=[a for a in assets if a['id']!=key];assets.append(item);print(key,item['triangles'],item['bytes'],flush=True)
assets.sort(key=lambda a:[r['id'] for r in recipes()].index(a['id']))
assert len(assets)==12 and len({a['geometry_hash'] for a in assets})==12
(exporter.OUT/'phase82_registry.json').write_text(json.dumps({'revision':1,'source_units':'mm','export_units':'m','assets':assets},indent=2)+'\n',encoding='utf-8')
