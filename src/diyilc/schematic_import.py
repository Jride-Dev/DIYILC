"""Offline KiCad parsers. Unsupported electrical constructs fail visibly, never disappear."""
import base64,hashlib,json,math,re
from pathlib import Path
from xml.etree import ElementTree as ET
from .schematic_ir import SchematicIR,SourceReference,SourceComponent,SourcePin,SourceNet,PinReference
from .schematic_symbols import identify_symbol,pin_function,net_domain
from .schematic_values import extract_value

MAX_SOURCE_BYTES=20_000_000

def sexpr(text):
    pattern=re.compile(r'\s+|;[^\r\n]*|[()]|"(?:\\.|[^"\\])*"|[^\s()";]+')
    stack=[];roots=[];pos=0;count=0
    for match in pattern.finditer(text):
        if match.start()!=pos:raise ValueError('Invalid or unterminated S-expression string')
        pos=match.end();token=match.group()
        if token.isspace() or token.startswith(';'):continue
        count+=1
        if count>1_000_000:raise ValueError('Source expression exceeds parser limit')
        if token=='(':
            node=[]
            if stack:stack[-1].append(node)
            else:roots.append(node)
            stack.append(node)
            if len(stack)>128:raise ValueError('Source expression nesting exceeds parser limit')
        elif token==')':
            if not stack:raise ValueError('Unbalanced source expression')
            stack.pop()
        else:
            if not stack:raise ValueError('Atom outside source expression')
            stack[-1].append(json.loads(token) if token.startswith('"') else token)
    if pos!=len(text) or stack or len(roots)!=1:raise ValueError('Incomplete source expression')
    return roots[0]

def children(node,key):return [n for n in node[1:] if isinstance(n,list) and n and n[0]==key]
def child(node,key):return next(iter(children(node,key)),[key])
def atom(node,key,default=''):
    item=child(node,key);return str(item[1]) if len(item)>1 else default
def props(node):return {str(n[1]):str(n[2]) for n in children(node,'property') if len(n)>2}
def position(node):
    at=child(node,'at')
    if len(at)<3:raise ValueError('Missing explicit symbol/pin coordinate')
    values=tuple(float(v) for v in at[1:])
    if not all(math.isfinite(v) for v in values):raise ValueError('Nonfinite source coordinate')
    return values

def source_reference(path,raw,format,mode='structured'):
    return SourceReference(filename=Path(path).name,format=format,sha256=hashlib.sha256(raw).hexdigest(),content_base64=base64.b64encode(raw).decode(),recognition=mode)

def component(reference,symbol,value,properties=None,pins=None,description=''):
    kind=identify_symbol(symbol,description);number,unit=extract_value(value,kind)
    return SourceComponent(reference=reference,symbol=symbol,kind=kind,value_text=value,normalized_value=number,normalized_unit=unit,properties=properties or {},pins=pins or {})

def finalize(ir):
    for c in ir.components.values():
        if c.kind=="potentiometer":
            from .schematic_values import potentiometer
            _,letter=potentiometer(c.value_text)
            if letter:c.properties["taper_mark"]=letter
        for pin in c.pins.values():pin.function=pin_function(pin.function,c.kind,pin.number,c.symbol)
        if c.kind=='unknown':ir.issues.append(c.reference+': unresolved electrical symbol '+c.symbol)
        if c.normalized_unit and c.normalized_value is None:ir.issues.append(c.reference+': value not normalized: '+c.value_text)
    ir=SchematicIR.model_validate(ir.model_dump())
    ir.original_snapshot={'components':{k:c.model_dump(mode='json') for k,c in ir.components.items()},'nets':[n.model_dump(mode='json') for n in ir.nets]}
    return ir

def parse_netlist(source,root):
    ir=SchematicIR(source=source);libraries={}
    if isinstance(root,ET.Element):
        if root.tag!='export':raise ValueError('Expected KiCad XML export root')
        for lib in root.findall('./libparts/libpart'):
            key=lib.get('lib','')+':'+lib.get('part','');libraries[key]=(lib.findtext('description',''),{p.get('num'):SourcePin(number=p.get('num'),function=p.get('name','unknown'),electrical_type=p.get('type','unspecified')) for p in lib.findall('./pins/pin') if p.get('num')})
        for comp in root.findall('./components/comp'):
            ref=comp.get('ref','');lib=comp.find('libsource');symbol=(lib.get('lib','')+':'+lib.get('part','')) if lib is not None else ''
            properties={n.tag:n.text or '' for n in comp if n.tag in ('footprint','datasheet')}
            properties.update({n.get('name',''):n.text or '' for n in comp.findall('./fields/field')})
            if not ref or ref in ir.components:raise ValueError('Missing/duplicate component reference '+ref)
            description,pins=libraries.get(symbol,('',{}));ir.components[ref]=component(ref,symbol,comp.findtext('value',''),properties,{k:p.model_copy(deep=True) for k,p in pins.items()},description)
        nets=[(n.get('code',str(i)),n.get('name',''),[(p.get('ref',''),p.get('pin',''),p.get('pinfunction','unknown'),p.get('pintype','unspecified')) for p in n.findall('node')]) for i,n in enumerate(root.findall('./nets/net'))]
    else:
        if root[0]!='export':raise ValueError('Expected KiCad exported netlist')
        for lib in children(child(root,'libparts'),'libpart'):
            key=atom(lib,'lib')+':'+atom(lib,'part');libraries[key]=(atom(lib,'description'),{atom(p,'num'):SourcePin(number=atom(p,'num'),function=atom(p,'name','unknown'),electrical_type=atom(p,'type','unspecified')) for p in children(child(lib,'pins'),'pin')})
        for comp in children(child(root,'components'),'comp'):
            ref=atom(comp,'ref');lib=child(comp,'libsource');symbol=atom(lib,'lib')+':'+atom(lib,'part')
            if not ref or ref in ir.components:raise ValueError('Missing/duplicate component reference '+ref)
            properties={name:atom(comp,name) for name in ('footprint','datasheet') if atom(comp,name)}
            for field in children(child(comp,'fields'),'field'):properties[atom(field,'name')]=str(field[-1])
            description,pins=libraries.get(symbol,('',{}));ir.components[ref]=component(ref,symbol,atom(comp,'value'),properties,{k:p.model_copy(deep=True) for k,p in pins.items()},description)
        nets=[(atom(n,'code',str(i)),atom(n,'name'),[(atom(p,'ref'),atom(p,'pin'),atom(p,'pinfunction','unknown'),atom(p,'pintype','unspecified')) for p in children(n,'node')]) for i,n in enumerate(children(child(root,'nets'),'net'))]
    for code,name,nodes in nets:
        pins=[]
        for ref,num,function,type in nodes:
            if ref not in ir.components or not num:raise ValueError('Net references unknown component/pin '+ref+':'+num)
            c=ir.components[ref]
            if num not in c.pins:
                c.pins[num]=SourcePin(number=num);ir.issues.append(ref+': incomplete library pin inventory; review unconnected pins')
            p=c.pins[num]
            if function not in ('unknown','~',''):p.function=function
            if type!='unspecified':p.electrical_type=type
            pins.append(PinReference(reference=ref,pin=num))
        ir.nets.append(SourceNet(id=code,name=name or 'Net '+code,domain=net_domain(name),pins=pins))
    if not ir.components:raise ValueError('Netlist contains no components')
    return finalize(ir)

class Union:
    def __init__(self):self.parent={}
    def find(self,x):
        self.parent.setdefault(x,x)
        while self.parent[x]!=x:self.parent[x]=self.parent[self.parent[x]];x=self.parent[x]
        return x
    def join(self,a,b):self.parent[self.find(b)]=self.find(a)

def point_on_segment(p,a,b):
    return abs((p[0]-a[0])*(b[1]-a[1])-(p[1]-a[1])*(b[0]-a[0]))<1e-6 and all(min(a[i],b[i])-1e-7<=p[i]<=max(a[i],b[i])+1e-7 for i in range(2))

def parse_schematic(source,root):
    if len(children(root,'symbol'))>1000 or len(children(root,'wire'))>2000:raise ValueError('Flat schematic complexity limit exceeded; export a KiCad netlist')
    if children(root,'sheet') or children(root,'bus') or children(root,'bus_entry'):raise ValueError('Hierarchical sheets and buses require an exported flattened KiCad netlist; no connections guessed')
    libraries={n[1]:n for n in children(child(root,'lib_symbols'),'symbol')};ir=SchematicIR(source=source);segments=[];junctions=[];labels=[];pin_locations={};no_connect=[]
    def coord(values):return tuple(round(float(v),6) for v in values[:2])
    def library(symbol,seen=()):
        if symbol in seen or symbol not in libraries:raise ValueError('Missing/cyclic embedded symbol library: '+symbol)
        node=libraries[symbol];parent=atom(node,'extends');nodes=[]
        if parent:
            target=parent if parent in libraries else next((k for k in libraries if k.rsplit(':',1)[-1]==parent),'')
            nodes+=library(target,(*seen,symbol))
        return nodes+[node]
    for wire in children(root,'wire'):
        xy=children(child(wire,'pts'),'xy')
        if len(xy)!=2:raise ValueError('Unsupported wire point count')
        segments.append((coord(xy[0][1:]),coord(xy[1][1:])))
    junctions=[coord(position(n)) for n in children(root,'junction')]
    no_connect=[coord(position(n)) for n in children(root,'no_connect')]
    for name in ('label','global_label','hierarchical_label'):
        for n in children(root,name):labels.append((str(n[1]),coord(position(n))))
    for placed in children(root,'symbol'):
        if children(placed,'mirror'):raise ValueError('Mirrored symbols require exported netlist in this first import release')
        symbol=atom(placed,'lib_id')
        if not symbol and len(placed)>1 and isinstance(placed[1],str):symbol=placed[1]
        properties=props(placed);ref=properties.get('Reference','');value=properties.get('Value','');unit=atom(placed,'unit','1');style=atom(placed,'convert','1')
        if not ref or '?' in ref:raise ValueError('Unannotated symbol; assign a source reference before import')
        definitions=library(symbol);description=' '.join(props(n).get('Description','') for n in definitions)
        if ref not in ir.components:ir.components[ref]=component(ref,symbol,value,properties,description=description)
        c=ir.components[ref]
        if unit in c.units:raise ValueError('Duplicate component reference/unit '+ref+'/'+unit+'; flatten repeated hierarchical instances before import')
        if c.symbol!=symbol or c.value_text!=value:raise ValueError('Conflicting multi-unit symbol '+ref)
        at=position(placed);c.position=c.position or coord(at);c.units=sorted(set([*c.units,unit]));angle=math.radians(at[2] if len(at)>2 else 0)
        for definition in definitions:
            units=[(0,1,definition)]
            for sub in children(definition,'symbol'):
                match=re.search(r'_(\d+)_(\d+)$',str(sub[1]))
                if match:units.append((int(match[1]),int(match[2]),sub))
            for pin_unit,pin_style,node in units:
                if str(pin_style)!=style:continue
                for pin in children(node,'pin'):
                    number=atom(pin,'number');name=atom(pin,'name','unknown')
                    if not number:raise ValueError('Embedded pin missing explicit number')
                    c.pins.setdefault(number,SourcePin(number=number,function=name,electrical_type=str(pin[1]),unit=str(pin_unit)))
                    if pin_unit not in (0,int(unit)):continue
                    local=position(pin);x,y=local[:2];point=(round(at[0]+x*math.cos(angle)-y*math.sin(angle),6),round(at[1]-x*math.sin(angle)-y*math.cos(angle),6))
                    pin_locations.setdefault((ref,number),set()).add(point)
                    if 'hide' in pin or children(pin,'hide'):raise ValueError(ref+': hidden pin '+number+' requires an exported KiCad netlist; implicit power connections are not guessed')
        if not c.pins:raise ValueError('Embedded symbol has no explicit electrical pins: '+ref)
        if symbol.startswith('power:') and c.kind!='power_flag':labels.append((value,coord(at)))
    nodes={p for segment in segments for p in segment}|set(junctions)|{p for _,p in labels}|{p for points in pin_locations.values() for p in points}
    if len(nodes)>5000:raise ValueError('Flat schematic node limit exceeded; export a KiCad netlist')
    union=Union()
    for p in nodes:union.find(p)
    for a,b in segments:
        # Only source endpoints, explicit pins, labels or junctions split a segment.
        # A geometric crossing of two interiors is not inserted into this set.
        for p in nodes:
            if point_on_segment(p,a,b):union.join(a,p)
    for locations in pin_locations.values():
        first=next(iter(locations))
        for p in locations:union.join(first,p)  # Same physical pin on multiple symbol units.
    named={}
    for name,p in labels:
        if name in named:union.join(named[name],p)
        named[name]=p
    groups={};names={}
    for key,points in pin_locations.items():groups.setdefault(union.find(next(iter(points))),[]).append(PinReference(reference=key[0],pin=key[1]))
    for name,p in labels:names.setdefault(union.find(p),[]).append(name)
    for i,(root_point,members) in enumerate(sorted(groups.items())):
        aliases=sorted(set(names.get(root_point,[])));name=' / '.join(aliases) or 'Net '+str(i+1)
        domains={net_domain(n) for n in aliases}-{'signal'}
        if len(domains)>1:ir.issues.append(name+': source explicitly joins distinct electrical domains; review required')
        ir.nets.append(SourceNet(id='net'+str(i+1),name=name,domain=next(iter(domains)) if len(domains)==1 else 'signal',aliases=aliases,pins=members))
    for marker in no_connect:
        found=False
        for (ref,num),locations in pin_locations.items():
            if marker in locations:ir.components[ref].pins[num].no_connect=True;found=True
        if not found:ir.issues.append('Orphan no-connect marker at '+str(marker))
    if not ir.components:raise ValueError('Schematic contains no electrical symbols')
    return finalize(ir)

def read_source(path):
    path=Path(path)
    if path.stat().st_size>MAX_SOURCE_BYTES:raise ValueError('Source exceeds 20 MB import limit')
    raw=path.read_bytes();suffix=path.suffix.casefold()
    if suffix in ('.png','.jpg','.jpeg','.svg','.pdf'):
        if suffix=='.svg' and re.search(rb'(?:href\s*=\s*[\'"](?:https?:|file:)|<!DOCTYPE|<!ENTITY)',raw,re.I):raise ValueError('External SVG resources are not allowed in offline reference imports')
        return finalize(SchematicIR(source=source_reference(path,raw,suffix[1:],'manual_assisted'),issues=['Manual tracing required: no automatic symbol or connection recognition claimed']))
    text=raw.decode('utf-8-sig')
    if '<!DOCTYPE' in text.upper() or '<!ENTITY' in text.upper():raise ValueError('DTD/entity declarations are not supported')
    if text.lstrip().startswith('<'):return parse_netlist(source_reference(path,raw,'kicad_xml'),ET.fromstring(text))
    root=sexpr(text)
    if root[0]=='export':return parse_netlist(source_reference(path,raw,'kicad_netlist'),root)
    if root[0]=='kicad_sch':return parse_schematic(source_reference(path,raw,'kicad_schematic'),root)
    raise ValueError('Unsupported source format; use KiCad XML/S-expression netlists or modern flat .kicad_sch')
