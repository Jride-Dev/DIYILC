"""Headless FreeCAD authoring for six original generic reference assemblies (millimeters).
Run: freecadcmd scripts/modeling/author_reference_cad.py
No manufacturer photographs or CAD are embedded or traced.
"""
import FreeCAD as App,Part,math,json,os
from pathlib import Path
ROOT=Path('F:/DIYILC');(ROOT/'build/modeling').mkdir(parents=True,exist_ok=True);OUT=ROOT/'assets/source';OUT.mkdir(parents=True,exist_ok=True)
V=App.Vector
selected=os.environ.get('DIYILC_MODEL_FILTER')
mesh_path=ROOT/'build/modeling/reference_meshes.json'
DATA=json.loads(mesh_path.read_text(encoding='utf-8')) if selected and mesh_path.exists() else []
doc=None;parts=[];notes=[];CAD_TOLERANCE=.12

def add(name,shape,material='nickel',export=True):
    if shape.isNull() or not shape.isValid():raise ValueError('Invalid CAD solid '+name)
    obj=doc.addObject('PartDesign::Feature',name.replace(' ','_'));obj.Label=name;obj.Shape=shape
    obj.addProperty('App::PropertyString','SurfaceMaterial');obj.SurfaceMaterial=material
    obj.addProperty('App::PropertyBool','RuntimeBody');obj.RuntimeBody=export
    if export:
        points,triangles=shape.tessellate(CAD_TOLERANCE)
        parts.append({'name':name,'material':material,'vertices_mm':[[p.x,p.y,p.z] for p in points],'triangles':[list(t) for t in triangles]})
    return shape

def box(w,d,h,x=0,y=0,z=0):return Part.makeBox(w,d,h,V(x-w/2,y-d/2,z))
def cyl(radius,height,x=0,y=0,z=0,axis=(0,0,1)):return Part.makeCylinder(radius,height,V(x,y,z),V(*axis))
def fillet(shape,r):
    try:return shape.makeFillet(r,shape.Edges)
    except Exception:notes.append('Some fillet edges omitted by CAD kernel');return shape

def rounded(w,d,h,r,x=0,y=0,z=0):
    shape=box(w,d,h,x,y,z)
    edges=[e for e in shape.Edges if e.BoundBox.ZLength>h*.99 and e.BoundBox.XLength<1e-7 and e.BoundBox.YLength<1e-7]
    return shape.makeFillet(r,edges)

def ring(ro,ri,h,x=0,y=0,z=0,axis=(0,0,1)):return cyl(ro,h,x,y,z,axis).cut(cyl(ri,h+.02,x,y,z-.01 if axis==(0,0,1) else z,axis))
def hexnut(ro,ri,h,z):
    points=[V(math.cos(i*math.pi/3)*ro,math.sin(i*math.pi/3)*ro,z) for i in range(7)]
    return Part.Face(Part.makePolygon(points)).extrude(V(0,0,h)).cut(cyl(ri,h+.1,z=z-.05))
def thread(radius,height,pitch,z=0,x=0,y=0,axis='z'):
    helix=Part.makeHelix(pitch,height,radius)
    profile=Part.Wire(Part.makeCircle(.13,V(radius,0,0),V(0,1,0)))
    shape=Part.Wire(helix.Edges).makePipeShell([profile],True,False)
    if axis=='x':shape.rotate(V(0,0,0),V(0,1,0),90)
    shape.translate(V(x,y,z));return shape

def tube_path(points,radius):
    # Swept, segmented contact/lead path, with spherical joining bends.
    shapes=[]
    for a,b in zip(points,points[1:]):
        delta=V(*b)-V(*a);shapes.append(Part.makeCylinder(radius,delta.Length,V(*a),delta.normalize()))
    for p in points[1:-1]:shapes.append(Part.makeSphere(radius,V(*p)))
    return Part.makeCompound(shapes)

def lug(name,x,y,z):
    plate=fillet(box(3.2,2.5,.7,x,y,z-.35),.2).cut(cyl(.65,1,x,y,z-.5))
    add(name,plate,'tinned_copper',False)

def pot():
    add('rolled steel housing',fillet(ring(12,10.9,9.5),.18),'steel')
    add('rear solderable cover',fillet(cyl(11.8,.8,z=0),.15),'tinned_copper')
    add('rolled cover lip',ring(12.05,11.5,.7,z=.5),'nickel')
    add('phenolic rotor board',fillet(box(19,6,1.5,0,11,1),.3),'phenolic')
    add('front bearing plate',cyl(11.7,.75,z=9.25),'steel')
    add('brass threaded bushing',ring(4,3.05,6,z=10),'brass')
    add('bushing helical thread',thread(4,5.5,.75,z=10.1),'brass')
    add('plain washer',ring(6.6,4.1,.6,z=10.2),'nickel')
    add('mounting hex nut',hexnut(6.8,4.1,1.5,11.1),'nickel')
    shaft=cyl(3,15,z=16).cut(box(1,8,8,0,0,24))
    for i in range(24):
        angle=i*math.tau/24;shaft=shaft.cut(cyl(.17,8,2.96*math.cos(angle),2.96*math.sin(angle),24))
    add('split knurled shaft',shaft,'brass')
    for i in range(8):
        angle=i*math.tau/8;shape=box(2.6,1.2,2,11*math.cos(angle),11*math.sin(angle),1);shape.rotate(V(11*math.cos(angle),11*math.sin(angle),1),V(0,0,1),i*45)
        add('cover crimp '+str(i),fillet(shape,.15),'steel')
    for i,x in enumerate((-6,0,6)):
        add('lug riser '+str(i),box(1.8,3,.6,x,13,1.7),'brass');lug('electrical lug '+str(i),x,15,2)
    lug('case ground',0,-8.4,10)

def capacitor():
    # Original convex dipped ceramic profile: 12 mm diameter x 3 mm thickness.
    sphere=Part.makeSphere(6);matrix=App.Matrix();matrix.A22=.25;sphere=sphere.transformGeometry(matrix);sphere.translate(V(0,0,6))
    add('dipped ceramic lentil',sphere,'ceramic')
    for i,x in enumerate((-2.5,2.5)):
        add('lead entry coating '+str(i),fillet(cyl(.65,2.1,x,0,-.2),.15),'epoxy')
    # Original construction marking, not an unverified capacitance or voltage claim.
    glyphs={'D':[(0,0),(0,2),(.6,2),(.9,1.5),(.9,.5),(.6,0),(0,0)],'I':[(0,0),(.8,0),(.4,0),(.4,2),(0,2),(.8,2)],'S':[(.8,2),(0,2),(0,1),(.8,1),(.8,0),(0,0)],'C':[(.8,2),(0,2),(0,0),(.8,0)]}
    for i,letter in enumerate('DISC'):
        points=[]
        for x,z in glyphs[letter]:
            x=x+i*1.15-2.15;z+=5
            y=-1.5*math.sqrt(max(.01,1-(x*x+(z-6)**2)/36))-.02
            points.append((x,y,z))
        add('printed '+letter+str(i),tube_path(points,.035),'ink')


def resistor():
    profile=[V(-3.15,0,1.15),V(-3.15,.6,1.15),V(-2.9,.95,1.15),V(-2.5,1.15,1.15),V(2.5,1.15,1.15),V(2.9,.95,1.15),V(3.15,.6,1.15),V(3.15,0,1.15)]
    profile.append(profile[0]);shape=Part.Face(Part.makePolygon(profile)).revolve(V(0,0,1.15),V(1,0,0),360)
    add('shaped metal film coating',fillet(shape,.15),'resistor_coating')
    for i,x in enumerate((-3.12,2.77)):
        add('crimped end cap '+str(i),ring(.65,.25,.35,x,0,1.15,axis=(1,0,0)),'tinned_copper')
    # Color bands remain runtime value-derived geometry; never bake a stale resistance marking.

def pickup():
    base=fillet(box(70,38,1),.4)
    for x in (-40,40):
        tab=box(12,9,1,x,0).cut(cyl(1.7,2,x,0,-.2));add('pierced mounting tab '+str(x),tab,'nickel')
    add('nickel baseplate',base,'nickel')
    for row,y in enumerate((-9,9)):
        add('bobbin lower flange '+str(row),rounded(67,16,1.2,6.5,0,y,1.2),'bobbin_plastic')
        add('bobbin upper flange '+str(row),rounded(67,16,1.3,6.5,0,y,14.5),'bobbin_plastic')
        add('coil former '+str(row),rounded(60,12,12,5.8,0,y,2.5),'bobbin_plastic')
        add('wrapped coil '+str(row),rounded(63,14,11,6,0,y,3),'winding_copper')
        for layer in range(5):
            winding=rounded(63.15,14.15,.08,6,0,y,3.5+layer*2)
            add('winding seam '+str(row)+' '+str(layer),winding,'winding_copper')
        for i in range(6):
            x=(i-2.5)*9.8
            if row:
                pole=cyl(2,2,x,y,15.2).cut(box(3.4,.65,.65,x,y,16.65))
                add('adjustable slotted pole '+str(i),fillet(pole,.08),'nickel')
            else:add('flush magnetic slug '+str(i),fillet(cyl(2,1.5,x,y,15.3),.12),'nickel')
    add('cable grommet',ring(2.0,1.2,3,28,17,1),'rubber')
    add('cable exit sleeve',tube_path([(28,17,2),(30,20,1),(33,22,1)],1.1),'pvc')

def switch():
    # Open-frame neutral-pose example; five-position electrical sequence is retained separately.
    frame=box(40,4,1.1,0,0,13)
    for x in (-17,17):frame=frame.cut(cyl(1.6,2,x,0,12.8))
    add('pierced mounting frame',fillet(frame,.15),'steel')
    for y in (-6,6):
        add('folded support rail '+str(y),fillet(box(34,.8,9,0,y,4),.2),'steel')
    for z in (3.5,7.5):
        wafer=fillet(box(30,14,1,0,0,z),2)
        for x in (-12,12):wafer=wafer.cut(cyl(1,2,x,0,z-.1))
        add('phenolic contact wafer '+str(z),wafer,'phenolic')
        add('copper contact track '+str(z),ring(5.2,4.25,.15,0,0,z+1),'copper')
        for i in range(5):
            a=(i-2)*.28;add('detent rivet '+str(z)+' '+str(i),cyl(.55,.5,7*math.sin(a),7*math.cos(a)-2,z+1),'brass')
    for x in (-12,12):add('wafer standoff '+str(x),cyl(.9,9,x,0,3),'brass')
    add('lever pivot',cyl(2.2,14,0,-7,10,axis=(0,1,0)),'steel')
    lever=fillet(box(3,1.3,18,0,0,10),.5);add('neutral lever blade',lever,'steel')
    add('molded lever tip',fillet(box(7,4,8,0,0,25),1.2),'abs')
    for y in (-11,11):
        for i,x in enumerate((-7.5,-2.5,2.5,7.5)):
            add('terminal spring strap '+str(y)+' '+str(i),box(1.5,4,.5,x,y*.8,2.8),'brass');lug('electrical '+str(y)+' '+str(i),x,y,3)

def jack():
    # Generic open-frame TS. X is the plug insertion axis; tip and sleeve stay independent.
    frame=box(22,1,12,-1,-6,1).fuse(box(2,14,12,9,0,1))
    frame=frame.cut(cyl(3.3,4,7,0,7,axis=(1,0,0)))
    add('open formed jack frame',fillet(frame,.25),'nickel')
    add('threaded sleeve bushing',ring(4.7,3.25,7,8,0,7,axis=(1,0,0)),'nickel')
    add('bushing thread',thread(4.7,6,.8,z=7,x=8,axis='x'),'nickel')
    washer=ring(6.4,4.8,.6);washer.rotate(V(0,0,0),V(0,1,0),90);washer.translate(V(10,0,7));add('mounting washer',washer,'steel')
    nut=hexnut(6.7,4.8,1.7,0);nut.rotate(V(0,0,0),V(0,1,0),90);nut.translate(V(11,0,7));add('mounting nut',nut,'nickel')
    for x in (-5,0):add('phenolic separation washer '+str(x),cyl(5.5,1,x,0,7,axis=(1,0,0)).cut(cyl(3.25,2,x-.2,0,7,axis=(1,0,0))),'phenolic')
    # Leaf contact profile is a bent strip, not an insulating block or a photograph.
    profile=[V(-12,-1,3),V(-12,-1,13),V(-8,-1,15),V(-3,-1,11),V(1,-1,11),V(1,-1,10.4),V(-3,-1,10.4),V(-8,-1,14.2),V(-11.4,-1,12.7),V(-11.4,-1,3)]
    profile.append(profile[0]);add('independent bent tip spring',Part.Face(Part.makePolygon(profile)).extrude(V(0,2,0)),'nickel')
    add('tip contact button',fillet(cyl(1.2,1,-8,0,13.3),.18),'nickel')
    add('tip lug strap',box(1.4,7,.6,-11,4,2.7),'tinned_copper');add('sleeve lug strap',box(1.4,7,.6,7,4,2.7),'tinned_copper')
    lug('tip solder eyelet',-11,7,3);lug('sleeve solder eyelet',7,7,3)

if __name__=='__main__':
    for key,fn in [('potentiometer.24_split',pot),('capacitor.disc_12',capacitor),('resistor.axial_metal_0p25',resistor),('pickup.traditional_49',pickup),('switch.blade5_open',switch),('jack.open_ts',jack)]:
        if selected and key!=selected:continue
        DATA=[row for row in DATA if row['id']!=key]
        doc=App.newDocument('asset_'+key.replace('.','_'));parts=[];notes=[]
        fn();doc.recompute();doc.saveAs(str(OUT/(key+'.FCStd')))
        DATA.append({'id':key,'parts':parts,'notes':notes,'source_units':'mm','authoring':'Original parametric FreeCAD Python solids; generic provisional dimensions'})
        App.closeDocument(doc.Name);print('Authored '+key,flush=True)
    (ROOT/'build/modeling/reference_meshes.json').write_text(json.dumps(DATA,separators=(',',':')),encoding='utf-8')
    print('Six original editable CAD assemblies saved',flush=True)
