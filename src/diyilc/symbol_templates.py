"""Canonical electrical strokes, source-local terminal names, and image similarity proposals."""
import math

def templates():
    result={}
    def put(name,strokes,pins):result[name]={'strokes':strokes,'pins':pins}
    put('resistor',[[(-40,0),(-25,0),(-20,-8),(-10,8),(0,-8),(10,8),(20,-8),(25,0),(40,0)]],{'a':(-40,0),'b':(40,0)})
    put('resistor_iec',[[(-40,0),(-25,0)],[(-25,-8),(25,-8),(25,8),(-25,8),(-25,-8)],[(25,0),(40,0)]],{'a':(-40,0),'b':(40,0)})
    put('capacitor',[[(-40,0),(-5,0)],[(-5,-20),(-5,20)],[(5,-20),(5,20)],[(5,0),(40,0)]],{'a':(-40,0),'b':(40,0)})
    put('polarized_capacitor',[[(-40,0),(-5,0)],[(-5,-20),(-5,20)],[(5,-20),(5,20)],[(5,0),(40,0)],[(-18,-26),(-18,-16)],[(-23,-21),(-13,-21)]],{'positive':(-40,0),'negative':(40,0)})
    put('battery',[[(-40,0),(-5,0)],[(-5,-25),(-5,25)],[(5,-14),(5,14)],[(5,0),(40,0)]],{'positive':(-40,0),'negative':(40,0)})
    put('potentiometer',result['resistor_iec']['strokes']+[[(0,35),(0,10)],[(-5,15),(0,10),(5,15)]],{'end_a':(-40,0),'wiper':(0,35),'end_b':(40,0)})
    put('diode',[[(-40,0),(-15,0)],[(-15,-18),(-15,18),(15,0),(-15,-18)],[(15,-18),(15,18)],[(15,0),(40,0)]],{'anode':(-40,0),'cathode':(40,0)})
    put('led',result['diode']['strokes']+[[(0,-25),(15,-40)],[(8,-25),(23,-40)]],result['diode']['pins'])
    put('opamp',[[(-20,-25),(-20,25),(25,0),(-20,-25)],[(-40,-12),(-20,-12)],[(-40,12),(-20,12)],[(25,0),(40,0)]],{'in_a':(-40,-12),'in_b':(-40,12),'output':(40,0)})
    put('ground',[[ (0,-30),(0,0)],[(-22,0),(22,0)],[(-14,8),(14,8)],[(-6,16),(6,16)]],{'node':(0,-30)})
    put('chassis_ground',[[(0,-30),(0,0)],[(-22,0),(22,0)],[(-22,0),(-28,10)],[(0,0),(-6,10)],[(22,0),(16,10)]],{'node':(0,-30)})
    put('spst',[[(-40,0),(-15,0)],[(-15,0),(15,-20)],[(20,0),(40,0)]],{'a':(-40,0),'b':(40,0)})
    put('spdt',[[(-40,0),(-15,0)],[(-15,0),(15,-20)],[(20,-20),(40,-20)],[(20,20),(40,20)]],{'common':(-40,0),'throw_a':(40,-20),'throw_b':(40,20)})
    put('dpdt',[[ (x,y+offset) for x,y in stroke] for offset in (-30,30) for stroke in result['spdt']['strokes']],{'a_common':(-40,-30),'a_1':(40,-50),'a_2':(40,-10),'b_common':(-40,30),'b_1':(40,10),'b_2':(40,50)})
    coil=[(-40,0),(-25,0)]+[(x,-12*math.sin((x+25)*math.pi/10)) for x in range(-25,26)]+[(40,0)]
    put('inductor',[coil],{'a':(-40,0),'b':(40,0)})
    put('transformer',[[(-20,y) for y in range(-30,31,5)],[(20,y) for y in range(-30,31,5)],[(-40,-30),(-20,-30)],[(-40,30),(-20,30)],[(20,-30),(40,-30)],[(20,30),(40,30)]],{'a1':(-40,-30),'a2':(-40,30),'b1':(40,-30),'b2':(40,30)})
    for kind,arrow in [('npn',[(8,14),(20,24),(10,23)]),('pnp',[(18,20),(8,14),(10,23)])]:
        put(kind,[[(-40,0),(-10,0)],[(-10,-22),(-10,22)],[(-10,-10),(20,-30),(40,-30)],[(-10,10),(20,30),(40,30)],arrow],{'base':(-40,0),'collector':(40,-30),'emitter':(40,30)})
    circle=[(25*math.cos(i*math.tau/32),25*math.sin(i*math.tau/32)) for i in range(33)]
    put('tube',[circle,[(-18,-12),(18,-12)],[(0,-40),(0,-12)],[(-40,0),(10,0)],[(0,12),(0,40)]],{'plate':(0,-40),'grid':(-40,0),'cathode':(0,40)})
    put('mono_jack',[[(-40,0),(0,0),(10,-10)],[(0,12),(0,30)],[(0,30),(40,30)]],{'tip':(-40,0),'sleeve':(40,30)})
    put('pin_header',[[(-20,-25),(20,-25),(20,25),(-20,25),(-20,-25)],[(-40,-12),(-20,-12)],[(-40,12),(-20,12)]],{'a':(-40,-12),'b':(-40,12)})
    return result

def render_template(name,angle=0,mirror=False,size=96):
    import cv2,numpy as np
    image=np.zeros((size,size),np.uint8);rad=math.radians(angle)
    def point(p):
        x,y=p;x=-x if mirror else x
        return (round(size/2+(x*math.cos(rad)-y*math.sin(rad))*.72),round(size/2+(x*math.sin(rad)+y*math.cos(rad))*.72))
    for stroke in templates()[name]['strokes']:cv2.polylines(image,[np.array([point(p) for p in stroke],dtype=np.int32)],False,255,2)
    return image

def normalize_ink(ink):
    import cv2,numpy as np
    if not np.any(ink):return np.zeros((96,96),np.uint8)
    ys,xs=np.where(ink>0);crop=ink[ys.min():ys.max()+1,xs.min():xs.max()+1];h,w=crop.shape
    scaled=cv2.resize(crop,(max(1,round(w*70/max(w,h))),max(1,round(h*70/max(w,h)))));sample=np.zeros((96,96),np.uint8);y=(96-scaled.shape[0])//2;x=(96-scaled.shape[1])//2;sample[y:y+scaled.shape[0],x:x+scaled.shape[1]]=scaled
    return (sample>127).astype(np.uint8)*255


def match_symbol(ink,kinds=None):
    import cv2,numpy as np
    if not np.any(ink):return []
    sample=normalize_ink(ink)
    distance=cv2.distanceTransform(255-sample,cv2.DIST_L2,3);matches=[]
    for name in kinds or templates():
        best=(0,0,False)
        for angle in (0,90,180,270):
            for mirror in (False,True):
                template=normalize_ink(render_template(name,angle,mirror));ty,tx=np.where(template>0);back=cv2.distanceTransform(255-template,cv2.DIST_L2,3);sy,sx=np.where(sample>0)
                error=(float(distance[ty,tx].mean())+float(back[sy,sx].mean()))/2;score=max(0,1-error/12)
                if score>best[0]:best=(score,angle,mirror)
        matches.append({'kind':'resistor' if name=='resistor_iec' else name,'template':name,'score':round(best[0],4),'rotation':best[1],'mirrored':best[2]})
    return sorted(matches,key=lambda r:r['score'],reverse=True)
