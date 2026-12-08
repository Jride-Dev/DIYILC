"""Format-independent import evidence, not a second connectivity engine."""
from typing import Literal
import base64,hashlib
from pydantic import BaseModel,Field,ConfigDict,model_validator
from .visual_review import VisualSession

class IRModel(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)

class SourceReference(IRModel):
    filename:str
    format:str
    sha256:str
    content_base64:str
    recognition:Literal['structured','manual_assisted']='structured'

    @model_validator(mode='after')
    def intact_embedded_source(self):
        if len(self.content_base64)>27_000_000:raise ValueError('Embedded source exceeds import limit')
        try:raw=base64.b64decode(self.content_base64,validate=True)
        except ValueError as exc:raise ValueError('Invalid embedded source encoding') from exc
        if len(raw)>20_000_000 or hashlib.sha256(raw).hexdigest()!=self.sha256:raise ValueError('Embedded source hash mismatch')
        return self

class SourcePin(IRModel):
    number:str
    function:str='unknown'
    electrical_type:str='unspecified'
    unit:str='1'
    no_connect:bool=False

class SourceComponent(IRModel):
    reference:str
    symbol:str
    kind:str='unknown'
    value_text:str=''
    normalized_value:float|None=None
    normalized_unit:str=''
    properties:dict[str,str]=Field(default_factory=dict)
    pins:dict[str,SourcePin]=Field(default_factory=dict)
    position:tuple[float,float]|None=None
    units:list[str]=Field(default_factory=list)
    package_choice:str=''
    pin_map:dict[str,str]=Field(default_factory=dict)
    contact_states:list[list[tuple[str,str]]]=Field(default_factory=list)
    confidence:float=Field(default=1,ge=0,le=1)

class PinReference(IRModel):
    reference:str
    pin:str

class SourceNet(IRModel):
    id:str
    name:str
    domain:str='signal'
    aliases:list[str]=Field(default_factory=list)
    pins:list[PinReference]=Field(default_factory=list)

class SchematicIR(IRModel):
    source:SourceReference
    components:dict[str,SourceComponent]=Field(default_factory=dict)
    nets:list[SourceNet]=Field(default_factory=list)
    issues:list[str]=Field(default_factory=list)
    original_snapshot:dict=Field(default_factory=dict)
    review_notes:list[str]=Field(default_factory=list)
    visual_review:VisualSession|None=None

    @model_validator(mode='after')
    def references_are_explicit(self):
        assigned=set()
        if len({n.id for n in self.nets})!=len(self.nets):raise ValueError('Duplicate source net ID')
        for key,component in self.components.items():
            if key!=component.reference:raise ValueError('Component reference/key mismatch')
            for pin,p in component.pins.items():
                if pin!=p.number:raise ValueError('Pin number/key mismatch')
        for net in self.nets:
            local=set()
            for pin in net.pins:
                component=self.components.get(pin.reference)
                if component is None or pin.pin not in component.pins:raise ValueError('Unknown source pin '+pin.reference+':'+pin.pin)
                key=(pin.reference,pin.pin)
                if key in assigned and key not in local:raise ValueError('Source pin belongs to multiple nets: '+':'.join(key))
                if key in local:raise ValueError('Repeated source net member '+':'.join(key))
                local.add(key);assigned.add(key)
        return self

class ImportedSchematic(IRModel):
    ir:SchematicIR
    component_ids:dict[str,str]
    pin_maps:dict[str,dict[str,str]]
    net_ids:dict[str,str]
    generated_wires:dict[str,list[str]]
    package_pin_roles:dict[str,dict[str,str]]=Field(default_factory=dict)
    diagram_positions:dict[str,tuple[float,float]]=Field(default_factory=dict)
    construction:str='point_to_point'
    preset:str='general'
    acknowledged_provisional:bool=False
    warnings:list[str]=Field(default_factory=list)
