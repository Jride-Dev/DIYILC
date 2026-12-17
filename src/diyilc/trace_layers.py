"""Separate legible CAD strokes from annotations. Color never determines a net."""
import base64
import math
import re


def cad_layer(document, components, texts, stroke, sx, sy):
    import cv2
    import numpy as np
    bodies = [c.evidence.get("recognition_evidence",{}).get("geometry") or {} for c in components]
    if sum(body.get("layer")=="chromatic layer 0" for body in bodies)<3:
        return None, []
    image = cv2.imdecode(np.frombuffer(base64.b64decode(document["original_png"]),np.uint8),1)
    b,g,r = cv2.split(image.astype("int16"))
    symbol = ((r-g>40)&(r-b>40)).astype("uint8")
    lines = ((g-r>24)&(g-b>24)).astype("uint8")
    span = max(10,round(stroke*10))
    if not any(cv2.morphologyEx(lines,cv2.MORPH_OPEN,np.ones(kernel,np.uint8)).any()
               for kernel in ((1,span),(span,1))):
        return None, []
    count,ids,stats,_ = cv2.connectedComponentsWithStats(symbol)
    keep = np.maximum(stats[:,2],stats[:,3]) >= 8*stroke
    keep[0] = False
    mask = (lines | keep[ids].astype("uint8"))*255
    # Retain blended boundary pixels only where both stroke layers are present.
    kernel = np.ones((5,5),np.uint8)
    blend = (cv2.dilate(lines,kernel)>0)&(cv2.dilate(symbol,kernel)>0)
    mask[blend & (np.maximum(r,g)-b>18) & (b<190)] = 255
    anchors = []
    # Printed references require a separate ground triangle or power arrow with
    # a projecting stem touching the conductor layer. Never snap text to a pin.
    for x,y,w,h,area in stats[1:2000]:
        if not (stroke*6<=min(w,h) and max(w,h)<=stroke*24 and .5<w/h<1.65):
            continue
        roi = symbol[y:y+h,x:x+w]
        for t in texts:
            name = t["text"].strip()
            if name not in ("GND","AGND","PGND","DGND") and not re.fullmatch(r"[+-]\d+(?:\.\d+)?V",name):
                continue
            if not t.get("bounds") or t.get("method","").startswith("local "):
                continue
            a,bx,tw,th = t["bounds"]
            ground = name.endswith("GND")
            gap = bx-(y+h)*sy if ground else y*sy-bx-th
            if abs(a+tw/2-(x+w/2)*sx)>w*sx*.45 or not -th*.3<gap<th*1.6:
                continue
            oriented = roi if ground else roi[::-1]
            if oriented[:max(1,h//4)].sum(1).max()>w*.32:
                continue
            if ground and oriented.sum(1).max()<w*.7:
                continue
            if not ground and oriented[-h//2:].sum(1).max()<3:
                continue
            px,py = int(x+w//2),int(y if ground else y+h-1)
            radius = max(2,round(stroke*1.5))
            if lines[max(0,py-radius):py+radius+1,max(0,px-radius):px+radius+1].any():
                anchors.append(((px,py),name,dict(t,symbol_bounds=[float(x*sx),float(y*sy),float(w*sx),float(h*sy)])))
    return mask,anchors


def lead_exit(c,p,sx,sy,stroke):
    """Project a body contact onto the mask boundary along its observed axis."""
    x,y,w,h = c.evidence.get("body_bounds",c.bounds)
    u,v = p
    if min(w,h)<=0:
        return u/sx,v/sy
    dx,dy = (u-x)/w,(v-y)/h
    if c.kind in ("resistor","capacitor","polarized_capacitor","potentiometer"):
        vertical = (w<h) == (c.kind in ("resistor","potentiometer"))
        if c.kind=="potentiometer" and abs(dy-.5)<.2:
            return u/sx,v/sy
        if vertical:
            return (x+w/2)/sx,(y+(h if dy>.5 else 0))/sy
        return (x+(w if dx>.5 else 0))/sx,(y+h/2)/sy
    if c.evidence.get("expected_source_functions") and .12<dx<.88:
        return u/sx,(y+(h if dy>.5 else 0))/sy
    return u/sx,v/sy


def contact(c,p,q,ink,sx,sy,stroke):
    """Require an unbroken run of actual ink through the removed symbol margin."""
    import cv2
    import numpy as np
    x,y,w,h = c.bounds
    px,py = p
    u,v = q
    pad = stroke*3.25
    if c.kind in ("capacitor","polarized_capacitor"):
        pad += stroke*(3.6 if c.kind=="polarized_capacitor" else 2)
    if c.kind=="resistor":
        pad += min(w/sx,h/sy)*.55
    if math.dist(p,q)>pad:
        return False
    # Reject a transverse stroke on the wrong side of the terminal.
    if c.kind in ("capacitor","polarized_capacitor","resistor","potentiometer"):
        horizontal = (w>h)==(c.kind in ("resistor","potentiometer"))
        if c.kind=="potentiometer" and abs(py*sy-y-h/2)<h*.2:
            horizontal = True
        delta = (u-px) if horizontal else (v-py)
        side = (px*sx-x-w/2) if horizontal else (py*sy-y-h/2)
        corner = c.kind=="resistor" and abs(delta)<=stroke*1.5
        if not corner and (delta*side < -stroke*abs(side) or abs(v-py if horizontal else u-px)>stroke*1.7):
            return False
    left,top = max(0,int(min(px,u)-2)),max(0,int(min(py,v)-2))
    region = ink[top:int(max(py,v)+3),left:int(max(px,u)+3)]
    if region.size==0:
        return False
    _,ids = cv2.connectedComponents(region)
    label = ids[round(v)-top,round(u)-left]
    radius = round(2.5*stroke) if c.kind=="polarized_capacitor" else 2
    return bool(label and np.any(ids[max(0,round(py)-top-radius):round(py)-top+radius+1,
                                     max(0,round(px)-left-radius):round(px)-left+radius+1]==label))


def anchored_labels(anchors,routes,union,attachments,ambiguous,stroke):
    assignments = {}
    for point,name,proof in anchors:
        roots = {union.find(i) for i,r in enumerate(routes) if i not in ambiguous and
                 any(math.dist(point,q)<=stroke*1.75 for q in r)}
        if len(roots)!=1:
            continue
        root = roots.pop()
        if not attachments.get(root):
            continue
        assignments.setdefault(root,{})[name] = proof
    return assignments
