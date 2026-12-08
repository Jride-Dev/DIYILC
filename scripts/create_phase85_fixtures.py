"""Independently authored tiny connectivity exercises, not vendor circuits or functioning designs."""
import json
from pathlib import Path
from xml.etree.ElementTree import Element,SubElement,tostring

ROOT=Path(__file__).resolve().parents[1]/'src/diyilc/assets/schematics'

def write(name,parts,nets):
    root=Element('export',version='E');components=SubElement(root,'components');libs=SubElement(root,'libparts')
    seen=set()
    for ref,symbol,value,pins,description in parts:
        lib,part=symbol.split(':');c=SubElement(components,'comp',ref=ref);SubElement(c,'value').text=value;SubElement(c,'libsource',lib=lib,part=part)
        if symbol not in seen:
            node=SubElement(libs,'libpart',lib=lib,part=part);SubElement(node,'description').text=description;pinlist=SubElement(node,'pins')
            for number,function in pins.items():SubElement(pinlist,'pin',num=number,name=function,type='passive')
            seen.add(symbol)
    nodelist=SubElement(root,'nets')
    for i,(name_,members) in enumerate(nets.items(),1):
        net=SubElement(nodelist,'net',code=str(i),name=name_)
        for value in members:
            ref,pin=value.split(':');SubElement(net,'node',ref=ref,pin=pin)
    ROOT.mkdir(parents=True,exist_ok=True);(ROOT/(name+'.xml')).write_bytes(tostring(root,encoding='utf-8',xml_declaration=True))
    # This oracle is authored from circuit declarations, never computed by import or graph code.
    expected={'components':{ref:{'value':v,'pins':p} for ref,s,v,p,d in parts},'nets':list(nets.values())}
    (ROOT/(name+'.expected.json')).write_text(json.dumps(expected,indent=2)+'\n',encoding='utf-8')

R=lambda ref,value:(ref,'Device:R',value,{'1':'~','2':'~'},'Resistor')
C=lambda ref,value:(ref,'Device:C',value,{'1':'~','2':'~'},'Capacitor')
B=('B1','Device:Battery','9V',{'1':'+','2':'-'},'Battery')
J=lambda ref:(ref,'Connector:AudioJack2','Audio',{'1':'T','2':'S'},'Mono jack')
Q=('Q1','Transistor_BJT:Authored_NPN','NPN',{'11':'B','22':'C','33':'E'},'NPN transistor; fixture uses unusual explicit pins')
P=('RV1','Device:R_Potentiometer','100k',{'1':'1','2':'2','3':'3'},'Potentiometer')
write('A_passive',[R('R1','4k7'),C('C1','100nF')],{'IN':['R1:1'],'MID':['R1:2','C1:1'],'GND':['C1:2']})
write('B_audio',[J('J1'),J('J2'),R('R1','10k'),C('C1','100nF')],{'IN':['J1:1','C1:1'],'MID':['C1:2','R1:1'],'OUT':['R1:2','J2:1'],'GND':['J1:2','J2:2']})
write('C_primary_booster',[B,J('J1'),J('J2'),C('C1','100nF'),R('R1','4k7'),Q,P],{
    '+9V':['B1:1','R1:1'],'INPUT':['J1:1','C1:1'],'BASE':['C1:2','Q1:11'],'COLLECTOR':['R1:2','Q1:22','RV1:1'],
    'OUTPUT':['RV1:2','J2:1'],'GND':['B1:2','J1:2','J2:2','Q1:33','RV1:3']})
write('D_dual_opamp',[('U1','Amplifier_Operational:TL072','TL072',{'1':'OUT_A','2':'IN-_A','3':'IN+_A','4':'V-','5':'IN+_B','6':'IN-_B','7':'OUT_B','8':'V+'},'Dual opamp'),R('R1','10k')],{
    'VCC':['U1:8'],'VEE':['U1:4'],'A_IN':['U1:3','R1:1'],'A_FB':['U1:1','U1:2','R1:2'],'B_IN':['U1:5'],'B_FB':['U1:6','U1:7']})
write('E_fuzz',[B,Q,R('R1','1M'),C('C1','2u2')],{'+9V':['B1:1','R1:1'],'BIAS':['R1:2','Q1:11','C1:2'],'INPUT':['C1:1'],'OUTPUT':['Q1:22'],'GND':['B1:2','Q1:33']})
write('F_tube_hv',[('V1','Device:Vacuum_Tube_Triode','Triode',{'1':'A','2':'G','3':'K'},'Triode vacuum tube'),('B1','Device:Battery','350V',{'1':'+','2':'-'},'HV fixture source'),R('R1','100k')],{
    'B+':['B1:1','R1:1'],'ANODE':['R1:2','V1:1'],'GRID':['V1:2'],'GND':['V1:3','B1:2']})
write('G_guitar',[('PU1','DIYILC:SingleCoil','Single coil',{'H':'hot','S':'shield'},'Single coil pickup'),P,J('J1')],{
    'HOT':['PU1:H','RV1:1'],'OUT':['RV1:2','J1:1'],'GND':['RV1:3','J1:2'],'SHIELD':['PU1:S']})
write('H_multicore',[('PU1','DIYILC:MultiCoil','Two coils',{'A+':'coil_a_start','A-':'coil_a_finish','B+':'coil_b_start','B-':'coil_b_finish','SH':'shield'},'Multi coil pickup'),J('J1')],{
    'OUT':['PU1:A+','J1:1'],'LINK':['PU1:A-','PU1:B+'],'GND':['PU1:B-','J1:2'],'SHIELD':['PU1:SH']})

# Two more serializations of the independently declared primary circuit.
from xml.etree.ElementTree import fromstring
root=fromstring((ROOT/'C_primary_booster.xml').read_bytes())
def q(value):return json.dumps(value)
def expression(node):
    attributes=' '.join('('+key+' '+q(value)+')' for key,value in node.attrib.items())
    return '('+node.tag+' '+attributes+' '+(' '.join(expression(n) for n in node) if len(node) else q(node.text or ''))+')'
(ROOT/'C_primary_booster.net').write_text(expression(root)+'\n',encoding='utf-8')
libraries=[];symbols=[];labels=[];anchors={}
for lib in root.findall('./libparts/libpart'):
    name=lib.get('lib')+':'+lib.get('part');part=lib.get('part');pins=[]
    for i,pin in enumerate(lib.findall('./pins/pin')):
        pins.append('(pin passive line (at -10 '+str(-i*5)+' 0) (length 2.54) (name '+q(pin.get('name'))+') (number '+q(pin.get('num'))+'))')
    libraries.append('(symbol '+q(name)+' (property "Description" '+q(lib.findtext('description'))+') (symbol '+q(part+'_1_1')+' '+' '.join(pins)+'))')
for i,c in enumerate(root.findall('./components/comp')):
    ref=c.get('ref');lib=c.find('libsource');name=lib.get('lib')+':'+lib.get('part');x=(i%4)*40;y=(i//4)*40
    symbols.append('(symbol (lib_id '+q(name)+') (at '+str(x)+' '+str(y)+' 0) (unit 1) (property "Reference" '+q(ref)+') (property "Value" '+q(c.findtext('value'))+'))')
    match=next(n for n in root.findall('./libparts/libpart') if n.get('lib')==lib.get('lib') and n.get('part')==lib.get('part'))
    for j,pin in enumerate(match.findall('./pins/pin')):anchors[(ref,pin.get('num'))]=(x-10,y+j*5)
for net in root.findall('./nets/net'):
    for p in net.findall('node'):
        x,y=anchors[(p.get('ref'),p.get('pin'))];labels.append('(label '+q(net.get('name'))+' (at '+str(x)+' '+str(y)+' 0))')
(ROOT/'C_primary_booster.kicad_sch').write_text('(kicad_sch (version 20250114) (generator "DIYILC_authored_fixture") (lib_symbols '+' '.join(libraries)+') '+' '.join(symbols+labels)+')\n',encoding='utf-8')

if __name__=='__main__':print(ROOT)
