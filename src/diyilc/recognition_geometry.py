"""Independent raster symbol evidence in reversible original-source coordinates.

No reference/value input, electrical graph mutation, or manufacturer pin assumptions.
Chromatic layers are geometric evidence only: no color is assigned an electrical role.
"""
import base64
import math


def detect_geometry(document):
    import cv2
    import numpy as np
    image = cv2.imdecode(np.frombuffer(base64.b64decode(document['original_png']), np.uint8), cv2.IMREAD_COLOR)
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    ink = (gray < 205).astype(np.uint8) * 255
    sx, sy = document['width'] / image.shape[1], document['height'] / image.shape[0]
    distance = cv2.distanceTransform(ink, cv2.DIST_L2, 3)
    thickness = max(1., float(np.median(distance[distance > 0])) * 1.5)
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    chromatic = (hsv[:, :, 1] > 80) & (gray < 225)
    layers = [('all visible ink', ink)]
    for group in range(6):
        # Circular hue grouping joins the two red ends of the hue wheel.
        mask = (chromatic & (((hsv[:, :, 0].astype(int) + 15) % 180) // 30 == group)).astype(np.uint8) * 255
        if np.count_nonzero(mask) > 30:
            layers.append(('chromatic layer ' + str(group), mask))
    if len(layers)>1:
        layers.append(('achromatic stroke layer',((ink>0)&~chromatic).astype(np.uint8)*255))
    bodies, observations = [], []

    def cross(a, b):return float(a[0]*b[1]-a[1]*b[0])

    def box(points):
        p = np.asarray(points, dtype=float).reshape(-1, 2)
        lo, hi = p.min(axis=0), p.max(axis=0)
        return (float(lo[0]), float(lo[1]), float(hi[0]-lo[0]+1), float(hi[1]-lo[1]+1))

    def observed(point, direction, length):
        hits = []
        for t in np.linspace(thickness*1.5, length, 8):
            x, y = np.rint(np.asarray(point) + np.asarray(direction)*t).astype(int)
            radius = max(1, round(thickness))
            patch = ink[max(0,y-radius):y+radius+1, max(0,x-radius):x+radius+1]
            hits.append(bool(patch.size and patch.any()))
        return sum(hits) >= 6

    def add(kind, points, method, layer, terminals=None):
        b = box(points)
        if max(b[2:]) < thickness*4 or max(b[2:]) > min(image.shape[:2])*.45:
            return
        if kind=='ic' and terminals:
            groups=[];tolerance=max(thickness*6,min(b[2:])*.08)
            for p in terminals:
                group=next((g for g in groups if math.dist(p,np.mean(g,axis=0))<tolerance),None)
                if group is None:groups.append([p])
                else:group.append(p)
            terminals=[np.median(g,axis=0).tolist() for g in groups]
        bodies.append({'bounds': b, 'polygon': np.asarray(points).reshape(-1,2).astype(float).tolist(),
                       'kind': kind, 'method': method, 'layer': layer,
                       'terminals': terminals or [], 'shapes': []})

    def line_intersection(a, b, c, d):
        u, v = np.asarray(b)-a, np.asarray(d)-c
        det = float(u[0]*v[1]-u[1]*v[0])
        if abs(det) < 1e-6: return None
        delta = np.asarray(c)-a
        t = float((delta[0]*v[1]-delta[1]*v[0])/det)
        z = float((delta[0]*u[1]-delta[1]*u[0])/det)
        tolerance=thickness*4/max(1,np.linalg.norm(u))
        if -tolerance <= t <= 1+tolerance and -.03 <= z <= 1.03:
            return np.asarray(a)+u*t

    for layer, mask in layers:
        contours, hierarchy = cv2.findContours(mask, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
        for index,contour in enumerate(contours[:5000]):
            parent=int(hierarchy[0][index][3]);x,y,w,h=cv2.boundingRect(contour)
            if parent<0 or min(w,h)<thickness*10 or not .7<w/h<1.4:continue
            if cv2.contourArea(contour)<w*h*.7:continue
            px,py,pw,ph=cv2.boundingRect(contours[parent])
            # A nearly square enclosed port with a single projecting contact.
            if pw>w*1.8 and ph<h*1.5:
                pin=(x if px<x-thickness*3 else x+w,y+h/2)
            elif ph>h*1.8 and pw<w*1.5:
                pin=(x+w/2,y if py<y-thickness*3 else y+h)
            else:continue
            add('pin_header',[(x,y),(x+w,y+h)],'enclosed connector port with projecting contact',layer,[pin])
        raw_lines = cv2.HoughLinesP(mask, 1, np.pi/360, max(9,round(thickness*6)),
                                  minLineLength=max(9,round(thickness*7)), maxLineGap=max(1,round(thickness)))
        lines = [] if raw_lines is None else [v.reshape(2,2).astype(float) for v in raw_lines[:1600]]
        for vertical in (False,True):
            run=max(8,round(thickness*8));kernel=cv2.getStructuringElement(cv2.MORPH_RECT,(1,run) if vertical else (run,1))
            opened=cv2.morphologyEx(mask,cv2.MORPH_OPEN,kernel)
            _,_,line_stats,_=cv2.connectedComponentsWithStats(opened)
            for x,y,w,h,area in line_stats[1:1600]:
                if min(w,h)>thickness*5:continue
                lines.append(np.array([[x+w/2,y],[x+w/2,y+h-1]] if vertical else [[x,y+h/2],[x+w-1,y+h/2]],dtype=float))
        for line in lines:
            delta=np.abs(line[1]-line[0])
            if delta[1]<thickness*2 and delta[0]>thickness*7:line[:,1]=line[:,1].mean()
            elif delta[0]<thickness*2 and delta[1]>thickness*7:line[:,0]=line[:,0].mean()
        # Deduplicate thick-line edges before considering independent plate pairs.
        merged = []
        for line in sorted(lines, key=lambda v: np.linalg.norm(v[1]-v[0]), reverse=True):
            a, b = line; length = np.linalg.norm(b-a); unit = (b-a)/length; mid = (a+b)/2
            match=next((old for old in merged if abs(cross(unit,(old[1]-old[0])/np.linalg.norm(old[1]-old[0])))<.07 and
                        abs(cross(unit,old.mean(axis=0)-mid))<thickness*2 and
                        np.linalg.norm(old.mean(axis=0)-mid)<(length+np.linalg.norm(old[1]-old[0]))*.52),None)
            if match is not None:
                points=np.vstack((match,line));origin=match.mean(axis=0);axis=(match[1]-match[0])/np.linalg.norm(match[1]-match[0]);projection=(points-origin)@axis
                match[:]=[origin+axis*projection.min(),origin+axis*projection.max()]
            else:merged.append(line)
        for contour in contours[:5000]:
            perimeter = cv2.arcLength(contour, True)
            poly = cv2.approxPolyDP(contour, perimeter*.025, True).reshape(-1,2)
            area = cv2.contourArea(contour)
            x,y,w,h = cv2.boundingRect(contour)
            if area < thickness**2*18 or min(w,h) < thickness*5: continue
            if len(poly) == 3:
                if min(w,h) > thickness*18 and .5 < w/h < 2:
                    pins = []
                    for a,b in merged:
                        for c,d in zip(poly, np.roll(poly,-1,axis=0)):
                            hit = line_intersection(a,b,c,d)
                            if hit is None: continue
                            # A lead must cross the boundary and extend outside it.
                            outside = [p for p in (a,b) if cv2.pointPolygonTest(poly.astype(np.float32), tuple(p),True) < -max(thickness*6,min(w,h)*.08)]
                            if outside and min(np.linalg.norm(hit-p) for p in outside) > thickness*3:
                                if not any(np.linalg.norm(hit-p)<thickness*4 for p in pins):pins.append(hit)
                    add('ic', poly, 'closed triangular amplifier body', layer, [p.tolist() for p in pins])
                elif 1.4<w/h<4:
                    add('ground', poly, 'triangular ground-reference geometry; domain requires review', layer,
                        [[float(poly[:,0].mean()),float(poly[:,1].min())]])
            elif len(poly) == 4 and area > w*h*.65:
                rect = cv2.minAreaRect(contour); corners=cv2.boxPoints(rect)
                sides=sorted([(np.linalg.norm(q-p),p,q) for p,q in zip(corners,np.roll(corners,-1,axis=0))],key=lambda v:v[0])
                if sides[0][0] < thickness*4:continue
                ends=[(p+q)/2 for _,p,q in sides[:2]];mid=np.mean(corners,axis=0)
                attached=[observed(p,(p-mid)/np.linalg.norm(p-mid),thickness*9) for p in ends]
                if sides[-1][0]/sides[0][0] > 1.5 and all(attached):
                    add('resistor',corners,'IEC rectangular body with opposite observed leads',layer,[p.tolist() for p in ends])
                elif min(w,h)>thickness*15:
                    # Multi-pin rectangular blocks require independent attachments.
                    pins=[]
                    for a,b in merged:
                        for c,d in zip(poly,np.roll(poly,-1,axis=0)):
                            hit=line_intersection(a,b,c,d)
                            if hit is not None and any(cv2.pointPolygonTest(poly.astype(np.float32),tuple(p),True)<-thickness*2 for p in (a,b)):
                                if not any(np.linalg.norm(hit-p)<thickness*4 for p in pins):pins.append(hit)
                    if len(pins)>=3:add('ic',poly,'closed rectangular body with multiple observed leads',layer,[p.tolist() for p in pins])
        # Alternating centerline geometry, including arbitrary rotation.
        count, labels, stats, _ = cv2.connectedComponentsWithStats(mask)
        for index,(x,y,w,h,area) in enumerate(stats[1:3000],1):
            if layer=='all visible ink' and len(layers)>1:continue
            if area < thickness*12 or min(w,h)<thickness*4 or max(w,h)>thickness*130:continue
            yy,xx=np.where(labels[y:y+h,x:x+w]==index)
            points=np.column_stack((xx+x,yy+y)).astype(float)
            centered=points-points.mean(axis=0);_,_,axes=np.linalg.svd(centered,full_matrices=False)
            local=centered@axes.T;u,v=local[:,0],local[:,1]
            span=np.ptp(u);height=np.ptp(v)
            if not 1.6<span/max(height,1)<8:continue
            bins=np.round(u).astype(int)
            if len(np.unique(bins)) != bins.max()-bins.min()+1:continue
            profile=np.array([np.median(v[bins==k]) for k in range(bins.min(),bins.max()+1)])
            if len(profile)<12 or not np.isfinite(profile).all():continue
            profile=np.convolve(profile,np.ones(3)/3,mode='valid')
            diff=np.diff(profile);sign=np.sign(diff);sign[abs(diff)<.35*thickness]=0
            nonzero=sign[sign!=0];turns=int(np.count_nonzero(np.diff(nonzero)))
            if 4<=turns<=14 and np.ptp(profile)>thickness*3 and area/(w*h)<.65:
                endpoints=[points.mean(axis=0)+axes[0]*v for v in (u.min(),u.max())]
                add('resistor',points,'ANSI alternating centerline strokes',layer,[p.tolist() for p in endpoints])
        # Capacitor evidence requires two aligned plates, an empty dielectric gap,
        # and outward lead attachment on both sides. Parallel wires alone fail.
        plate_lines=[v for v in merged if thickness*12 <= np.linalg.norm(v[1]-v[0]) <= thickness*120][:350]
        for i,(a,b) in enumerate(plate_lines):
            length=np.linalg.norm(b-a);unit=(b-a)/length;ca=(a+b)/2
            for c,d in plate_lines[i+1:]:
                other=np.linalg.norm(d-c);cb=(c+d)/2;delta=cb-ca;gap=np.linalg.norm(delta)
                if max(length,other)/min(length,other)>1.35:continue
                if abs(cross(unit,(d-c)/other))>.07:continue
                if not thickness*2<gap<min(length,other)*.7:continue
                if abs(float(delta@unit))>thickness*2.5:continue
                normal=delta/gap
                if not observed(ca,-normal,min(length*.4,thickness*10)) or not observed(cb,normal,min(other*.4,thickness*10)):continue
                samples=[ca+delta*t for t in np.linspace(.25,.75,7)]
                if sum(bool(mask[round(p[1]),round(p[0])]) for p in samples)>2:continue
                add('capacitor',[a,b,c,d],'parallel plates with dielectric gap and two outward leads',layer,[ca.tolist(),cb.tolist()])
    # Same source body can appear in the full-ink and a chromatic layer.
    unique=[]
    priority={'ic':0,'pin_header':1,'resistor':2,'capacitor':3,'ground':4}
    for body in sorted(bodies,key=lambda b:(priority[b['kind']], b['bounds'][2]*b['bounds'][3])):
        x,y,w,h=body['bounds'];cx,cy=x+w/2,y+h/2
        same=[old for old in unique if old['kind']==body['kind'] and
              abs(cx-(old['bounds'][0]+old['bounds'][2]/2))<max(w,old['bounds'][2])*.35 and
              abs(cy-(old['bounds'][1]+old['bounds'][3]/2))<max(h,old['bounds'][3])*.35]
        if same:continue
        unique.append(body)
    # Explicit polarity marks remain independent geometric text-like evidence.
    plus_marks=[]
    for layer,mask in layers[1:] or layers:
        count,labels,stats,centers=cv2.connectedComponentsWithStats(mask)
        for index,(x,y,w,h,area) in enumerate(stats[1:3000],1):
            if not thickness*4<=min(w,h)<=max(w,h)<=thickness*14 or not .65<w/h<1.55:continue
            crop=(labels[y:y+h,x:x+w]==index)
            if not .2<area/(w*h)<.65:continue
            row=crop.sum(axis=1);col=crop.sum(axis=0)
            if row.max()>w*.7 and col.max()>h*.7 and abs(row.argmax()-h/2)<h*.3 and abs(col.argmax()-w/2)<w*.3:
                plus_marks.append((x+w/2,y+h/2))
    ports=[b for b in unique if b['kind']=='pin_header']
    coherent=[]
    for body in unique:
        x,y,w,h=body['bounds']
        competing=[p for p in ports if body['kind']=='resistor' and p['bounds'][2]*p['bounds'][3]>w*h*.2 and
                   x<=p['bounds'][0]+p['bounds'][2]/2<=x+w and y<=p['bounds'][1]+p['bounds'][3]/2<=y+h]
        if competing:
            competing[0].setdefault('alternative_geometry',[]).append(body)
        else:coherent.append(body)
    unique=coherent
    for body in unique:
        if body['kind']=='capacitor':
            x,y,w,h=body['bounds'];marks=[p for p in plus_marks if not (x<=p[0]<=x+w and y<=p[1]<=y+h) and
                  min(math.dist(p,t) for t in body['terminals'])<max(w,h)*1.05]
            if marks:
                body['kind']='polarized_capacitor';body['polarity_marks']=marks
        x,y,w,h=body['bounds'];body['bounds']=(x*sx,y*sy,w*sx,h*sy)
        body['polygon']=[(x*sx,y*sy) for x,y in body['polygon']]
        body['terminals']=[(x*sx,y*sy) for x,y in body['terminals']]
        if 'polarity_marks' in body:body['polarity_marks']=[(x*sx,y*sy) for x,y in body['polarity_marks']]
    return unique[:400], {'line_thickness_pixels':thickness,'source_per_pixel':(sx,sy),
                          'geometry_layers':[name for name,_ in layers], 'original_pixels_unchanged':True}
