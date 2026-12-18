"""Through-hole candidates. A footprint proposal is never a rating or a purchase."""
from dataclasses import dataclass
from .model import Definition, PhysicalPackage, ElectricalSpecification
from .terminal_evidence import LM386
from .assembly import PITCH, JOINT

TI = "https://www.ti.com/lit/ds/symlink/lm386.pdf"
ASSUMED = "Provisional envelope and formed lead pitch. Check actual fit and ratings."
VARIANTS = ("LM386N-1","LM386N-3","LM386N-4")


@dataclass(frozen=True)
class Shape:
    name: str
    size: tuple
    holes: dict
    color: str
    note: str = ASSUMED
    model: str = ""


def pair(span):
    return {"a":(-span/2,0), "b":(span/2,0)}


# Viewed from above, +Y up. Pin one is adjacent to the top index mark.
DIP = {str(i+1):(-1.5 if i<4 else 1.5,1.5-i if i<4 else i-5.5) for i in range(8)}
SHAPES = {
    "axial":Shape("Axial resistor", (6.3,2.3,2.3),pair(4),"#5e98bf",
                  ASSUMED+" Original DIYILC resistor body only.", "resistor.axial_metal_0p25"),
    "long":Shape("Axial resistor • wide span",(6.3,2.3,2.3),pair(6),"#5e98bf",
                 ASSUMED+" Original DIYILC resistor body only.", "resistor.axial_metal_0p25"),
    "film":Shape("Film capacitor",(8,4,7),pair(2),"#ba5037"),
    "ceramic":Shape("Ceramic disc",(7,3,7),pair(2),"#e69a34"),
    "electro":Shape("Electrolytic • radial",(8.5,8.5,12),{"positive":(-1,0),"negative":(1,0)},"#18477b"),
    "compact":Shape("Electrolytic • compact",(6.5,6.5,10),{"positive":(-.5,0),"negative":(.5,0)},"#196264"),
    "dip":Shape("DIP-8 • planning only",(6.6,10,4.5),DIP,"#292d34"),
    "socket":Shape("DIP-8 with socket",(9.5,11,8),DIP,"#34333c"),
    "control":Shape("Board trimmer",(10,10,9),{"end_a":(-1,0),"wiper":(0,-1),"end_b":(1,0)},"#1366bc"),
    "post":Shape("Single wire post",(3.5,3.5,7),{"1":(0,0)},"#cc9040"),
    "header":Shape("Two-pin power / signal header",(5.08,2.54,9),{"1":(-.5,0),"2":(.5,0)},"#302c28"),
    "jack":Shape("Mono jack • proposed pinout",(10,15,11),{"tip":(-1,1),"sleeve":(1,-1)},"#393e41"),
}
for variant in VARIANTS:
    SHAPES[variant]=Shape("Texas Instruments "+variant+" • PDIP-8",(6.35,9.6,5),DIP,"#252830",
        "TI SNAS545D pp. 1, 3. Part, nominal body XY and functions documented. "
        "Height, formed 7.62 mm row spacing and fit require review. "+TI)


def options(c):
    n=len(c.pins)
    if c.contact_states:
        return []
    if c.kind=="resistor" and n==2:
        return ["axial","long"]
    if c.kind=="capacitor" and n==2:
        return ["film","ceramic"]
    if c.kind=="polarized_capacitor" and n==2:
        return ["electro","compact"]
    if c.kind=="potentiometer" and n==3:
        return ["control"]
    if c.kind=="pin_header" and n in (1,2):
        return ["post" if n==1 else "header"]
    if c.kind=="mono_jack" and n==2:
        return ["jack"]
    if c.kind in ("ic","audio_amplifier","opamp") and set(c.pins)==set(DIP):
        part=next((v for k,v in c.properties.items() if k.lower() in ("mpn","manufacturer part number")),c.value_text)
        part=part.upper().removesuffix("/NOPB")
        if part in VARIANTS:
            return [part,"socket"]
        if part=="LM386":
            return ["dip",*VARIANTS,"socket"]
        if part.startswith("LM386"):
            return []
        return ["dip","socket"]
    return []


def mapping(c,key):
    if key not in options(c):
        raise ValueError(c.reference+" needs another footprint or a source pin review.")
    roles={p:t.function for p,t in c.pins.items()}
    if key in VARIANTS or key in ("dip","socket"):
        if key in VARIANTS or c.value_text.upper().startswith("LM386"):
            for p,role in roles.items():
                if role not in ("unknown","",LM386[p]):
                    raise ValueError(f"{c.reference} pin {p} conflicts with the LM386 function.")
        return {p:p for p in roles}
    if key=="control":
        aliases={"lug_1":"end_a","lug_3":"end_b","wiper":"wiper"}
        roles={p:aliases.get(r,p) for p,r in roles.items()}
    if key in ("control","electro","compact","jack"):
        if set(roles.values())!=set(SHAPES[key].holes):
            raise ValueError(c.reference+" needs explicit terminal roles or polarity. Review the source first.")
        return roles
    return dict(zip(sorted(c.pins),SHAPES[key].holes))


def definition(c,key):
    shape=SHAPES[key]
    pins=mapping(c,key)
    package=PhysicalPackage(id="grid."+key,dimensions=shape.size,
        terminals={p:(x*PITCH,y*PITCH,JOINT) for p,(x,y) in shape.holes.items()},
        mechanical={"terminal_width_mm":1.2,"terminal_depth_mm":1.2,"terminal_height_mm":.6},
        orientation="Component face. Pin one beside dot for indexed ICs.")
    return Definition(name=shape.name,category="Through-hole planning",shape="resistor" if shape.model else "module",
        dimensions=shape.size,terminals=package.terminals,color=shape.color,physical_package=package,
        properties={"board_shape":key,"package_status":shape.note},dimension_source=shape.note,
        visual_asset_id=shape.model or None,
        electrical_specification=ElectricalSpecification(id="grid."+key,
            terminal_roles={q:c.pins[p].function for p,q in pins.items()}))


def solids(d):
    key=d.properties["board_shape"]
    w,b,h=d.dimensions
    metal="#c4c4c2"
    if key in ("electro","compact"):
        yield "cylinder",(0,0,h/2),(w,b,h),d.color
        for z in (.5,h-.45):
            yield "cylinder",(0,0,z),(w+.08,b+.08,.3),"#112233"
        yield "cylinder",(0,0,h),(w-.8,b-.8,.18),metal
        yield "box",(w/2-.08,0,h/2),(.25,1.45,h-.6),"#e0dfcc"
        yield "box",(w*.27,0,h+.14),(1.4,.38,.12),"#18212b"
    elif key=="ceramic":
        yield "sphere",(0,0,h/2),(w,b,h),d.color
    elif key=="control":
        yield "beveled_box",(0,0,3),(w,b,6),d.color
        yield "cylinder",(0,0,7),(5,5,2.8),"#d8c286"
        yield "box",(0,0,8.45),(4,.7,.18),"#423b36"
    elif key in ("post","header"):
        yield "beveled_box",(0,0,1.2),(w,b,2.4),d.color
        for x,y,_ in d.terminals.values():
            yield "box",(x,y,h/2),(.7,.7,h),metal
    elif key=="jack":
        yield "beveled_box",(0,0,3),(w,b,6),d.color
        yield "cylinder",(0,0,8),(8,8,5),metal
        yield "cylinder",(0,0,10.6),(6,6,.25),"#181a22"
    elif key=="film":
        yield "beveled_box",(0,0,h/2),(w,b,h),d.color
        yield "box",(0,0,h-.15),(w-.6,b-.5,.4),"#e37d51"
    else:
        if key=="socket":
            yield "beveled_box",(0,0,1.8),(w,b,3.6),"#15171c"
        yield "beveled_box",(0,0,h-1.8),(6.35,9.6,3.6),d.color
        yield "cylinder",(-2,3.45,h+.05),(1.1,1.1,.14),"#efe1ac"
        yield "cylinder",(0,4.5,h+.04),(1.9,1.9,.12),"#111318"
        for x,y,z in d.terminals.values():
            yield "box",(x*.88,y,h-2.4),(1.5,.6,.4),metal
    for x,y,z in d.terminals.values():
        top=h-2.4 if len(d.terminals)==8 else min(2,h*.45)
        yield "cylinder",(x,y,(top+z)/2),(.55,.55,top-z),metal
