"""Physical VTK wires are continuous; diagram dashes/display width remain 2D-only."""
from types import SimpleNamespace
from .wire_geometry import style_key,section,length,stripe_path

def woven_surface(route,diameter,color,mappers,material='cloth'):
    """Bounded illustrative weave, not a claim of manufacturer braid pitch/count."""
    for reverse in (False,True):
        for angle in (0,180):
            style=SimpleNamespace(insulation_mm=diameter,stripe_type='spiral',stripe_width_mm=max(.04,diameter*.07),stripe_pitch_mm=max(2,diameter*2),stripe_angle_degrees=angle)
            style.stripe_handedness=-1 if reverse else 1
            path=stripe_path(route,style)
            # Limit the decorative mesh sampling independently of route length.
            step=max(1,len(path)//384);sampled=path[::step]
            if path and sampled[-1]!=path[-1]:sampled.append(path[-1])
            data=dict(insulation_mm=style.stripe_width_mm,color=color,stripe_type='none',stripe_color=color,stripe_width_mm=.02,stripe_pitch_mm=8,diagram_style='solid',display_thickness_mm=None,stripe_angle_degrees=0,dash_pattern_mm=[4,2])
            if len(sampled)>1:
                for c,mapper in mappers(tuple(sampled),style_key(SimpleNamespace(**data))):yield c,mapper,material

def stranded_surface(route,wire,mappers,material):
    if wire.strand_count!=7:
        yield from woven_surface(route,wire.conductor_mm,'#c6cbce' if material=='tinned_copper' else '#cb8b60',mappers,material)
        return
    # Documented 7-strand construction: central strand plus six surrounding strands.
    # Lay pitch is illustrative and is not a verified manufacturer parameter.
    strand=.127*92**((36-30)/39) if wire.library_id=='wire.belden.8524' else wire.conductor_mm/3
    for angle in range(0,360,60):
        style=SimpleNamespace(insulation_mm=strand*2+strand/2,stripe_type='spiral',stripe_width_mm=strand,stripe_pitch_mm=8,stripe_angle_degrees=angle)
        path=stripe_path(route,style)
        data=dict(insulation_mm=strand,color='#c3cacc',stripe_type='none',stripe_color='#ffffff',stripe_width_mm=.01,stripe_pitch_mm=8,diagram_style='solid',display_thickness_mm=None,stripe_angle_degrees=0,dash_pattern_mm=[4,2])
        if len(path)>1:
            for c,mapper in mappers(tuple(path),style_key(SimpleNamespace(**data))):yield c,mapper,material


def physical_strokes(project,wire,mappers,detailed=True):
    route=tuple(tuple(p) for p in project.wire_path(wire));total=length(route)
    if wire.insulation_material.lower()=='none':
        data=dict(style_key(wire));data.update(insulation_mm=wire.conductor_mm,color='#b8c2c6' if 'tin' in wire.material else '#bb784d',stripe_type='none',diagram_style='solid',display_thickness_mm=None)
        for color,mapper in mappers(route,style_key(SimpleNamespace(**data))):yield color,mapper,'tinned_copper' if 'tin' in wire.material else 'copper'
        if detailed and wire.construction=='stranded':yield from stranded_surface(route,wire,mappers,'tinned_copper' if 'tin' in wire.material else 'copper')
        return
    start=min(wire.stripped_start_mm,total);end=max(start,total-wire.stripped_end_mm)
    data=dict(style_key(wire));data.update(diagram_style='solid',display_thickness_mm=None)
    style=SimpleNamespace(**data)
    if end>start:
        path=tuple(tuple(p) for p in section(route,start,end))
        material={'cloth':'cloth','silicone':'silicone'}.get(wire.insulation_material.lower(),'pvc')
        for color,mapper in mappers(path,style_key(style)):yield color,mapper,material
        if detailed and material=='cloth':
            shade='#'+''.join(f'{min(255,int(wire.color[i:i+2],16)+28):02x}' for i in (1,3,5))
            yield from woven_surface(path,wire.insulation_mm,shade,mappers)
    bare=dict(data);bare.update(insulation_mm=wire.conductor_mm,color='#b8c2c6' if 'tin' in wire.material else '#bb784d',stripe_type='none')
    if detailed and wire.library_id=='wire.belden.8524' and wire.strand_count==7:bare['insulation_mm']=.127*92**((36-30)/39)
    for lo,hi in ((0,start),(end,total)):
        if hi>lo:
            path=tuple(tuple(p) for p in section(route,lo,hi))
            material='tinned_copper' if 'tin' in wire.material else 'copper'
            for color,mapper in mappers(path,style_key(SimpleNamespace(**bare))):yield color,mapper,material
            if detailed and wire.construction=='stranded':yield from stranded_surface(path,wire,mappers,material)

def cable_strokes(project,cable,mappers,detailed=True):
    route=tuple(project.cable_path(cable))
    if len(route)<2 or cable.jacket_diameter_mm is None:return
    diameter=cable.jacket_diameter_mm
    data=dict(insulation_mm=diameter,color=cable.jacket_color,stripe_type='none',stripe_color='#ffffff',stripe_width_mm=.1,stripe_pitch_mm=8,diagram_style='solid',display_thickness_mm=None,stripe_angle_degrees=0,dash_pattern_mm=[4,2])
    braided=cable.kind=='braided'
    material='braid' if braided else {'cloth':'cloth','silicone':'silicone'}.get(cable.jacket_material.lower(),'pvc')
    if cable.jacket_material.lower()!='none' or braided:
        if braided:data.update(insulation_mm=diameter*.94,color='#788389')
        for color,mapper in mappers(route,style_key(SimpleNamespace(**data))):yield color,mapper,material
    if detailed and (braided or material=='cloth'):
        yield from woven_surface(route,diameter,'#c0c8cc' if braided else '#57534c',mappers,'braid' if braided else 'cloth')
