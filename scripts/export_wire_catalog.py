"""Export the wire library's field-scoped evidence and provisional design defaults."""
import json
from dataclasses import asdict
from pathlib import Path
from diyilc.wire_library import wire_library,NIST,BELDEN,GAVITT
records=[]
for item in wire_library().values():
 row=asdict(item)
 if item.cable:row['cable']=item.cable.model_dump()
 records.append(row)
sources=[
 {'id':'awg_nominal','url':NIST,'type':'government_standard_reference','verified_fields':['American Wire Gauge nominal solid diameter progression'],'limitations':['Stranded bundle envelope and insulation OD are separate; no ampacity claim']},
 {'id':'belden_8524','url':BELDEN,'type':'manufacturer','verified_fields':{'awg':22,'stranding':'7x30','conductor_material':'tinned copper','insulation':'PVC','nominal_insulated_od_in':.064,'nominal_wall_in':.017,'minimum_bend_radius_mm':16},'limitations':['AWG area-equivalent diameter is not the stranded bundle envelope','Lay pitch and rendered weave are illustrative']},
 {'id':'gavitt_cloth','url':GAVITT,'type':'retailer','verification':'VERIFIED_SECONDARY_FIELDS','verified_fields':{'awg':22,'construction':'tinned stranded','nominal_outer_diameter_in':.070,'covering':'celanese and waxed braided cotton','listed_colors':['white','black','yellow','red','green']},'limitations':['No manufacturer drawing obtained','No fabric thickness, strand count or bend radius promoted']},
 {'id':'sd_sh4_color_map','url':'https://www.seymourduncan.com/images/wiring-diagrams/WD_Pickup_Color_Codes.pdf','type':'manufacturer_electrical_diagram','verified_fields':{'coil_a_start':'black','coil_a_finish':'white','coil_b_start':'green','coil_b_finish':'red','shield':'bare'},'scope':'Existing SH-4 four-conductor definition only','limitations':['No physical cable gauge/dimensions inferred','No diagram imagery redistributed','Not a universal pickup color convention']}
]
Path('docs/research/wire_sources.json').write_text(json.dumps({'reviewed_date':'2026-12-01','sources':sources,'preset_count':len(records),'presets':records,'rights':'Original procedural wire geometry; link-only third-party research.'},indent=2)+'\n',encoding='utf-8')
