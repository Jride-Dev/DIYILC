"""Optional Blender review of original exports; run blender --background --python this_file.
Creates a development-only .blend scene under assets/source. Does not alter runtime GLBs.
"""
import bpy,json
from pathlib import Path
root=Path('F:/DIYILC');items=json.loads((root/'src/diyilc/assets/production/phase82_registry.json').read_text())['assets']
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
bpy.context.scene.unit_settings.system='METRIC';bpy.context.scene.unit_settings.length_unit='MILLIMETERS'
# glTF coordinates are meters; Blender's default meter unit is retained explicitly.
bpy.context.scene.unit_settings.scale_length=1
for i,item in enumerate(items):
 bpy.ops.import_scene.gltf(filepath=str(root/'src/diyilc/assets/production'/item['file']))
 for obj in bpy.context.selected_objects:
  obj.location.x+=(i%4)*.1;obj.location.y+=(i//4)*.1;obj['diyilc_asset_id']=item['id'];obj['verification']='Field-scoped evidence; see phase82 registry; no complete manufacturer certification'
bpy.ops.wm.save_as_mainfile(filepath=str(root/'assets/source/phase82_review.blend'))
