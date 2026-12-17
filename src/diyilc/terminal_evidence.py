"""Raster evidence only. All coordinates stored in the original page frame."""
import base64
import math
import re

LM386 = dict(zip("12345678", ("gain", "inverting_input", "non_inverting_input",
                              "ground", "output", "positive_supply", "bypass", "gain")))
PASSIVE = {"capacitor", "polarized_capacitor", "resistor"}


def polarity(pins, marks):
    """Project each mark on the lead axis. Central or contradictory marks abstain."""
    if len(pins) != 2 or not marks:
        return {}
    a, b = pins
    x, y = pins[a]
    dx, dy = pins[b][0]-x, pins[b][1]-y
    norm = dx*dx + dy*dy
    if not norm:
        return {}
    projections = [((u-x)*dx + (v-y)*dy)/norm for u,v in marks]
    if max(projections) < .35:
        return {a:"positive", b:"negative"}
    if min(projections) > .65:
        return {b:"positive", a:"negative"}
    return {}


def pin_digits(mask, box, sx, sy):
    """Read detached horizontal and quarter-turn glyphs around a triangle."""
    import cv2
    import numpy as np
    x,y,w,h = box
    size = min(w,h)
    left,top = max(0,int((x-size*.35)/sx)),max(0,int((y-size*.35)/sy))
    roi = mask[top:int((y+h+size*.35)/sy),left:int((x+w+size*.35)/sx)]

    def normalized(image):
        u,v,a,b = cv2.boundingRect(image)
        return cv2.resize(image[v:v+b,u:u+a].astype("float32"), (16,24))

    templates = {}
    for number in LM386:
        glyph = np.zeros((50,50),np.uint8)
        cv2.putText(glyph,number,(3,39),0,1.4,1,3)
        templates[number] = normalized(glyph)
    for u,v,a,b,_ in cv2.connectedComponentsWithStats(roi)[2][1:256]:
        if not (.10*size < max(a*sx,b*sy) < .21*size and .43 < min(a,b)/max(a,b) < .86):
            continue
        glyph = roi[v:v+b,u:u+a]
        if a>b:
            glyph = np.rot90(glyph,-1)
        norm = normalized(glyph)
        holes = len(cv2.findContours(glyph,cv2.RETR_LIST,cv2.CHAIN_APPROX_SIMPLE)[0])-1
        scores = sorted((float(np.mean(abs(norm-template))) +
                         (.12 if number=="5" and holes or number=="6" and not holes else 0), number)
                        for number,template in templates.items())
        if scores[0][0] < .38 and scores[1][0]-scores[0][0] > .018:
            yield scores[0][1], ((left+u+a/2)*sx,(top+v+b/2)*sy), bool(a>b), scores[0][0]


def map_amplifier(c, body, mask, sx, sy):
    c.evidence["expected_source_functions"] = LM386.copy()
    # Missing pins remain inventory entries, never phantom connection coordinates.
    for pin in c.pins:
        if pin in LM386:
            c.functions[pin] = LM386[pin]
    if body.get("method") != "closed triangular amplifier body" or len(c.pins)!=8:
        return
    x,y,w,h = c.bounds
    digits = list(pin_digits(mask,c.bounds,sx,sy))
    mapped = {}
    proof = []
    for old,(px,py) in c.pins.items():
        vertical = x+.12*w < px < x+.88*w
        choices = []
        for number,(u,v),rotated,error in digits:
            if rotated != vertical:
                continue
            # Digits sit beside an outgoing lead, outside the symbol.
            if vertical:
                along = (v-py)*(1 if py>y+h/2 else -1)
                offset = abs(u-px)
            else:
                along = (u-px)*(1 if px>x+w/2 else -1)
                offset = abs(v-py)
            if .04*h < along < .52*h and offset < .145*w:
                choices.append((offset,number,u,v,error))
        if not choices:
            return
        _,number,u,v,error = min(choices)
        if number in mapped:
            return
        mapped[number] = (px,py)
        proof.append(dict(id=number,position=(px,py),glyph_center=(u,v),
                          template_error=error,method="detached pin digit beside observed lead"))
    if set(mapped)==set(LM386):
        if any(k.isdigit() and mapped.get(k)!=p for k,p in c.pins.items()):
            c.unresolved.append("Check conflicting OCR pin position against the eight individual digits")
        c.evidence["initial_terminals"] = c.evidence["terminal_proposals"]
        c.pins,c.functions = mapped,LM386.copy()
        c.evidence["terminal_proposals"] = c.evidence["recognition_evidence"]["terminals"] = proof


def repeated_value(c, donors, gray, sx, sy):
    """Recover an omitted duplicate only from a matching visible text patch."""
    import cv2
    x,y,w,h = c.bounds
    hits = {}
    for other in donors[:60]:
        if other.kind!=c.kind or not other.value:
            continue
        token = other.evidence["recognition_evidence"].get("value") or {}
        if not token.get("bounds") or token.get("template_source"):
            continue
        a,b,tw,th = token["bounds"]
        u,v = other.bounds[:2]
        tx,ty = x+a-u,y+b-v
        if math.dist((a,b),(tx,ty)) < tw or min(tw/sx,th/sy)<8:
            continue
        patch = gray[round(b/sy):round((b+th)/sy),round(a/sx):round((a+tw)/sx)]
        i,j = max(0,round((tx-th*.6)/sx)),max(0,round((ty-th*.6)/sy))
        area = gray[j:round((ty+th*1.6)/sy),i:round((tx+tw+th*.6)/sx)]
        if min(patch.shape)<8 or patch.std()<12 or any(p>q for p,q in zip(patch.shape,area.shape)):
            continue
        _,score,_,(dx,dy) = cv2.minMaxLoc(cv2.matchTemplate(area,patch,cv2.TM_CCOEFF_NORMED))
        if score>.89:
            hits[other.value] = dict(text=other.value,template_source=other.id,similarity=score,
                                     bounds=((i+dx)*sx,(j+dy)*sy,tw,th))
    if len(hits)==1:
        c.value,proof = hits.popitem()
        c.evidence["recognition_evidence"]["value"] = proof
        c.unresolved=[s for s in c.unresolved if s!="Value/part ownership unresolved"]
        c.unresolved.append("Check repeated value against matching printed text")


def enrich(document, components):
    import cv2
    import numpy as np
    if not components:
        return
    image = cv2.imdecode(np.frombuffer(base64.b64decode(document["original_png"]),np.uint8),1)
    sx,sy = document["width"]/image.shape[1],document["height"]/image.shape[0]
    gray = cv2.cvtColor(image,cv2.COLOR_BGR2GRAY)
    for c in components:
        body = c.evidence["recognition_evidence"]["geometry"] or {}
        if c.kind=="polarized_capacitor":
            c.functions = polarity(c.pins,body.get("polarity_marks")) or dict.fromkeys(c.pins,"unknown")
            if "positive" not in c.functions.values():
                c.unresolved.append("Check which plate has the positive mark")
        if c.kind in PASSIVE and not c.value and body:
            repeated_value(c,components,gray,sx,sy)
        if c.kind in ("ic","opamp","audio_amplifier") and re.fullmatch("LM386",c.value,re.I):
            mask = (gray<165).astype("uint8")
            if body.get("layer")=="chromatic layer 0":
                mask = (image[:,:,2].astype("int16")-image[:,:,1]>40).astype("uint8")
            map_amplifier(c,body,mask,sx,sy)


def find_controls(document,components,texts):
    """A third, projecting wiper and a taper marking distinguish a vertical pot."""
    import cv2
    import numpy as np
    values = [t for t in texts if re.fullmatch(r"\d+(?:\.\d+)?[KkM][ABC]",t["text"])]
    if not values:
        return
    gray = cv2.imdecode(np.frombuffer(base64.b64decode(document["original_png"]),np.uint8),0)
    sx,sy = document["width"]/gray.shape[1], document["height"]/gray.shape[0]
    for c in components:
        x,y,w,h = c.bounds
        if c.reference or c.kind!="resistor" or h<2*w:
            continue
        def near(t):
            return math.dist(t["position"],(x,y+h/2))<1.3*h
        names = [t for t in texts if near(t) and t["text"].lower() in ("gain","volume","tone","level")]
        choices = [t for t in values if near(t)]
        if len(names)!=1 or len(choices)!=1:
            continue
        # Require a filled triangular arrow beside the track and its outgoing line.
        left,top = round((x+w)/sx),round((y+h*.3)/sy)
        crop = gray[top:round((y+h*.7)/sy),left:round((x+w+h*.65)/sx)]
        if not crop.size:
            continue
        contours,_ = cv2.findContours((crop<170).astype("uint8"),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
        arrows = []
        for contour in contours:
            hull = cv2.convexHull(contour)
            a,b,r,s = cv2.boundingRect(hull)
            if r>h*.28/sx and s>h*.10/sy and a<w*.4/sx and cv2.contourArea(contour)>r*s*.14:
                arrows.append(((left+a+r-1)*sx,(top+b+s/2)*sy))
        if len(arrows)!=1:
            continue
        c.kind="potentiometer"
        c.reference=names[0]["text"]
        c.value=choices[0]["text"]
        c.pins={"end_a":(x+w/2,y),"wiper":arrows[0],"end_b":(x+w/2,y+h)}
        c.functions={"end_a":"passive","wiper":"wiper","end_b":"passive"}
        c.evidence["control_legend"]=[names[0],choices[0]]
        c.evidence["terminal_proposals"]=[dict(id=k,position=p,method="track and side arrow") for k,p in c.pins.items()]
        c.unresolved=["Control legend used as provisional reference. Check the wiper and taper."]
