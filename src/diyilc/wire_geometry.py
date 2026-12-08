"""Shared millimeter wire paths, physical stripe geometry and diagram stroke segmentation."""
import math


def length(path):
    return sum(math.dist(a,b) for a,b in zip(path,path[1:]))


def point_at(path, distance):
    for a,b in zip(path,path[1:]):
        segment=math.dist(a,b)
        if segment and distance <= segment:
            t=max(0,distance/segment)
            return tuple(x+(y-x)*t for x,y in zip(a,b))
        distance-=segment
    return tuple(path[-1])


def section(path,start,end):
    points=[point_at(path,start)]
    distance=0
    for a,b in zip(path,path[1:]):
        distance+=math.dist(a,b)
        if start < distance < end:
            points.append(tuple(b))
    points.append(point_at(path,end))
    return points


def dash_pattern(wire):
    if wire.diagram_style=='solid': return None
    if wire.diagram_style=='dashed': return [4,2]
    if wire.diagram_style=='dotted': return [max(.25,wire.insulation_mm*.25),max(1,wire.insulation_mm*1.5)]
    return wire.dash_pattern_mm


def diagram_segments(path,wire):
    pattern=dash_pattern(wire)
    if pattern is None: return [path]
    end=length(path)
    position=0; index=0; segments=[]
    while position < end:
        nxt=min(end,position+pattern[index%len(pattern)])
        if index%2==0: segments.append(section(path,position,nxt))
        position=nxt;index+=1
        if index > 20000: raise ValueError('Wire dash pattern exceeds rendering budget')
    return segments


def stripe_path(path,wire):
    if wire.stripe_type=='none': return []
    total=length(path)
    count=min(4096,max(2,math.ceil(total/min(wire.stripe_pitch_mm/16,1))))
    result=[]
    for index in range(count+1):
        distance=total*index/count
        center=point_at(path,distance)
        before=point_at(path,max(0,distance-.02));after=point_at(path,min(total,distance+.02))
        tangent=[b-a for a,b in zip(before,after)]
        norm=math.sqrt(sum(x*x for x in tangent))
        if norm==0: continue
        tangent=[x/norm for x in tangent]
        reference=(0,0,1) if abs(tangent[2])<.95 else (0,1,0)
        normal=(tangent[1]*reference[2]-tangent[2]*reference[1],
                tangent[2]*reference[0]-tangent[0]*reference[2],
                tangent[0]*reference[1]-tangent[1]*reference[0])
        norm=math.sqrt(sum(x*x for x in normal));normal=[x/norm for x in normal]
        binormal=(tangent[1]*normal[2]-tangent[2]*normal[1],tangent[2]*normal[0]-tangent[0]*normal[2],tangent[0]*normal[1]-tangent[1]*normal[0])
        phase=distance/wire.stripe_pitch_mm*math.tau*getattr(wire,'stripe_handedness',1)+math.radians(getattr(wire,"stripe_angle_degrees",60)-60) if wire.stripe_type=='spiral' else math.radians(getattr(wire,"stripe_angle_degrees",60))
        radius=max(0,wire.insulation_mm/2-wire.stripe_width_mm/4)
        result.append(tuple(c+radius*(math.cos(phase)*n+math.sin(phase)*b) for c,n,b in zip(center,normal,binormal)))
    return result


def strokes(path,wire):
    """Display dash clipping affects both base and stripe; physical stripe type stays independent."""
    display=getattr(wire,"display_thickness_mm",None)
    if display:
        data={name:getattr(wire,name) for name,_ in style_key(wire)}
        data["insulation_mm"]=display
        data["stripe_width_mm"]=wire.stripe_width_mm*display/wire.insulation_mm
        wire=SimpleNamespace(**data)
    segments=diagram_segments(path,wire)
    for segment in segments:
        yield segment,wire.insulation_mm,wire.color
    stripe=stripe_path(path,wire)
    if stripe:
        if wire.diagram_style=='solid':
            yield stripe,wire.stripe_width_mm,wire.stripe_color
        else:
            # Map shared arc-distance dash ranges onto the original path's stripe sampling.
            total=length(path);pattern=dash_pattern(wire);offset=0;index=0
            while offset<total:
                end=min(total,offset+pattern[index%len(pattern)])
                if index%2==0:
                    lo=round(offset/total*(len(stripe)-1));hi=round(end/total*(len(stripe)-1))
                    if hi>lo: yield stripe[lo:hi+1],wire.stripe_width_mm,wire.stripe_color
                offset=end;index+=1
                if index>20000: raise ValueError('Wire dash pattern exceeds rendering budget')


def style_key(wire):
    fields=('insulation_mm','color','stripe_type','stripe_color','stripe_width_mm','stripe_pitch_mm','diagram_style','display_thickness_mm','stripe_angle_degrees')
    return tuple((field,getattr(wire,field)) for field in fields)+(('dash_pattern_mm',tuple(wire.dash_pattern_mm)),)


from functools import lru_cache
from types import SimpleNamespace


@lru_cache(maxsize=64)
def cached_strokes(path,style):
    wire=SimpleNamespace(**dict(style))
    return tuple((tuple(tuple(p) for p in points),diameter,color) for points,diameter,color in strokes(path,wire))


def render_strokes(path,wire):
    return cached_strokes(tuple(tuple(p) for p in path),style_key(wire))
