"""Authored drawings and separate electrical oracles; no importer code is used here."""
import json,math,io
from pathlib import Path
from xml.sax.saxutils import escape
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.utils import ImageReader
from PIL import Image,ImageDraw,ImageFont

ROOT=Path(__file__).resolve().parents[1]/'src/diyilc/assets/visual_corpus';ROOT.mkdir(parents=True,exist_ok=True)
FONT=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',14)
def part(ref,kind,value,pins,package='',mapping=None):return dict(reference=ref,kind=kind,value=value,functions=pins,package=package,pin_map=mapping or {})
pedal=[part('B1','battery','9V',{'1':'positive','2':'negative'},'generic851.battery_9v',{'1':'+','2':'-'}),part('J1','mono_jack','Input',{'1':'tip','2':'sleeve'},'jack-ts',{'1':'tip','2':'sleeve'}),part('J2','mono_jack','Output',{'1':'tip','2':'sleeve'},'jack-ts',{'1':'tip','2':'sleeve'}),part('C1','capacitor','100nF',{'1':'unknown','2':'unknown'},'cap-47',{'1':'a','2':'b'}),part('R1','resistor','4k7',{'1':'unknown','2':'unknown'},'res-4700',{'1':'a','2':'b'}),part('Q1','npn','2N3904',{'11':'base','22':'collector','33':'emitter'},'generic851.to92',{'11':'1','22':'2','33':'3'}),part('RV1','potentiometer','100k',{'1':'lug_1','2':'wiper','3':'lug_3'})]
pedal_nets={'+9V':['B1:1','R1:1'],'INPUT':['J1:1','C1:1'],'BASE':['C1:2','Q1:11'],'COLLECTOR':['R1:2','Q1:22','RV1:1'],'OUTPUT':['RV1:2','J2:1'],'GND':['B1:2','J1:2','J2:2','Q1:33','RV1:3']}
amp=[part('J1','mono_jack','Input',{'1':'tip','2':'sleeve'}),part('V1','tube','Triode',{'1':'plate','2':'grid','3':'cathode'}),part('R1','resistor','100k',{'1':'unknown','2':'unknown'}),part('C1','capacitor','22nF',{'1':'unknown','2':'unknown'}),part('C2','polarized_capacitor','10uF',{'1':'positive','2':'negative'}),part('B1','dc_source','350V',{'1':'positive','2':'negative'}),part('J2','mono_jack','Output',{'1':'tip','2':'sleeve'})]
amp_nets={'INPUT':['J1:1','C1:1'],'GRID':['C1:2','V1:2'],'B+':['B1:1','R1:1'],'PLATE':['R1:2','V1:1','C2:1'],'OUTPUT':['C2:2','J2:1'],'GND':['J1:2','J2:2','B1:2','V1:3']}
pickup_pins={'coil_a_start':'coil_a_start','coil_a_finish':'coil_a_finish','coil_b_start':'coil_b_start','coil_b_finish':'coil_b_finish','shield':'shield'}
switch_pins={p:p for p in ('pole_a_throw_1','pole_a_throw_2','pole_a_throw_3','pole_a_common','pole_b_common','pole_b_throw_1','pole_b_throw_2','pole_b_throw_3')}
guitar=[part(ref,'humbucker','Two coils',pickup_pins,'production.pickup.traditional_49',{p:p for p in pickup_pins}) for ref in ('PU1','PU2')]+[part('SW1','selector','Selector',switch_pins,'production.switch.blade5_open',{p:p for p in switch_pins}),part('RV1','potentiometer','250k',{'1':'lug_1','2':'wiper','3':'lug_3','case':'case_ground'},'pot-250-audio',{'1':'1','2':'2','3':'3','case':'case'}),part('C1','capacitor','47nF',{'1':'unknown','2':'unknown'},'cap-47',{'1':'a','2':'b'}),part('J1','mono_jack','Output',{'tip':'tip','sleeve':'sleeve'},'jack-ts',{'tip':'tip','sleeve':'sleeve'})]
guitar_nets={'NECK':['PU1:coil_a_start','SW1:pole_a_throw_1'],'BRIDGE':['PU2:coil_a_start','SW1:pole_a_throw_2'],'SERIES_N':['PU1:coil_a_finish','PU1:coil_b_start'],'SERIES_B':['PU2:coil_a_finish','PU2:coil_b_start'],'VOLUME':['SW1:pole_a_common','RV1:1','C1:1'],'OUT':['RV1:2','J1:tip'],'GND':['PU1:coil_b_finish','PU2:coil_b_finish','PU1:shield','PU2:shield','RV1:3','RV1:case','C1:2','J1:sleeve'],'SPARE':['SW1:pole_a_throw_3'],'B_COMMON':['SW1:pole_b_common'],'B1':['SW1:pole_b_throw_1'],'B2':['SW1:pole_b_throw_2'],'B3':['SW1:pole_b_throw_3']}

def draw(name,parts,nets):
    width,height=1000,720;image=Image.new('RGB',(width,height),'white');painter=ImageDraw.Draw(image);svg=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 720">'];primitives=[]
    def line(points):painter.line(points,fill='black',width=2);svg.append('<polyline fill="none" stroke="black" stroke-width="2" points="'+' '.join(f'{x},{y}' for x,y in points)+'"/>');primitives.append(('line',points))
    def text(x,y,value):painter.text((x,y-14),value,font=FONT,fill='black');svg.append(f'<text x="{x}" y="{y}" font-size="14">{escape(value)}</text>');primitives.append(('text',(x,y,value)))
    text(30,30,name.upper()+' — authored connectivity exercise; not a proven working circuit')
    positions={};manual=[]
    for i,source in enumerate(parts):
        p=dict(source);x=125+(i%4)*245;y=130+(i//4)*290;pinlist=list(p['functions']);pins={}
        for j,pin in enumerate(pinlist):
            side=-1 if j%2==0 else 1;py=y-8*(len(pinlist)//2)+16*(j//2);pins[pin]=(x+side*52,py);line([(x+side*30,py),(x+side*52,py)]);text(x+side*52-15,py-5,pin);positions[p['reference']+':'+pin]=pins[pin]
        text(x-30,y-70,p['reference']);text(x-30,y-52,p['value'])
        kind=p['kind']
        if kind=='resistor':line([(x-30,y),(x-20,y),(x-15,y-10),(x-5,y+10),(x+5,y-10),(x+15,y+10),(x+20,y),(x+30,y)])
        elif 'capacitor' in kind:
            for px in (x-5,x+5):line([(px,y-23),(px,y+23)])
            line([(x-30,y),(x-5,y)]);line([(x+5,y),(x+30,y)])
            if kind=='polarized_capacitor':text(x-20,y-25,'+')
        elif kind in ('battery','dc_source'):
            line([(x-5,y-25),(x-5,y+25)]);line([(x+5,y-15),(x+5,y+15)]);text(x-28,y-25,'+')
        else:
            line([(x-30,y-30),(x+30,y-30),(x+30,y+30),(x-30,y+30),(x-30,y-30)]);text(x-25,y+3,kind[:8])
        p.update(bounds=(x-65,y-85,130,130),pins=pins,page=0);manual.append(p)
    paths=[]
    for index,(net,members) in enumerate(nets.items()):
        # Explicit matching net labels keep authored drawings readable; no proximity inference.
        for member in members:
            x,y=positions[member];text(x-10,y+23,net)
        for a,b in zip(members,members[1:]):paths.append({'endpoints':[a,b],'points':[positions[a],positions[b]],'name':net,'domain':'signal_ground' if net=='GND' else 'power' if net in ('+9V','B+') else 'signal'})
    line([(40,615),(190,615)]);line([(115,570),(115,660)]);text(30,690,'Crossing shown without a dot: UNKNOWN until reviewed; net labels above are explicit references.')
    svg.append('</svg>');(ROOT/(name+'.svg')).write_text('\n'.join(svg),encoding='utf-8');image.save(ROOT/(name+'.png'))
    (ROOT/(name+'.manual.json')).write_text(json.dumps({'components':manual,'routes':paths,'crossing':{'point':[115,615],'decision':'unconnected'}},indent=2)+'\n',encoding='utf-8')
    expected={'components':{p['reference']:{'kind':p['kind'],'value':p['value'],'pins':list(p['functions'])} for p in parts},'nets':list(nets.values()),'junctions':{'unknown_crossing':1,'connected':0,'unconnected_after_review':1}}
    (ROOT/(name+'.oracle.json')).write_text(json.dumps(expected,indent=2)+'\n',encoding='utf-8')
    canvas=Canvas(str(ROOT/(name+'.pdf')),pagesize=(width,height))
    for primitive,data in primitives:
        if primitive=='text':x,y,value=data;canvas.setFont('Helvetica',14);canvas.drawString(x,height-y,value.replace('—','-'))
        else:
            path=canvas.beginPath();path.moveTo(data[0][0],height-data[0][1])
            for x,y in data[1:]:path.lineTo(x,height-y)
            canvas.drawPath(path)
    canvas.showPage();canvas.setFont('Helvetica',18);canvas.drawString(40,height-50,'Page 2: separate ground domains and ambiguous value evidence')
    for i,value in enumerate(('GND','CHASSIS','PE','VREF','R? 4k7 or 47k?')):canvas.drawString(60,height-100-i*50,value)
    canvas.save()
    scan=Canvas(str(ROOT/(name+'_scan.pdf')),pagesize=(width,height));scan.drawImage(ImageReader(image),0,0,width,height);scan.save()
    image.resize((650,468)).save(ROOT/(name+'_low.jpg'),quality=55);image.rotate(12,expand=True,fillcolor='white').save(ROOT/(name+'_rotated.png'))

for name,parts,nets in [('pedal',pedal,pedal_nets),('amplifier',amp,amp_nets),('guitar',guitar,guitar_nets)]:draw(name,parts,nets)
mixed=Canvas(str(ROOT/'mixed.pdf'),pagesize=(1000,720));mixed.drawImage(str(ROOT/'pedal.png'),0,0,800,576);mixed.drawString(40,680,'Native mixed PDF annotation R1 4k7');mixed.save()
from pypdf import PdfReader,PdfWriter
writer=PdfWriter();page=writer.add_page(PdfReader(ROOT/'pedal.pdf').pages[0]);page.rotate(90)
with (ROOT/'rotated.pdf').open('wb') as output:writer.write(output)
(ROOT/'transforms.svg').write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="10 20 100 80"><g transform="translate(20 30)"><g transform="scale(2)"><line id="a" x1="0" y1="0" x2="10" y2="5"/><path d="M 0 10 h 10 v 10 z" fill="none" stroke="black"/><circle cx="10" cy="10" r="2"/><text x="2" y="4">R1</text></g></g></svg>',encoding='utf-8')
(ROOT/'crossings.svg').write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 140"><g stroke="black"><line x1="10" y1="50" x2="90" y2="50"/><line x1="50" y1="10" x2="50" y2="90"/><line x1="110" y1="50" x2="190" y2="50"/><line x1="150" y1="10" x2="150" y2="90"/><circle cx="150" cy="50" r="2" fill="black"/></g><text x="10" y="120">GND CHASSIS PE VREF</text><text x="10" y="135">R? 4k7 or 47k?</text></svg>',encoding='utf-8')
(ROOT/'crossings.oracle.json').write_text(json.dumps({'crossings':[{'point':[50,50],'electrical_decision':'UNKNOWN'},{'point':[150,50],'visible_dot':True,'electrical_decision':'Requires explicit conductor review'}],'ground_labels':['GND','CHASSIS','PE','VREF'],'automatic_connections':0},indent=2)+'\n',encoding='utf-8')
print(ROOT)
