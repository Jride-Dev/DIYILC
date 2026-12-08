"""Original advanced control/jack/passive CAD; no vendor CAD or photo textures."""
import sys,json,math,os
from pathlib import Path
ROOT=Path('F:/DIYILC');sys.path[:0]=[str(ROOT/'src'),str(ROOT/'scripts/modeling')]
import FreeCAD as App,Part
import author_reference_cad as c
from diyilc.phase84_specs import recipes
c.CAD_TOLERANCE=.07;V=App.Vector

def terminal(pin,point,kind='eyelet',width=3):
    x,y,z=point
    shape=Part.makeSphere(.35,V(*point)) if kind=='pin' else c.cyl(1.5,.3,x,y-.15,z,axis=(0,1,0)) if kind=='pad' else c.box(width,.65,3.8,x,y,z-1.9).cut(c.cyl(.75,1.3,x,y-.65,z,axis=(0,1,0)))
    c.add('terminal:'+pin,c.fillet(shape,.12),'tinned_copper')

def hardware(radius,h,z,shaft_radius=3):
    c.add('turned mounting bushing',c.ring(radius,shaft_radius+.05,h,z=z),'brass')
    c.add('mounting thread helix',c.thread(radius,h-.3,25.4/32 if radius>4 else .75,z=z+.1),'brass')
    c.add('mounting washer',c.ring(radius+2,radius+.1,.5,z=z+.2),'nickel')
    c.add('hex mounting nut',c.hexnut(radius+2.6,radius+.1,1.6,z+.9),'nickel')

def pot(r):
    kind=r['kind'];diam=r['body_dimensions_mm'][0];depth=r['housing_depth'];radius=diam/2
    if kind=='pcb_pot':
        body=c.rounded(9.5,11,9.5,.7,z=0).cut(c.cyl(2.5,2,z=8));c.add('molded PCB potentiometer housing',body,'pot_green')
        c.add('fiber rear closure',c.box(8.5,1,8,0,5.4,.5),'phenolic')
        shaft=c.cyl(3,20,z=9.5).cut(c.box(8,2,15,0,2.8,14.5));c.add('insulated D flat shaft',c.fillet(shaft,.2),'shaft_cream')
        for side in (-1,1):c.add('folded PCB mounting clip '+str(side),c.box(.7,9,9,side*4.8,0,.5).fuse(c.box(.7,2,3,side*4.8,3,-2.5)),'steel')
    else:
        dual=kind in ('concentric','blend');levels=[(0,depth/2-.5),(depth/2+.3,depth/2-.3)] if dual else [(0,depth)]
        for i,(z,h) in enumerate(levels):
            shell=c.ring(radius,radius-.6,h,z=z);c.add('separate gang drawn metal can '+str(i),c.fillet(shell,.15),'nickel')
            c.add('recessed gang back '+str(i),c.cyl(radius-.3,.65,z=z),'steel')
            c.add('rolled gang rim '+str(i),c.ring(radius+.08,radius-.55,.5,z=z+.7),'nickel')
            for j in range(4):
                a=math.pi*j/2+.4;c.add(f'gang {i} crimp finger {j}',c.box(1.3,.8,2,(radius-.5)*math.cos(a),(radius-.5)*math.sin(a),z+.2),'steel')
            c.add('phenolic gang terminal board '+str(i),c.rounded(diam*.8,5,1,.6,0,diam/2+1,z+.2),'phenolic')
        c.add('front bearing plate',c.cyl(radius-.2,.7,z=depth-.7),'nickel')
        hardware(4.7625,r['bushing'],depth,r['shaft_diameter']/2)
        z=depth+r['bushing'];length=r['shaft'];sd=r['shaft_diameter']/2
        if kind=='concentric':
            c.add('outer independent concentric shaft',c.ring(3.175,1.7,length*.62,z=z),'brass')
            c.add('inner independent concentric shaft',c.cyl(1.5875,length,z=z),'brass')
        elif kind=='push_push':
            c.add('molded flatted actuator shaft',c.fillet(c.cyl(sd,length,z=z).cut(c.box(sd*3,1.5,length*.7,0,sd-.3,z+length*.3)),.2),'shaft_cream')
        else:
            shape=c.cyl(sd,length,z=z).cut(c.box(1,sd*3,min(7,length),0,0,z+max(0,length-7)))
            for i in range(18):
                a=i*math.tau/18;shape=shape.cut(c.cyl(.13,min(7,length),sd*math.cos(a),sd*math.sin(a),z+max(0,length-7)))
            c.add('split fine knurled shaft',shape,'brass')
        if kind=='push_pull':
            box=c.rounded(11,13,15.8,.8,z=-16.4);c.add('rear DPDT insulating switch assembly',box,'switch_black')
            for x in (-5.8,5.8):c.add('push pull switch folded retaining strap '+str(x),c.box(.7,10,17,x,0,-16),'steel')
            for pole,x in (('a',-3),('b',3)):
                for i in range(3):c.add('switch terminal feedthrough '+pole+str(i),c.box(1,1.5,3,x,-5+i*4,-18),'brass')
        elif kind=='push_push':
            c.add('041 rear latch switch cup',c.ring(11.8,10.8,17.5,z=-17.5),'switch_black')
            c.add('041 recessed rear plate',c.cyl(10.8,.7,z=-17.5),'phenolic')
            for x in (-11,11):c.add('041 metal locking strap '+str(x),c.box(1,7,17,x,0,-17),'steel')
            c.add('push push actuator guide',c.cyl(2.6,4,z=-19),'shaft_cream')
    for pin,point in r['terminals'].items():
        if pin=='case_ground':terminal(pin,point,'pad');continue
        terminal(pin,point,'pin' if kind=='pcb_pot' else 'eyelet')
        if 'switch_' not in pin:
            x,y,z=point;c.add('bent gang solder strap '+pin,c.box(1.4,4,.5,x,y-2,z-.2),'brass')
        elif kind=='push_push':
            x,y,z=point;c.add('041 isolated lug riser '+pin,c.box(1.4,4,.6,x,y-2,z-.3),'brass')

def blade(r):
    kind=r['kind'];super_switch=kind!='four_way';wide=kind=='fender_super';ys=(-5,5) if wide else (-7.5,7.5) if super_switch else (0,)
    for bank,y in enumerate(ys):
        if wide:
            wafer=c.rounded(45,1.2,24,.5,0,y,3) # topologically separate rectangular solder banks in Fender wiring view
        else:
            disk=c.cyl(21,1.2,0,y-.6,25,axis=(0,1,0));wafer=disk.common(c.box(44,2,23,0,y,2)).fuse(c.box(42,1.2,8,0,y,25))
        c.add('Fender rectangular contact wafer '+str(bank) if wide else 'Oak radial glass epoxy wafer '+str(bank),wafer,'glass_epoxy')
        c.add('central rotating contact hub '+str(bank),c.cyl(4,2,0,y-.9,25,axis=(0,1,0)),'shaft_cream')
        for i in range(12 if super_switch else 8):
            a=math.radians(190+i*(15 if super_switch else 22));x,z=16*math.cos(a),25+16*math.sin(a)
            c.add('wafer silver contact sector '+str((bank,i)),c.cyl(.8,.35,x,y+.65,z,axis=(0,1,0)),'nickel')
        for x in (-13,13):c.add('wafer staked retaining rivet '+str((bank,x)),c.cyl(1.4,2.8,x,y-1.4,26,axis=(0,1,0)),'steel')
    frame=c.box(47.625,16.1 if kind=='oak_super' else 9.525,1,z=35)
    for x in (-20.6375,20.6375):frame=frame.cut(c.cyl(1.75,2,x,0,34.7))
    c.add('extruded tapped mounting frame',frame,'nickel')
    c.add('frame side support',c.box(43,.8,8,0,-5,27),'steel')
    c.add('lever pivot boss',c.cyl(3,10,0,-5,25,axis=(0,1,0)),'steel')
    c.add('neutral lever blade',c.box(4.75,1.27,25,0,0,25),'nickel')
    c.add('molded lever tip',c.fillet(c.box(6.5,4,9,0,0,47),.8),'switch_black')
    for pin,point in r['terminals'].items():
        x,y,z=point;terminal(pin,point,width=2.3)
        c.add('stamped contact strap '+pin,c.box(1.3,2,.45,x,y-1,z-.25),'brass')

def jack(r):
    if r['kind']=='switched_stereo':
        w,d,h=r['body_dimensions_mm'];body=c.box(w,d,h,z=4)
        body=body.cut(c.cyl(3.35,w+2,-w/2-1,0,12.14,axis=(1,0,0)))
        for x in (-6.4,0,6.3):body=body.cut(c.box(1.7,d+1,4,x,0,h))
        c.add('molded enclosed three contact jack housing',c.fillet(body,.35),'switch_black')
        for i,x in enumerate((-6.395,-.045,6.305)):
            c.add('insulating contact bridge '+str(i),c.rounded(2.2,d,2,.6,x,0,h+1),'switch_black')
            for side in (-1,1):c.add('independent switching spring '+str((i,side)),c.box(.5,6,.35,x,side*5,8+i*2.5),'phosphor_bronze')
        ferrule=c.hexnut(6.58,3.3,3.74,0);ferrule.rotate(V(),V(0,1,0),90);ferrule.translate(V(w/2,0,12.14));c.add('chrome ferrule',ferrule,'chrome')
        c.add('plastic mounting washer',c.ring(7,5.5,.5,w/2,0,12.14,axis=(1,0,0)),'switch_black')
        for pin,point in r['terminals'].items():
            x,y,z=point;c.add('straight PCB contact leg '+pin,c.box(.6,1.2,4.1,x,y,0),'tinned_copper');terminal(pin,point,'pin')
    else:
        body=c.ring(6,3.3,36,-18,0,6,axis=(1,0,0));c.add('enclosed deep panel metal barrel',c.fillet(body,.2),'nickel')
        c.add('long barrel thread helix',c.thread(6,23,.79375,x=-4,z=6,axis='x'),'nickel')
        for x in (8,11):
            nut=c.hexnut(8,6.1,2,0);nut.rotate(V(),V(0,1,0),90);nut.translate(V(x,0,6));c.add('barrel mounting hex nut '+str(x),nut,'nickel')
        c.add('rear insulating terminal cap',c.cyl(5.8,2,-20,0,6,axis=(1,0,0)),'switch_black')
        for pin,point in r['terminals'].items():terminal(pin,point)

def capacitor(r):
    if r['kind']=='electrolytic':
        body=c.cyl(4,11.1,z=.3);c.add('aluminum drawn can',c.fillet(body,.15),'aluminum')
        c.add('black PET insulating sleeve',c.ring(4.04,3.97,10.5,z=.6),'switch_black')
        c.add('rolled can base crimp',c.ring(4.05,3.75,.45,z=.3),'aluminum')
        c.add('rubber lead seal',c.cyl(3.6,.6,z=.05),'rubber')
        cap=c.cyl(3.8,.3,z=11.2).cut(c.box(6,.15,.12,0,0,11.42)).cut(c.box(.15,6,.12,0,0,11.42));c.add('pressure relief scored end',cap,'aluminum')
        # Negative stripe belongs to the negative (+X) lead, not to whichever camera side is visible.
        c.add('negative polarity sleeve stripe',c.box(.12,1.3,9.5,4,-.1,1),'shaft_cream')
        for z in (2.5,5,7.5):c.add('negative stripe minus '+str(z),c.box(.13,.85,.2,4.08,-.1,z),'switch_black')
        for pin,point in r['terminals'].items():
            x,y,z=point;c.add('sealed radial lead '+pin,c.cyl(.3,5.3,x,y,z),'tinned_copper');terminal(pin,point,'pin')
    else:
        c.add('metallized film winding wrap',c.fillet(c.cyl(3.5,16.5,-8.25,0,3.5,axis=(1,0,0)),.15),'film_yellow')
        for x in (-8.3,7.95):c.add('epoxy axial end fill '+str(x),c.cyl(3.15,.35,x,0,3.5,axis=(1,0,0)),'epoxy_end')
        c.add('outer PET overlap seam',c.tube_path([(-7.9,-3.49,3.5),(7.9,-3.49,3.5)],.045),'film_seam')
        for pin,point in r['terminals'].items():
            x,y,z=point;c.add('axial tinned wire '+pin,c.tube_path([(-8.2 if x<0 else 8.2,0,z),point],.3),'tinned_copper');terminal(pin,point,'pin')

selected=os.environ.get('DIYILC_MODEL_FILTER');path=ROOT/'build/modeling/phase84_meshes.json';data=json.loads(path.read_text()) if selected and path.exists() else []
for r in recipes():
    if selected and r['id'] not in selected.split(','):continue
    c.doc=App.newDocument('phase84_'+r['id'].replace('.','_'));c.parts=[];c.notes=[]
    try:(pot if r['id'].startswith('potentiometer.') else blade if r['id'].startswith('switch.') else jack if r['id'].startswith('jack.') else capacitor)(r)
    except Exception:
        import traceback
        traceback.print_exc();raise
    c.doc.recompute();c.doc.saveAs(str(ROOT/'assets/source'/('phase84.'+r['id']+'.FCStd')));data=[a for a in data if a['id']!=r['id']];data.append(dict(id=r['id'],parts=c.parts,notes=c.notes,source_units='mm'))
    App.closeDocument(c.doc.Name);path.write_text(json.dumps(data,separators=(',',':')),encoding='utf-8');print('Authored '+r['id'],flush=True)
