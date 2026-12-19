"""Source-aware scalar normalization; no inference from reference designators."""
import re,math
FACTORS={'':1,'R':1,'p':1e-12,'n':1e-9,'u':1e-6,'m':1e-3,'k':1e3,'K':1e3,'M':1e6,'G':1e9}

def normalize_value(text,unit):
    text=text.strip().replace('µ','u').replace('μ','u').replace('Ω','Ω')
    if unit=='Ω' and re.fullmatch(r'[+-]?\d+(?:\.\d+)?R',text):text=text[:-1]
    shorthand=re.fullmatch(r'([+-]?\d+)([RpkKMGnum])(\d+)',text)
    if shorthand:
        first,prefix,last=shorthand.groups();number=float(first+'.'+last);suffix=''
    else:
        match=re.fullmatch(r'([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)\s*([pnumkKMG]?)\s*([A-Za-zΩ]*)',text)
        if not match:raise ValueError('Unrecognized '+unit+' value: '+text)
        first,prefix,suffix=match.groups();number=float(first)
    accepted={'',unit}
    if unit=='Ω':accepted|={'ohm','ohms','Ohm','Ohms'}
    # Unit spelling is case insensitive; SI prefix case (m versus M) is not.
    if suffix not in accepted and suffix.casefold() not in {s.casefold() for s in accepted}:raise ValueError('Expected '+unit+', got '+suffix)
    value=number*FACTORS[prefix]
    if not math.isfinite(value) or unit!='V' and value<0:raise ValueError('Invalid finite '+unit+' value')
    return value

def potentiometer(text):
    """Preserve the marking. Taper conventions belong to specific manufacturers."""
    match=re.fullmatch(r"([ABab])?\s*(\d+(?:\.\d+)?(?:[kKMR]\d*)?)\s*([ABab])?",text.strip())
    if not match or (match[1] and match[3]):return None,""
    try:return normalize_value(match[2],"Ω"),match[1] or match[3] or ""
    except ValueError:return None,""


def extract_value(text,kind):
    if kind=="potentiometer":
        value,_=potentiometer(text)
        if value is not None:return value,"Ω"
    from .schematic_symbols import symbol_registry
    unit=symbol_registry().get(kind,symbol_registry()['unknown']).unit
    if not unit:return None,''
    # Explicit separate ratings/tolerances are preserved; first scalar is the component value.
    token=re.split(r'\s+(?=[±+\d])|\s*/\s*',text.strip(),maxsplit=1)[0]
    try:return normalize_value(token,unit),unit
    except ValueError:return None,unit
