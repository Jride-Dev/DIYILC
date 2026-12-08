"""Reproducible original FreeCAD pickup assemblies, with no imported vendor CAD."""
import sys,json,os,math
from pathlib import Path
ROOT=Path('F:/DIYILC');sys.path[:0]=[str(ROOT/'src'),str(ROOT/'scripts/modeling')]
import FreeCAD as App,Part
import author_reference_cad as c
from diyilc.phase83_specs import recipes
c.CAD_TOLERANCE=.075
V=App.Vector

def screw(name,x,y,z,r=2):
    head=c.fillet(c.cyl(r,.8,x,y,z),.14).cut(c.box(r*2+.2,.55,.5,x,y,z+.4))
    c.add(name,head,'pole_nickel')

def pole(style,name,position,dimensions):
    """Exact-coordinate reusable pole shapes; deliberately carries no magnetic polarity."""
    x,y,z=position;w,d,h=dimensions
    if style in ('concealed','covered'):return
    if style=='slotted_screw':screw(name,x,y,z,w/2);return
    if style=='blade':shape=c.rounded(w,d,h,min(d/2-.01,.5),x,y,z)
    else:
        shape=c.cyl(w/2,h,x,y,z)
        if style=='hex_screw':
            pts=[V(x+.85*math.cos(i*math.pi/3),y+.85*math.sin(i*math.pi/3),z+h-.5) for i in range(7)]
            shape=shape.cut(Part.Face(Part.makePolygon(pts)).extrude(V(0,0,.7)))
        shape=c.fillet(shape,.1)
    c.add(name,shape,'pole_nickel' if style!='hex_screw' else 'dark_pole')

def shell(name,w,d,h,x=0,y=0,z=1,material='pickup_black',radius=2):
    outer=c.fillet(c.rounded(w,d,h,min(radius,d/2-.1),x,y,z),.25)
    inner=c.rounded(w-1.4,d-1.4,h-.8,min(radius-.5,(d-1.4)/2-.1),x,y,z-.01)
    return outer.cut(inner)

def mount_tabs(r,material='nickel',z=.2):
    for i,(x,y,_) in enumerate(r['mounts']):
        tab=c.rounded(9,7,1.1,2,x,y,z).cut(c.cyl(1.6,2,x,y,z-.2))
        c.add('mounting ear with through hole '+str(i),tab,material)

def cable(r):
    w,d,h=r['body_dimensions_mm'];exit=(w*.28,d*.38,2.3);j=(0,d/2+6,2.3)
    c.add('flexible cable exit grommet',c.cyl(2.0,1.6,*exit),'rubber')
    precision=r['kind']=='precision'
    if not precision:c.add('shared insulated cable jacket',c.tube_path([exit,(w*.22,d/2+2,2.3),j],1.35),'pvc')
    colors=['lead_red','lead_black','lead_white','lead_green','tinned_copper'] if r['leads']=='dm_four' else ['lead_black','lead_white','lead_green','lead_red','tinned_copper'] if r['leads']=='sd_four' else ['cloth_cream','lead_black','tinned_copper','lead_green','lead_white']
    for i,(pin,point) in enumerate(r['terminals'].items()):
        if pin in ('claw_ground','baseplate_ground','cover_ground'):
            # Functional bonding point on the actual conductive surface, not a claimed factory extra lead.
            c.add('terminal:'+pin,Part.makeSphere(.4,V(*point)),'tinned_copper');continue
        if precision:
            origin=(-3,-15,2.3) if i<2 else (47,15,2.3);j=(-4,d/2+6,2.3) if i<2 else (4,d/2+6,2.3)
            if i%2==0:c.add('separate half cable jacket '+str(i//2),c.tube_path([origin,(origin[0],d/2+1,2.3),j],.9),'pvc')
        x,y,z=point
        end=(x,y-2,z);c.add('fanned insulated lead '+pin,c.tube_path([j,(x,d/2+9,z),end],.42),colors[i])
        c.add('stripped conductor '+pin,c.tube_path([end,point],.25),'tinned_copper')
        c.add('terminal:'+pin,Part.makeSphere(.36,V(*point)),'tinned_copper')
    if r['leads']=='braided':
        for i in range(10):
            a=i*math.tau/10
            points=[(j[0]+1.38*math.cos(a+t*.7),j[1]-t,j[2]+1.38*math.sin(a+t*.7)) for t in range(7)]
            c.add('woven braid strand '+str(i),c.tube_path(points,.10),'braid_silver')

def p90(r):
    w,d,h=r['body_dimensions_mm'];dog=r['kind']=='dogear'
    cover=shell('cover',w,d,h-1,z=1,radius=4)
    for i in range(6):cover=cover.cut(c.cyl(2.25,3,(i-2.5)*r['pitch'],0,h-2))
    if not dog:
        for x,y,_ in r['mounts']:cover=cover.cut(c.cyl(1.75,h+1,x,y,0))
    c.add('molded dogear cover' if dog else 'molded soapbar cover',cover,'pickup_black')
    if dog:
        # Tapered ears are separate shaped cover extensions, not a stretched soapbar.
        for side in (-1,1):
            pts=[V(side*(w/2-2),-9,1),V(side*59.055,-4,1),V(side*59.055,4,1),V(side*(w/2-2),9,1)];pts.append(pts[0])
            ear=Part.Face(Part.makePolygon(pts)).extrude(V(0,0,2)).cut(c.cyl(1.7,3,side*55,0,.5));c.add('tapered dogear mounting wing '+str(side),c.fillet(ear,.4),'pickup_black')
    base=c.rounded(w-1,d-1,.8,3,z=0)
    if not dog:
        for x,y,_ in r['mounts']:base=base.cut(c.cyl(1.7,2,x,y,-.2))
    c.add('stamped baseplate',base,'nickel')
    lip=c.rounded(w-4,d-4,.65,3,z=.8)
    if not dog:
        for x,y,_ in r['mounts']:lip=lip.cut(c.cyl(1.75,2,x,y,.3))
    c.add('visible lower bobbin lip',lip,'phenolic')
    for i in range(6):pole('slotted_screw','adjustable pole screw '+str(i),((i-2.5)*r['pitch'],0,h-.5),(4,4,.8))
    for x in (-w*.3,w*.3):screw('underside retaining screw '+str(x),x,0,-.6,1.4)
    cable(r)

def filtertron(r):
    w,d,h=r['body_dimensions_mm'];cover=shell('nickel shell',w,d,h-1,z=1,radius=5)
    # Two exposed screw strips with a central metal web, unlike humbucker screw holes.
    for y in (-8.4,8.4):cover=cover.cut(c.rounded(60,8.3,3,3.6,0,y,h-2))
    for x,y,_ in r['mounts']:cover=cover.cut(c.cyl(1.8,h+1,x,y,0))
    c.add('NE plated FilterTron cover with two openings',cover,'nickel_cover')
    base=c.rounded(w-1,d-1,.8,4,z=0)
    for x,y,_ in r['mounts']:base=base.cut(c.cyl(1.8,2,x,y,-.3))
    c.add('NE wood screw mounting baseplate',base,'brass')
    for row,y in enumerate((-8.4,8.4)):
        c.add('exposed bobbin top '+str(row),c.rounded(60,8,.9,3,0,y,h-1.5),'pickup_black')
        for i in range(6):pole('slotted_screw',f'row {row} fillister pole {i}',((i-2.5)*r['pitch'],y,h-.5),(4.1,4.1,.9))
    for x in (-22,22):screw('baseplate retaining screw '+str(x),x,0,-.6,1.4)
    cable(r)

def offset_single(r):
    w,d,h=r['body_dimensions_mm'];jag=r['kind']=='jaguar'
    cover=shell('cover',w,d,h-2,z=2,radius=4)
    for i in range(6):cover=cover.cut(c.cyl(2.6,3,(i-2.5)*r['pitch'],0,h-2))
    if not jag:
        for x,y,_ in r['mounts']:cover=cover.cut(c.cyl(1.7,h,x,y,1))
    c.add('narrow Jaguar cover' if jag else 'wide shallow Jazzmaster cover',cover,'cream_plastic')
    c.add('fiber lower flatwork',c.rounded(w-1,d-1,1.2,3,z=.5),'grey_fiber')
    for i in range(6):pole('magnetic_rod','flush magnetic rod '+str(i),((i-2.5)*r['pitch'],0,h-.6),(5,5,.5))
    if jag:
        claw=c.box(w+2,d+2,.6,z=0)
        for side in (-1,1):
            for i in range(7):claw=claw.fuse(c.box(6,.6,4,(i-3)*10,side*(d/2+.5),.4))
        c.add('formed seven tooth grounded claw',c.fillet(claw,.12),'nickel')
        mount_tabs(r)
    cable(r)

def tele(r):
    w,d,h=r['body_dimensions_mm'];neck=r['kind']=='tele_neck'
    if neck:
        c.add('closed chrome drawn neck cover',shell('cover',w,d,h-1,z=1,radius=7),'chrome_cover')
        c.add('neck fiber base',c.rounded(w-1,d-1,1,6,z=0),'grey_fiber');mount_tabs(r)
    else:
        # Trapezoidal flatwork and three triangular mounting points distinguish Tele bridge.
        pts=[V(-35,-12,0),V(35,-12,0),V(33,5,0),V(6,18,0),V(-6,18,0),V(-33,5,0),V(-35,-12,0)]
        plate=Part.Face(Part.makePolygon(pts)).extrude(V(0,0,.8))
        for x,y,_ in r['mounts']:plate=plate.cut(c.cyl(1.7,2,x,y,-.2))
        c.add('copper shielding baseplate',plate,'copper')
        upper=c.rounded(68,17,1,6,z=h-1)
        c.add('exposed black top flatwork',upper,'grey_fiber')
        c.add('bottom fiber flatwork',c.rounded(67,19,1,5,z=1),'grey_fiber')
        c.add('wrapped visible coil',c.rounded(63,14,h-3,5,z=2),'coil_wrap')
        for i in range(6):pole('magnetic_rod','staggered bridge magnetic rod '+str(i),((i-2.5)*r['pitch'],0,h-.5+(0,.3,.9,1,.35,.1)[i]),(4.8,4.8,1))
    cable(r)

def precision(r):
    for half,(x,y) in enumerate(((-25,-15),(25,15))):
        w,d,h=56.642,27.94,17.018
        cover=shell('cover',w,d,13.843,z=3.175,x=x,y=y,radius=1)
        for i in range(4):cover=cover.cut(c.cyl(2.25,2,x+(i-1.5)*9.652,y,h-2))
        c.add('separate split half cover '+str(half),cover,'pickup_black')
        c.add('split half lower encapsulation '+str(half),c.rounded(w-1,d-1,2.7,.8,x,y,.3),'epoxy_black')
        for side in (-1,1):
            tx=x+side*30.607;ear=c.rounded(10,11.684,10.922,4,tx-side*2,y,3.175).cut(c.cyl(1.65,12,tx,y,2.8));c.add(f'half {half} mounting ear {side}',ear,'pickup_black')
        for i in range(4):pole('hex_screw',f'half {half} adjustable hex pole {i}',(x+(i-1.5)*9.652,y,h-.65),(4.2,4.2,.8))
    cable(r)

def jazz(r):
    w,d,h=r['body_dimensions_mm'];cover=shell('cover',w,d,h-2,z=2,radius=2)
    for string in range(4):
        for side in (-1,1):cover=cover.cut(c.cyl(1.85,2,(string-1.5)*r['pitch']+side*2.4,0,h-1.5))
    c.add('long Jazz Bass molded cover',cover,'pickup_black')
    for i,(x,y,_) in enumerate(r['mounts']):
        boss=c.rounded(9,7,12,2,x,y,1).cut(c.cyl(1.6,13,x,y,.5))
        c.add('integral raised mounting boss '+str(i),c.fillet(boss,.25),'pickup_black')
    c.add('Jazz Bass fiber lower flatwork',c.rounded(w-2,d-2,1.5,1,z=.3),'grey_fiber')
    for string in range(4):
        for side in (-1,1):pole('magnetic_rod',f'string {string} paired rod {side}',((string-1.5)*r['pitch']+side*2.4,0,h-.6),(3.5,3.5,.7))
    cable(r)

def mini(r):
    w,d,h=r['body_dimensions_mm'];c.add('closed Firebird non adjustable plated cover',shell('cover',w,d,h-1,z=1,radius=3),'nickel_cover')
    base=c.rounded(w+2,d,.8,2,z=0)
    c.add('mini dedicated baseplate',base,'nickel');mount_tabs(r)
    for x in (-20,20):screw('underside concealed pole retaining screw '+str(x),x,0,-.5,1.3)
    cable(r)

def lipstick(r):
    w,d,h=r['body_dimensions_mm'];radius=7.8
    tube=c.ring(radius,radius-.55,w-2,-w/2+1,0,radius+2,axis=(1,0,0))
    c.add('rolled tubular chrome cover',c.fillet(tube,.18),'chrome_cover')
    for side in (-1,1):
        c.add('closed domed tube end '+str(side),c.fillet(c.cyl(radius,.7,side*(w/2-.8),0,radius+2,axis=(1,0,0)),.3),'chrome_cover')
        c.add('rolled end seam '+str(side),c.ring(radius+.08,radius-.1,.3,side*(w/2-1.2),0,radius+2,axis=(1,0,0)),'nickel')
    c.add('Strat specific folded mounting cradle',c.box(w+6,9,1,z=.2).fuse(c.box(w-3,1,3,0,-4,1)),'nickel');mount_tabs(r);cable(r)

def strat(r):
    w,d,h=r['body_dimensions_mm'];rails=r['kind']=='rails';cover=shell('cover',w,d,h-2,z=2,radius=7)
    if rails:
        for y in (-3.5,3.5):cover=cover.cut(c.rounded(54,2.3,2,.8,0,y,h-1.5))
    else:
        for i in range(6):cover=cover.cut(c.cyl(2.6,3,(i-2.5)*r['pitch'],0,h-2))
    c.add('Hot Rails molded dual slot cover' if rails else 'Area 58 staggered top cover',cover,'pickup_black' if rails else 'cream_plastic')
    mount_tabs(r,'grey_fiber')
    c.add('lower fiber mounting flatwork',c.rounded(82.804 if not rails else w+10,24.13 if not rails else d+5,1,4,z=.3),'grey_fiber')
    if rails:
        for i,y in enumerate((-3.5,3.5)):pole('blade','continuous steel rail '+str(i),(0,y,h-.6),(54,1.8,1.2))
    else:
        c.add('visible lower encapsulation',c.rounded(w-4,d-3,1.4,4,z=1),'epoxy_black')
        for i in range(6):pole('magnetic_rod','top staggered magnetic rod '+str(i),((i-2.5)*r['pitch'],0,h-.6+(0,.4,1.1,1.3,.4,.1)[i]),(5,5,.8))
    cable(r)

def toggle(r):
    for y in (-5.5,5.5):
        c.add('phenolic contact wafer '+str(y),c.rounded(18,2,20,.7,0,y,3),'phenolic')
        for x in (-6,6):c.add('wafer compression rivet '+str((x,y)),c.cyl(1,3,x,y-1.5,12,axis=(0,1,0)),'nickel')
    c.add('long locking metal frame',c.box(18.9,1,25,0,-7,8).fuse(c.box(18.9,14,1,0,0,32)).fuse(c.box(1,14,25,-8.95,0,8)),'nickel')
    for i,x in enumerate((-4,-1.4,1.4,4)):
        pts=[V(x,0,3),V(x,-1,12),V(x,0,24),V(x,.35,24),V(x,-.65,12),V(x,.35,3),V(x,0,3)]
        c.add('independent flat contact leaf spring '+str(i),Part.Face(Part.makePolygon(pts)).extrude(V(.8,0,0)),'nickel')
        c.add('silver contact button '+str(i),c.cyl(.9,.5,x,0,22),'pole_nickel')
    c.add('threaded mounting bushing',c.ring(5.953,3,6.4,z=33),'nickel')
    c.add('bushing helical thread',c.thread(5.953,6.1,25.4/32,z=33.1),'nickel')
    c.add('mounting washer',c.ring(8,6,.5,z=33),'nickel')
    c.add('knurled mounting nut',c.ring(7.8,6,2,z=34),'nickel')
    for i in range(32):
        a=math.tau*i/32;c.add('nut knurl '+str(i),c.cyl(.17,1.8,7.8*math.cos(a),7.8*math.sin(a),34.1),'nickel')
    c.add('neutral lever blade',c.cyl(2.5,12,z=36),'nickel')
    c.add('molded lever tip',c.fillet(c.cyl(3.5,9,z=46),1),'cream_plastic')
    for pin,(x,y,z) in r['terminals'].items():
        lug=c.box(3,.7,5,x,y,z-2.5).cut(c.cyl(.85,2,x,y-1,z,axis=(0,1,0)))
        c.add('terminal:'+pin,c.fillet(lug,.15),'tinned_copper')
        c.add('contact to solder strap '+pin,c.box(1.5,7,.5,x,4,z-1),'nickel')

if True:  # FreeCADCmd executes script files with a module-specific __name__.
    selected=os.environ.get('DIYILC_MODEL_FILTER');stage=os.environ.get('DIYILC_MODEL_STAGE');path=ROOT/'build/modeling/phase83_meshes.json';data=json.loads(path.read_text()) if (selected or stage) and path.exists() else []
    for i,r in enumerate(recipes()):
        if selected and r['id'] not in selected.split(','):continue
        if stage=='reference' and i>=4:continue
        if stage=='remaining' and i<4:continue
        c.doc=App.newDocument('phase83_'+r['id'].replace('.','_'));c.parts=[];c.notes=[]
        fn={'soapbar':p90,'dogear':p90,'filtertron':filtertron,'jazzmaster':offset_single,'jaguar':offset_single,'tele_bridge':tele,'tele_neck':tele,'precision':precision,'jazz':jazz,'mini':mini,'lipstick':lipstick,'rails':strat,'stack':strat,'toggle':toggle}[r['kind']]
        try:fn(r)
        except Exception:
            import traceback
            traceback.print_exc();raise
        c.doc.recompute();c.doc.saveAs(str(ROOT/'assets/source'/('phase83.'+r['id']+'.FCStd')))
        data=[a for a in data if a['id']!=r['id']];data.append(dict(id=r['id'],parts=c.parts,notes=c.notes,source_units='mm'))
        App.closeDocument(c.doc.Name);print('Authored '+r['id'],flush=True)
        path.write_text(json.dumps(data,separators=(',',':')),encoding='utf-8')
