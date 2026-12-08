"""Original twelve-assembly CAD authoring. Numeric evidence lives in phase82_specs.
Run with FreeCADCmd; export tessellation is temporary, FCStd originals are retained.
"""
import sys,json,math,os,random
from pathlib import Path
ROOT=Path('F:/DIYILC');sys.path.insert(0,str(ROOT/'src'));sys.path.insert(0,str(ROOT/'scripts/modeling'))
import FreeCAD as App,Part
import author_reference_cad as c
c.CAD_TOLERANCE=.06
from diyilc.phase82_specs import recipes
V=App.Vector

def terminal(pin,point,kind='eyelet',width=3.6,height=4,hole=.8):
 x,y,z=point
 if kind=='pin':shape=Part.makeSphere(.325,V(x,y,z))
 elif kind=='pad':shape=c.cyl(1.6,.25,x,y,z-.125)
 else:
  shape=c.fillet(c.box(width,.7,height,x,y,z-height/2),.18).cut(c.cyl(hole,1.5,x,y-.75,z,axis=(0,1,0)))
 c.add('terminal:'+pin,shape,'tinned_copper')

def pot(r):
 mini='alpha' in r['id'];cts='cts' in r['id'];diam,_,depth=r['body_dimensions_mm'];radius=diam/2
 shell=c.ring(radius,radius-.65,depth-.5,z=.5)
 # Different retention construction for a mini shell, not a resized full-size model.
 if mini:
  for x in (-5.5,5.5):shell=shell.cut(c.box(2.2,diam,2.2,x,0,depth-3))
 c.add('drawn metal housing',c.fillet(shell,.15),'satin_nickel')
 c.add('recessed rear closure',c.cyl(radius-.45,.65,z=.1),'steel')
 c.add('rolled rear seam',c.ring(radius-.1,radius-.75,.55,z=.6),'satin_nickel')
 c.add('stamped front bearing plate',c.cyl(radius-.25,.65,z=depth-.65).cut(c.cyl(3,.8,z=depth-.7)),'nickel')
 n=4 if mini else 6 if cts else 4
 for i in range(n):
  angle=math.tau*i/n+.25;px=(radius-1.25)*math.cos(angle);py=(radius-1.25)*math.sin(angle)
  tab=c.box(2.1,.9,2.1,px,py,.6);tab.rotate(V(px,py,.6),V(0,0,1),angle*180/math.pi)
  c.add('folded retaining finger '+str(i),c.fillet(tab,.12),'steel')
 # Lower, narrow mini board and three exposed rear retaining straps.
 board_w=14.5 if mini else 20.4 if cts else 20
 board_y=8.5 if mini else 12.2
 board=c.rounded(board_w,5 if mini else 7,1.15,.8,0,board_y,.15)
 for x in (-board_w*.4,board_w*.4):board=board.cut(c.cyl(.75,2,x,board_y,.05))
 c.add('phenolic rear terminal board',board,'phenolic')
 for i,(pin,(x,y,z)) in enumerate(r['terminals'].items()):
  if pin=='case_ground':terminal(pin,(x,y,z),'pad');continue
  c.add('staked terminal rivet '+pin,c.cyl(.9,.35,x,board_y,1.25),'brass')
  c.add('bent terminal riser '+pin,c.box(1.5,max(1,y-board_y),.65,x,(y+board_y)/2,1.2),'tinned_copper')
  terminal(pin,(x,y,z),width=3 if mini else 4,hole=1 if 'bourns' in r['id'] else .8)
 bush_r=3.5 if mini else 9.525/2;bush_h=r['bushing'];shaft_r=r['shaft_diameter']/2
 c.add('turned mounting bushing',c.ring(bush_r,shaft_r+.05,bush_h,z=depth),'brass')
 c.add('actual swept bushing thread',c.thread(bush_r,bush_h-.4,1 if mini else 25.4/32,z=depth+.2),'brass')
 c.add('mounting washer',c.ring(5.6 if mini else 7,bush_r+.15,.5,z=depth+.15),'satin_nickel')
 c.add('hex mounting nut',c.hexnut(5.8 if mini else 7.5,bush_r+.05,1.5 if mini else 2,depth+.9),'satin_nickel')
 shaft=c.cyl(shaft_r,r['shaft_total']-bush_h+.3,z=depth+bush_h-.3)
 if r['shaft']!='plain':
  teeth=24 if cts else 18;tip=depth+r['shaft_total'];knurl=min(8.74 if cts else 6,r['shaft_total']-bush_h)
  shaft=shaft.cut(c.box(1.57 if cts else 1,8,knurl,0,0,tip-knurl))
  for i in range(teeth):
   a=i*math.tau/teeth;shaft=shaft.cut(c.cyl(.13,knurl,shaft_r*math.cos(a),shaft_r*math.sin(a),tip-knurl))
 c.add('plain shaft' if r['shaft']=='plain' else 'split fine knurled shaft',c.fillet(shaft,.08),'brass')
 if mini:
  for x in (-6.8,6.8):c.add('mini shell support ear '+str(x),c.box(1.2,3,depth-1,x,0,.5),'steel')
 else:
  c.add('anti rotation register',c.box(2,1,1.2,0,-radius+1,depth-.5),'steel')

def radial(r):
 w,d,h=r['body_dimensions_mm'];disc='disc' in r['id']
 if disc:
  shape=Part.makeSphere(w/2);m=App.Matrix();m.A22=d/w;shape=shape.transformGeometry(m);shape.translate(V(0,0,h/2))
  c.add('convex dipped ceramic body',shape,'ceramic_coat')
  for i,x in enumerate((-2.5,2.5)):
   shape=Part.makeSphere(.75);m=App.Matrix();m.A33=1.8;shape=shape.transformGeometry(m);shape.translate(V(x,0,.15));c.add('asymmetric dipped lead entry '+str(i),shape,'ceramic_coat')
 else:
  wires=[]
  for z,fw,fd in ((0,.94,.72),(1.2,.985,.92),(3,1,1),(h-3,1,1),(h-1.2,.985,.92),(h,.94,.72)):
   section=c.rounded(w*fw,d*fd,.01,min(3,d*fd/2-.05),z=z)
   face=next(f for f in section.Faces if f.BoundBox.ZLength<1e-6 and abs(f.BoundBox.ZMin-z)<1e-6);wires.append(face.OuterWire)
  shape=Part.makeLoft(wires,True,False).common(c.box(w,d,h))
  c.add('pressed pillow film winding and dipped coating',shape,'orange_polyester')
  for x in (-7.8,7.8):c.add('dipped straight lead entry '+str(x),c.fillet(c.cyl(.75,2.1,x,0,-.8),.2),'orange_polyester')
 for pin,(x,y,z) in r['terminals'].items():
  c.add('tinned exit lead '+pin,c.cyl(.3,abs(z)+.8,x,y,z),'tinned_copper');terminal(pin,(x,y,z),'pin')

def axial(r):
 w,d,h=r['body_dimensions_mm'];vintage='vintage' in r['id'];carbon='carbon' in r['id'];z=h/2
 if vintage:
  shape=c.cyl(d/2,w,-w/2,0,z,axis=(1,0,0));c.add('molded phenolic paper capacitor tube',c.fillet(shape,.8),'aged_phenolic')
  for x in (-w/2+.5,w/2-1):
   c.add('sealed end shoulder '+str(x),c.ring(d/2-.1,1,.5,x,0,z,axis=(1,0,0)),'phenolic')
   c.add('solder sealed axial feedthrough '+str(x),c.cyl(1,.4,x,0,z,axis=(1,0,0)),'solder')
  for x in (-w*.42,w*.42):c.add('mold end rib '+str(x),c.ring(d/2+.07,d/2-.06,.25,x,0,z,axis=(1,0,0)),'aged_phenolic')
  # Fine mould seam and shallow original surface stipple, not fake manufacturer date codes.
  c.add('longitudinal mold seam',c.tube_path([(-w/2+1,d/2-.025,z),(w/2-1,d/2-.025,z)],.07),'aged_phenolic')
 else:
  points=[V(-w/2,0,z),V(-w/2,d*.22,z),V(-w*.46,d*.39,z),V(-w*.38,d/2,z),V(w*.38,d/2,z),V(w*.46,d*.39,z),V(w/2,d*.22,z),V(w/2,0,z)];points.append(points[0])
  shape=Part.Face(Part.makePolygon(points)).revolve(V(0,0,z),V(1,0,0),360)
  c.add('molded carbon composition body' if carbon else 'lacquer coated metal film body',c.fillet(shape,.12),'carbon_composition' if carbon else 'metal_film_coat')
  for x in (-w/2,w/2-.18):
   c.add('embedded lead collar '+str(x),c.cyl(d*.19,.18,x,0,z,axis=(1,0,0)),'carbon_composition' if carbon else 'metal_film_coat')
  if carbon:
   rng=random.Random(82)
   for i in range(24):
    angle=rng.random()*math.tau;x=(rng.random()-.5)*w*.7
    c.add('moulded surface grain '+str(i),Part.makeSphere(.028,V(x,(d/2-.015)*math.cos(angle),z+(d/2-.015)*math.sin(angle))),'carbon_composition')
 for pin,(x,y,pz) in r['terminals'].items():
  body_end=(-w/2 if x<0 else w/2);lo=min(x,body_end);c.add('axial tinned lead '+pin,c.cyl(.3,abs(x-body_end),lo,0,pz,axis=(1,0,0)),'tinned_copper');terminal(pin,(x,y,pz),'pin')

def pickup(r):
 w,d,h=r['body_dimensions_mm'];blade=r['pickup_style']=='dual_blade';rowspace=18;flange_w=66.929 if blade else 66.6496
 base_z=8.1026 if blade else 6.35;top=h-1.05 if blade else h-.8
 base=c.rounded(w,d,.8,1,z=base_z)
 # Cable side notch and embossed screw seat details.
 base=base.cut(c.cyl(1.7,2,-w/2+2,d/2-1,base_z-.2));c.add('formed baseplate',base,'brass' if blade else 'satin_nickel')
 pitch=78.74 if blade else 77.8002
 for sign in (-1,1):
  x=sign*pitch/2
  tab=c.box(9,9,.8,x,0,.7).cut(c.cyl(1.6,2,x,0,.2));c.add('pierced lowered mounting ear '+str(sign),c.fillet(tab,.15),'brass' if blade else 'nickel')
  c.add('bent mounting ear riser '+str(sign),c.box(.8,9,base_z,x-sign*4,0,.8),'brass' if blade else 'nickel')
 for row,y in enumerate((-rowspace/2,rowspace/2)):
  c.add('bobbin lower flange '+str(row),c.rounded(flange_w,16.5,1.1,7.9,0,y,base_z+1),'bobbin_black')
  c.add('coil former '+str(row),c.rounded(flange_w-6,12,top-base_z-3,5.8,0,y,base_z+2),'bobbin_black')
  c.add('protected coil wrap '+str(row),c.rounded(flange_w-3,15,top-base_z-3.4,6.9,0,y,base_z+2),'coil_tape')
  # Fine wrapped-edge construction rather than exposed arbitrary copper blocks.
  for layer in range(6):c.add('wrap edge '+str(row)+' '+str(layer),c.rounded(flange_w-2.9,15.08,.055,6.95,0,y,base_z+2.4+layer*(top-base_z-4)/6),'coil_tape')
  upper=c.rounded(flange_w,16.4,1.15,7.8,0,y,top-1.15)
  for x in (-flange_w*.43,flange_w*.43):upper=upper.cut(c.cyl(.7,2,x,y,top-1.3))
  c.add('bobbin upper flange '+str(row),upper,'bobbin_black')
  if blade:
   c.add('continuous wide blade '+str(row),c.fillet(c.box(55.88,2.5,1.05,0,y,top),.4),'dark_blade_finish')
  else:
   for i in range(6):
    x=(i-2.5)*9.8
    if row:
     head=c.cyl(2,.9,x,y,top-.1).cut(c.box(3.4,.55,.5,x,y,top+.4));c.add('adjustable slotted screw '+str(i),c.fillet(head,.08),'nickel')
     c.add('pole screw lower end '+str(i),c.cyl(.85,5.5,x,y,.4),'steel')
     # Short visible thread grooves on the screw ends.
     for n in range(4):c.add('pole thread ridge '+str(i)+' '+str(n),c.ring(.94,.8,.12,x,y,.5+n*.6),'steel')
    else:c.add('flush cylindrical slug '+str(i),c.fillet(c.cyl(2,.65,x,y,top-.05),.1),'satin_nickel')
 for i,x in enumerate((-w*.35,w*.35)):
  c.add('baseplate bobbin retaining screw '+str(i),c.cyl(1.25,.6,x,0,base_z-.5).cut(c.box(2,.4,.4,x,0,base_z-.2)),'steel')
 c.add('cable strain relief grommet',c.cyl(1.7,3,-w/2+1,d/2-2,base_z,axis=(-1,0,0)),'rubber')
 c.add('four conductor jacket exit',c.tube_path([(-w/2+1,d/2-2,base_z),(-w/2-4,d/2,base_z-1),(-w/2-6,d/2+4,3)],1.1),'pvc')
 for pin,point in r['terminals'].items():
  x,y,z=point;c.add('separate conductor tail '+pin,c.tube_path([(-w/2-6,d/2+4,3),(x,y-2,z),point],.22),'tinned_copper');terminal(pin,point,'pin')

def switch(r):
 w,d,h=r['body_dimensions_mm'];frame=c.box(w,d,1,0,0,29)
 for x in (-20.6375,20.6375):frame=frame.cut(c.cyl(1.6,2,x,0,28.5))
 c.add('tapped mounting frame',c.fillet(frame,.2),'steel')
 # Radial glass-epoxy stator and its visible contact arcs; not the old rectangular stack.
 for y in (-1.9,1.9):
  wafer=c.cyl(16.6,1.1,0,y-.55,18,axis=(0,1,0)).common(c.box(36,5,25,0,y,1))
  c.add('radial glass epoxy stator '+str(y),wafer,'glass_epoxy')
  track=c.ring(7.4,6.4,.2,0,y-.7,18,axis=(0,1,0)).common(c.box(20,5,13,0,y,5))
  c.add('silver plated contact arc '+str(y),track,'satin_nickel')
 for i in range(9):
  a=math.radians(200+i*17.5);x=12.4*math.cos(a);z=18+12.4*math.sin(a)
  c.add('contact staking rivet '+str(i),c.cyl(.65,4.5,x,-2.25,z,axis=(0,1,0)),'brass')
 for x in (-12,12):c.add('frame stand off '+str(x),c.cyl(1.4,7.5,x,-3.75,22,axis=(0,1,0)),'steel')
 c.add('lever pivot',c.cyl(2,7,0,-3.5,24,axis=(0,1,0)),'satin_nickel')
 lever=c.fillet(c.box(4.7498,1.27,21.875,0,0,24),.25);c.add('neutral lever blade',lever,'steel')
 for i,(pin,point) in enumerate(r['terminals'].items()):
  x,y,z=point;c.add('radial clip standoff '+str(i),c.tube_path([(x*.88,0,18+(z-18)*.88),point],.55),'brass');terminal(pin,point,width=2.4,height=3.4)
 c.add('detent follower',c.cyl(1,4,2,-2,26,axis=(0,1,0)),'steel')

def jack(r):
 # Original assembly based on documented TS form; fine spring geometry remains provisional.
 frame=c.box(22,.9,10,-1,-5,3).fuse(c.box(1.2,13,12,9,0,2));frame=frame.cut(c.cyl(3.2,4,7,0,8,axis=(1,0,0)))
 c.add('formed open sleeve frame',c.fillet(frame,.2),'satin_nickel')
 c.add('sleeve plug bushing',c.ring(4.7625,3.175,6.35,8,0,8,axis=(1,0,0)),'satin_nickel')
 c.add('3 8 32 bushing helix',c.thread(4.7625,5.8,25.4/32,x=8,z=8,axis='x'),'nickel')
 for x in (-4,0):
  c.add('insulating phenolic contact washer '+str(x),c.ring(5.5,3.25,1.1,x,0,8,axis=(1,0,0)),'phenolic')
  c.add('contact spacing ring '+str(x),c.ring(5.4,3.3,.35,x+1.1,0,8,axis=(1,0,0)),'satin_nickel')
 washer=c.ring(6.35,4.9,.5);washer.rotate(V(),V(0,1,0),90);washer.translate(V(10,0,8));c.add('plain mounting washer',washer,'nickel')
 nut=c.hexnut(7,4.8,1.8,0);nut.rotate(V(),V(0,1,0),90);nut.translate(V(11,0,8));c.add('hex mounting nut',nut,'nickel')
 profile=[V(-11,-1,3),V(-11,-1,14),V(-7,-1,16),V(-2,-1,12),V(3,-1,12),V(3,-1,11.4),V(-2,-1,11.4),V(-7,-1,15.3),V(-10.4,-1,13.7),V(-10.4,-1,3)];profile.append(profile[0]);c.add('independent tip contact leaf',Part.Face(Part.makePolygon(profile)).extrude(V(0,2,0)),'phosphor_bronze')
 c.add('tip contact dimple',Part.makeSphere(.8,V(-7,0,14.7)),'satin_nickel')
 for pin,point in r['terminals'].items():
  x,y,z=point;c.add('isolated '+pin+' solder strap',c.box(1.5,7,.7,x,3.5,2.65),'tinned_copper');terminal(pin,point)

selected=os.environ.get('DIYILC_MODEL_FILTER');out=ROOT/'build/modeling/phase82_meshes.json';data=json.loads(out.read_text()) if selected and out.exists() else []
for r in recipes():
 if selected and r['id']!=selected:continue
 c.doc=App.newDocument('phase82_'+r['id'].replace('.','_'));c.parts=[];c.notes=[]
 fn=pot if r['id'].startswith('potentiometer') else radial if r['id'].startswith('capacitor') and 'vintage' not in r['id'] else axial if r['id'].startswith(('resistor','capacitor')) else pickup if r['id'].startswith('pickup') else switch if r['id'].startswith('switch') else jack
 fn(r);c.doc.recompute();c.doc.saveAs(str(ROOT/'assets/source'/('phase82.'+r['id']+'.FCStd')))
 data=[a for a in data if a['id']!=r['id']];data.append({'id':r['id'],'parts':c.parts,'notes':c.notes,'source_units':'mm'})
 App.closeDocument(c.doc.Name);print('Authored '+r['id'],flush=True)
out.write_text(json.dumps(data,separators=(',',':')),encoding='utf-8');print('Phase 8.2 CAD authoring finished',flush=True)
