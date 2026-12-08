"""Explicitly selected provisional package shapes, never manufacturer-specific assets."""
import math
from .model import Definition,ElectricalSpecification

def generic_packages():
    specifications={
        'battery_9v':('9V battery',(26.5,17.5,48.5),{'+':(-6,0,50),'-':(6,0,50)}, {'+':'positive','-':'negative'}),
        'battery_snap':('Battery snap',(26,15,6),{'+':(-6,0,7),'-':(6,0,7)}, {'+':'positive','-':'negative'}),
        'axial_diode':('Axial diode',(8,3,3),{'K':(-10,0,1.5),'A':(10,0,1.5)},{'K':'cathode','A':'anode'}),
        'led':('LED',(5,5,8),{'K':(-1.27,0,-4),'A':(1.27,0,-4)},{'K':'cathode','A':'anode'}),
        'to92':('TO-92 (lead order unspecified)',(5,4,5),{str(i+1):((i-1)*1.27,0,-5) for i in range(3)},{}),
        'to220':('TO-220 (lead order unspecified)',(10,4.5,16),{str(i+1):((i-1)*2.54,0,-5) for i in range(3)},{}),
        'dip8':('DIP-8 (explicit IC pin map required)',(10,7.6,4),{str(i+1):((-3.81 if i<4 else 3.81),((i if i<4 else 7-i)-1.5)*2.54,-3) for i in range(8)},{}),
        'pin_header':('Four-pin header',(10.16,2.54,3),{str(i+1):((i-1.5)*2.54,0,8) for i in range(4)},{}),
        'dc_jack':('DC jack (3 isolated contacts)',(14,10,10),{'1':(-5,-6,1),'2':(0,-6,1),'3':(5,-6,1)},{}),
        'tube_socket':('Nine-pin tube socket',(24,24,8),{str(i+1):(9*math.cos(i*math.tau/10),9*math.sin(i*math.tau/10),-3) for i in range(9)},{}),
    }
    result={}
    for key,(name,size,pins,roles) in specifications.items():
        result['generic851.'+key]=Definition(name=name+' — generic / provisional',category='Explicit generic packages',shape='module',dimensions=size,terminals=pins,
            properties={'generic_package':key,'package_status':'Generic dimensions and orientation provisional; not manufacturer verified'},
            color='#272b30',dimension_source='Explicitly selected generic representation; provisional dimensions, mounting and lead order require physical verification',
            electrical_specification=ElectricalSpecification(id='generic851.'+key,terminal_roles={p:roles.get(p,'unspecified physical lead') for p in pins}))
    return result

def solids(definition):
    kind=definition.properties['generic_package'];w,d,h=definition.dimensions;metal='#b9bcc0';black='#272b30';red='#b52c36'
    if kind in ('battery_9v','battery_snap'):
        yield 'box',(0,0,h*.45),(w,d,h*.9),black
        yield 'box',(0,0,h*.94),(w,d,h*.12),'#ad9f6a'
        for i,x in enumerate((-6,6)):
            yield 'cylinder',(x,0,h+1),(4 if i==0 else 6,4 if i==0 else 6,2),metal
        if kind=='battery_9v':yield 'box',(0,-d/2-.1,h*.48),(w*.8,.3,h*.45),'#8a362e'
    elif kind=='axial_diode':
        yield 'box',(0,0,h/2),(w,d,h),black
        yield 'box',(-w*.35,0,h/2),(1,d+.1,h+.1),'#c4c4c4'
    elif kind=='led':
        yield 'cylinder',(0,0,3),(w,d,6),red
        yield 'sphere',(0,0,6),(w,d,4),red
        yield 'cylinder',(0,0,.5),(w+1,d+1,1),red
    elif kind=='to92':
        yield 'cylinder',(0,0,h/2),(w,d,h),black
        yield 'box',(0,-d*.3,h/2),(w*.8,d*.4,h),black
    elif kind=='to220':
        yield 'box',(0,0,h*.38),(w,d,h*.76),black
        yield 'box',(0,0,h*.85),(w,d*.3,h*.3),metal
        yield 'cylinder',(0,0,h+.1),(3,3,.3),'#63676b'
    elif kind=='dip8':
        yield 'box',(0,0,h/2),(w,d*.75,h),black
        yield 'cylinder',(-w*.35,-d*.15,h+.1),(1,1,.3),'#8b8d90'
    elif kind=='pin_header':
        yield 'box',(0,0,h/2),(w,d,h),black
    elif kind=='dc_jack':
        yield 'box',(0,0,h/2),(w,d,h),black
        yield 'cylinder',(0,0,h+.2),(7,7,.4),metal
        yield 'cylinder',(0,0,h+.5),(5,5,.4),'#111111'
    elif kind=='tube_socket':
        yield 'cylinder',(0,0,h/2),(w,d,h),'#ded9c7'
        yield 'cylinder',(0,0,h+.2),(9,9,.4),metal
        for x,y,z in definition.terminals.values():yield 'cylinder',(x,y,h+.2),(2,2,.5),'#535555'
    for x,y,z in definition.terminals.values():
        if z<0:yield 'box',(x,y,z/2),(.65,.65,-z),metal
        elif kind=='pin_header':yield 'box',(x,y,(h+z)/2),(.65,.65,z-h),'#d8b654'
