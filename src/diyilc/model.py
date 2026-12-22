"""Shared, versioned project model. Coordinates are in millimeters."""

import json
import math
import os
from importlib.resources import files
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Annotated, Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, computed_field, model_validator

from . import VERSION
from .engineering import EngineeringData, PropertyEvidence
from .schematic_ir import ImportedSchematic

Point = tuple[float, float, float]
Positive = Annotated[float, Field(gt=0)]
Color = Annotated[str, Field(pattern=r"^#[0-9a-fA-F]{6}$")]
Value = str | int | float | bool


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class PhysicalPackage(Record):
    id: str
    revision: int = 1
    dimensions: tuple[Positive, Positive, Positive]
    terminals: dict[str, Point]
    mechanical: dict[str, Value] = Field(default_factory=dict)
    verification: Literal["verified", "provisional", "unverified"] = "provisional"
    orientation: str = "Local XY, shaft/lever toward +Z; solder side geometry provisional"
    model_reference: str | None = None


class ElectricalSpecification(Record):
    id: str
    revision: int = 1
    values: dict[str, Value] = Field(default_factory=dict)
    terminal_roles: dict[str, str] = Field(default_factory=dict)
    contact_matrix: list[list[tuple[str, str]]] = Field(default_factory=list)
    verification: Literal["verified", "provisional", "unverified"] = "unverified"


class ManufacturerProduct(Record):
    id: str
    manufacturer_id: str
    part_number: str
    definition_id: str
    package_id: str
    electrical_specification_id: str
    sources: list[dict[str, str]] = Field(default_factory=list)


class Definition(Record):
    visual_asset_id: str | None = None
    engineering: EngineeringData | None = None
    definition_id: str = ""
    type_id: str = ""
    revision: int = 1
    catalog_visible: bool = True
    physical_package: PhysicalPackage | None = None
    electrical_specification: ElectricalSpecification | None = None
    manufacturer_product: ManufacturerProduct | None = None
    terminal_labels: dict[str, str] = Field(default_factory=dict)
    documentation: list[dict[str, str]] = Field(default_factory=list)
    name: str
    category: str
    shape: Literal["pickup", "pot", "cap", "resistor", "switch", "jack", "junction", "module"]
    dimensions: tuple[Positive, Positive, Positive]
    terminals: dict[str, Point]
    properties: dict[str, Value]
    color: Color
    variant: str = ""
    states: list[list[tuple[str, str]]] = Field(default_factory=list)
    dimension_source: str = "Generic envelope, provisional"

    @model_validator(mode="after")
    def check_contacts(self):
        if self.physical_package:
            self.dimensions = self.physical_package.dimensions
            self.terminals = self.physical_package.terminals.copy()
        if self.electrical_specification:
            self.states = self.electrical_specification.contact_matrix
            if set(self.electrical_specification.terminal_roles) != set(self.terminals):
                raise ValueError("Electrical and physical terminal IDs must match")
        for state in self.states:
            for first, second in state:
                if first == second or first not in self.terminals or second not in self.terminals:
                    raise ValueError(f"Invalid switch contact {first!r} to {second!r}")
        if self.engineering:
            expected = {"dimensions_mm":list(self.dimensions),"terminal_positions_mm":{t:list(p) for t,p in self.terminals.items()}}
            if self.electrical_specification:
                expected["terminal_roles"] = self.electrical_specification.terminal_roles
            if self.states:
                expected["contact_matrix"] = json.loads(json.dumps(self.states))
            for name,actual in expected.items():
                evidence = self.engineering.properties.get(name)
                if evidence and evidence.status.startswith("VERIFIED_") and evidence.value != actual:
                    raise ValueError(f"Verified {name} does not match the component definition")
            if self.manufacturer_product:
                product = self.manufacturer_product
                if (product.definition_id != self.definition_id or product.manufacturer_id != self.engineering.manufacturer_id
                    or product.part_number != self.engineering.part_number
                    or not self.physical_package or product.package_id != self.physical_package.id
                    or not self.electrical_specification or product.electrical_specification_id != self.electrical_specification.id):
                    raise ValueError("Manufacturer product identity references do not match")
        if self.engineering and self.engineering.pickup:
            pickup = self.engineering.pickup
            coil_ids = {coil.id for coil in pickup.coils}
            engineering_expected={'construction':pickup.construction,'coil_count':len(pickup.coils),'active':pickup.active,
                                  'pole_style':pickup.pole_style,'physical_parts':[p.model_dump(mode='json') for p in pickup.physical_parts]}
            for name,value in engineering_expected.items():
                fact=self.engineering.properties.get(name)
                if fact and fact.status.startswith('VERIFIED_') and fact.value!=value:
                    raise ValueError(f'Verified {name} conflicts with pickup engineering')
            for coil in pickup.coils:
                if coil.magnetic_polarity!='unknown':
                    fact=self.engineering.properties.get('coil_polarity.'+coil.id)
                    if not fact or not fact.status.startswith('VERIFIED_') or fact.value!=coil.magnetic_polarity:
                        raise ValueError('Coil magnetic polarity requires independent model-specific evidence')
                if coil.winding_direction!='unknown':
                    fact=self.engineering.properties.get('coil_winding.'+coil.id)
                    if not fact or not fact.status.startswith('VERIFIED_') or fact.value!=coil.winding_direction:
                        raise ValueError('Coil winding direction requires independent evidence')
            for first,second in pickup.internal_connections:
                if first==second or first not in self.terminals or second not in self.terminals:
                    raise ValueError('Invalid pickup internal connection')
            if len({p.id for p in pickup.physical_parts})!=len(pickup.physical_parts):
                raise ValueError('Physical assembly part IDs must be unique')
            for coil in pickup.coils:
                for terminal in (coil.start, coil.finish):
                    if terminal is not None and terminal not in self.terminals:
                        raise ValueError("Pickup coil references an unknown terminal")
            for conductor in pickup.conductors:
                if conductor.terminal_id not in self.terminals or (conductor.coil_id and conductor.coil_id not in coil_ids):
                    raise ValueError("Invalid pickup conductor terminal or coil")
                if conductor.color_hex:
                    evidence = self.engineering.properties.get(conductor.evidence_property or "")
                    if evidence is None or not evidence.status.startswith("VERIFIED_"):
                        raise ValueError("Conductor colors require verified model-specific property evidence")
                    if not isinstance(evidence.value, dict) or evidence.value.get(conductor.terminal_id) != conductor.color_name:
                        raise ValueError("Conductor color conflicts with its evidence")
            if pickup.active and not set(pickup.power_terminals) <= self.terminals.keys():
                raise ValueError("Active pickup power terminal is missing")
        return self

    def terminal_label(self, terminal_id: str) -> str:
        if terminal_id in self.terminal_labels:
            return self.terminal_labels[terminal_id]
        if self.shape == "pot":
            return {"1": "Lug 1", "2": "Wiper (lug 2)", "3": "Lug 3",
                    "case": "Housing"}.get(terminal_id, terminal_id)
        return terminal_id.replace("_", " ").capitalize()

    def compact_terminal_label(self, terminal_id: str) -> str:
        labels={"coil_a_start":"A:S","coil_a_finish":"A:F","coil_b_start":"B:S","coil_b_finish":"B:F",
                "shield":"SH","power_positive":"V+","ground":"GND","case_ground":"CASE",
                "lug_1":"L1","wiper":"W","lug_3":"L3","tip":"T","ring":"R","sleeve":"S",
                "tip_normal":"TN","ring_normal":"RN","sleeve_normal":"SN","signal":"SIG",
                "hot":"HOT","return":"RET","positive":"+","negative":"-"}
        if terminal_id in labels:return labels[terminal_id]
        if terminal_id.startswith("gang_b_"):
            return "B:"+labels.get(terminal_id[7:],terminal_id[7:])
        if terminal_id.startswith("switch_"):
            fields=terminal_id.split('_')
            if fields[1] in ('common','throw'):return 'SW:'+('C' if fields[1]=='common' else fields[-1])
            return "SW"+fields[1].upper()+":"+("C" if fields[2]=="common" else fields[-1])
        if terminal_id.startswith("pole_"):
            fields=terminal_id.split('_')
            return fields[1].upper()+":"+("C" if fields[2]=="common" else fields[-1])
        return self.terminal_label(terminal_id)


def catalog() -> dict[str, Definition]:
    data = files("diyilc").joinpath("catalog.json").read_text(encoding="utf-8")
    definitions = {key: Definition.model_validate(value) for key, value in json.loads(data).items()}
    from .phase4 import extend_catalog
    definitions = extend_catalog(definitions)
    from .phase5 import extend_catalog as phase5_catalog
    definitions=phase5_catalog(definitions)
    from .phase6 import extend_catalog as phase6_catalog
    from .phase7 import extend_catalog as phase7_catalog
    from .production_assets import extend_catalog as production_catalog
    return production_catalog(phase7_catalog(phase6_catalog(definitions)))


def identity() -> str:
    return str(uuid4())


from .model_assets import ModelAsset


class PassiveLead(Record):
    attachment: "Terminal | None" = None
    endpoint: Point = (0,0,0)
    controls: list[Point] = Field(default_factory=list)
    diameter_mm: Positive = .6
    color: Color = "#adbfc9"
    material: str = "Unspecified conductive lead"
    max_length_mm: Positive | None = None


class Component(Record):
    id: str = Field(default_factory=identity, frozen=True)
    definition_id: str
    name: str
    position: Point = (0, 0, 0)
    orientation: Point = (0, 0, 0)
    properties: dict[str, Value]

    material_id: str | None = None
    model_asset_ref: str | None = None
    model_asset: ModelAsset | None = None
    body_color: Color | None = None
    passive_leads: dict[str, PassiveLead] = Field(default_factory=dict)
    package_override: PhysicalPackage | None = None

    @property
    def instance_id(self) -> str:
        return self.id

    def place(self, x: float, y: float, rotation: float) -> None:
        self.position = (x, y, self.position[2])
        self.orientation = (*self.orientation[:2], rotation)

    def transform(self, point: Point) -> Point:
        x, y, z = point
        roll, pitch, yaw = map(math.radians, self.orientation)
        y, z = y * math.cos(roll) - z * math.sin(roll), y * math.sin(roll) + z * math.cos(roll)
        x, z = x * math.cos(pitch) + z * math.sin(pitch), -x * math.sin(pitch) + z * math.cos(pitch)
        x, y = x * math.cos(yaw) - y * math.sin(yaw), x * math.sin(yaw) + y * math.cos(yaw)
        return tuple(value + offset for value, offset in zip((x, y, z), self.position))


class Terminal(Record):
    component_id: str
    terminal_id: str


class Wire(Record):
    id: str = Field(default_factory=identity)
    source: Terminal | None = None
    destination: Terminal | None = None
    source_free: Point | None = None
    destination_free: Point | None = None
    color: Color = "#df6060"
    awg: int = Field(default=24, ge=-3, le=40)
    insulation_mm: Positive = 1.4
    controls: list[Point] = Field(default_factory=list)
    label: str = ""
    material: str = ""
    stripped_start_mm: float = Field(default=0,ge=0)
    stripped_end_mm: float = Field(default=0,ge=0)
    custom_conductor_mm: Positive | None = None
    insulation_material: str = 'unspecified'
    display_thickness_mm: Positive | None = None
    label_visible: bool = False
    stripe_angle_degrees: float = 60
    construction: Literal["solid", "stranded", "unspecified"] = "unspecified"
    stripe_color: Color = "#ffffff"
    stripe_type: Literal["none", "longitudinal", "spiral"] = "none"
    stripe_width_mm: Positive = 0.35
    stripe_pitch_mm: Positive = 8
    diagram_style: Literal["solid", "dashed", "dotted", "custom"] = "solid"
    dash_pattern_mm: list[Positive] = Field(default_factory=lambda: [4, 2])
    electrical_function: Literal["signal", "shield", "ground", "power"] = "signal"
    insulation_source: str = "User-entered; unspecified manufacturer"
    library_id: str | None = None
    source_breakout_controls: list[Point] = Field(default_factory=list)
    destination_breakout_controls: list[Point] = Field(default_factory=list)
    routing_reference_component: str | None = None
    routing_segments: list[list[Point]] = Field(default_factory=list)
    strand_count: int | None = Field(default=None,ge=1,le=1000)
    minimum_bend_radius_mm: Positive | None = None
    insulation_wall_mm: float | None = Field(default=None,ge=0)

    @model_validator(mode="before")
    @classmethod
    def read_nominal_dimensions(cls, data):
        if isinstance(data,dict):
            data=dict(data)
            # Serialized nominal dimensions are derived read-only caches, never insulation inputs.
            data.pop("conductor_diameter_mm",None)
            data.pop("conductor_area_mm2",None)
        return data

    @computed_field
    @property
    def conductor_diameter_mm(self) -> float:
        return self.conductor_mm

    @computed_field
    @property
    def conductor_area_mm2(self) -> float:
        return math.pi * self.conductor_mm**2 / 4

    @property
    def conductor_mm(self) -> float:
        return self.custom_conductor_mm if self.custom_conductor_mm is not None else 0.127 * 92 ** ((36 - self.awg) / 39)

    @property
    def insulation_thickness_mm(self):
        return 0 if self.insulation_material.lower()=='none' else self.insulation_wall_mm if self.insulation_wall_mm is not None else (self.insulation_mm-self.conductor_mm)/2

    @model_validator(mode="after")
    def check_dimensions(self):
        if self.insulation_mm < self.conductor_mm:
            raise ValueError("Insulated diameter must cover the conductor")
        for end in ('source','destination'):
            if getattr(self,end) is None and getattr(self,end+'_free') is None:raise ValueError('Open wire ends require an explicit free position')
        if self.source is not None and self.source == self.destination:
            raise ValueError("Choose two distinct terminals")
        if self.diagram_style == "custom" and (not self.dash_pattern_mm or len(self.dash_pattern_mm) % 2):
            raise ValueError("Custom dash patterns require positive on/off pairs")
        if self.stripe_type != "none" and self.stripe_width_mm > self.insulation_mm:
            raise ValueError("Stripe width cannot exceed insulation diameter")
        return self


class Cable(Record):
    id: str = Field(default_factory=identity)
    name: str = "Cable"
    definition_id: str | None = None
    conductor_labels: dict[str,str] = Field(default_factory=dict)
    controls: list[Point] = Field(default_factory=list)
    kind: Literal["hookup", "shielded_single", "coaxial", "two_conductor_shielded", "four_conductor_pickup", "braided", "multi_conductor"]
    conductor_wire_ids: list[str]
    shield_wire_id: str | None = None
    jacket_color: Color = "#303030"
    jacket_diameter_mm: Positive | None = None
    jacket_material: str = 'PVC'
    jacket_start: Point | None = None
    jacket_end: Point | None = None
    routing_reference_component: str | None = None
    conductors: dict[str,str] = Field(default_factory=dict)
    pickup_component_id: str | None = None
    pickup_exit_local: Point | None = None
    pickup_terminal_map: dict[str,str] = Field(default_factory=dict)
    mapping_status: dict[str,str] = Field(default_factory=dict)
    wiring_intent: Literal['custom','series','split','parallel','phase_reversal'] = 'custom'
    subshield_wire_ids: list[str] = Field(default_factory=list)

    @model_validator(mode='after')
    def stable_conductors(self):
        if self.shield_wire_id in self.conductor_wire_ids:raise ValueError('Cable shield must have a separate wire identity')
        members=[*self.conductor_wire_ids,*([self.shield_wire_id] if self.shield_wire_id else []),*self.subshield_wire_ids]
        if not self.conductors:self.conductors={'conductor.'+wire:wire for wire in members}
        if set(self.conductors.values())!=set(members) or len(self.conductors)!=len(members):raise ValueError('Cable conductor identities must map one-to-one to its signal/shield members')
        if any(set(metadata)-set(members) for metadata in (self.pickup_terminal_map,self.mapping_status)):raise ValueError('Cable mapping metadata references an unknown conductor')
        if (self.jacket_start is None)!=(self.jacket_end is None):raise ValueError('Cable requires both jacket breakout positions')
        return self


class CableDefinition(Record):
    id: str
    name: str
    kind: Literal['hookup','shielded_single','coaxial','two_conductor_shielded','four_conductor_pickup','braided','multi_conductor']
    conductor_count: int = Field(ge=1,le=64)
    shielded: bool = False
    jacket_diameter_mm: Positive | None = None
    insulation_material: str = 'unspecified'
    jacket_material: str = 'PVC'
    manufacturer: str | None = None
    part_number: str | None = None
    source_url: str = ''
    verification: str = 'PROVISIONAL_GENERIC'
    minimum_bend_radius_mm: Positive | None = None
    subshield_count: int = Field(default=0,ge=0,le=4)


class NamedNet(Record):
    id: str = Field(default_factory=identity)
    name: str = Field(min_length=1)
    domain: Literal["signal_ground", "chassis_ground", "protective_earth", "pickup_shield", "cover_ground", "case_ground", "signal", "power", "reference"]
    scope: str = ""
    terminals: list[Terminal]


class FitReview(Record):
    manufacturer: str = ""
    part_number: str = ""
    datasheet: str = ""
    mounting: str = ""
    package: str = ""
    dimensions: Point | None = None
    description: str
    rating: float | None = None
    stress: float | None = None
    signature: str


class BoardPlan(Record):
    review_position: str = ""
    review_part: str = ""
    reviews: dict[str, FitReview] = Field(default_factory=dict)
    completed_evidence: dict[str, str] = Field(default_factory=dict)
    reference: dict = Field(default_factory=dict)
    audit: list[str] = Field(default_factory=list)
    columns: int = Field(ge=12, le=64)
    rows: int = Field(ge=10, le=26)
    pitch: Literal[2.54] = 2.54
    thickness: Literal[1.6] = 1.6
    hole: Literal[1.0] = 1.0
    pad: Literal[1.9] = 1.9
    packages: dict[str, str]
    evidence: dict[str, str]
    checks: list[str] = Field(default_factory=list)
    reviewed: bool = False
    fingerprint: str = ""


class Assembly(Record):
    board: BoardPlan | None = None
    method: Literal["isolated perfboard"] = "isolated perfboard"
    span: Literal[6, 8]
    index: int = Field(default=0, ge=0)
    completed: list[str] = Field(default_factory=list)
    purchasing: dict[str, tuple[str, str]] = Field(default_factory=dict)
    warnings: list[str] = Field(default_factory=list)
    instructions: list[str] = Field(default_factory=list)


class Project(Record):
    format_version: Literal[8] = 8

    @model_validator(mode="before")
    @classmethod
    def migrate(cls, data):
        if isinstance(data, dict) and data.get("format_version", 1) in (1, 2, 3, 4, 5, 6, 7):
            # Embedded legacy snapshots and terminal references stay byte-for-byte semantic equivalents.
            data = dict(data, format_version=8)
        return data
    application_version: str = VERSION
    id: str = Field(default_factory=identity)
    name: str = "Untitled layout"
    description: str = ""
    instrument_type: Literal["guitar", "bass", "general", "pedal", "amplifier"] = "guitar"
    definitions: dict[str, Definition] = Field(default_factory=dict)
    components: dict[str, Component] = Field(default_factory=dict)
    wires: dict[str, Wire] = Field(default_factory=dict)
    cables: dict[str, Cable] = Field(default_factory=dict)
    cable_definitions: dict[str,CableDefinition] = Field(default_factory=dict)
    model_assets: dict[str,ModelAsset] = Field(default_factory=dict)
    named_nets: dict[str, NamedNet] = Field(default_factory=dict)
    imported_schematic: "ImportedSchematic | None" = None
    assembly: Assembly | None = None

    def add(self, key: str, definition: Definition, x: float, y: float) -> Component:
        definition = self.definitions.setdefault(key, definition)
        part = Component(definition_id=key, name=definition.name,
                         position=(x, y, 0), properties=definition.properties.copy())
        if definition.visual_asset_id:
            from .production_assets import model_binding
            binding=model_binding(definition.visual_asset_id)
            asset_key=binding.sha256
            self.model_assets.setdefault(asset_key,binding.model_copy(deep=True));part.model_asset_ref=asset_key
        self.components[part.id] = part
        return part

    def visual_model(self,part):
        return self.model_assets[part.model_asset_ref] if part.model_asset_ref else part.model_asset

    def install_passive(self, key, definition, first, second):
        if definition.shape not in ('cap','resistor') or len(definition.terminals)!=2:
            raise ValueError('Stretch placement requires a two-terminal passive')
        def point(value):return self.endpoint(value) if isinstance(value,Terminal) else tuple(value)
        a,b=point(first),point(second)
        if a==b:raise ValueError('Choose distinct lead endpoints')
        part=self.add(key,definition,(a[0]+b[0])/2,(a[1]+b[1])/2)
        part.position=(*part.position[:2],max(a[2],b[2])+4)
        part.orientation=(0,0,math.degrees(math.atan2(b[1]-a[1],b[0]-a[0])))
        for pin,value,endpoint in zip(definition.terminals,(first,second),(a,b)):
            part.passive_leads[pin]=PassiveLead(attachment=value.model_copy() if isinstance(value,Terminal) else None,endpoint=endpoint)
        return part

    def body_span_fraction(self,component_id):
        part=self.components[component_id]
        a,b=[self.passive_lead_path(part,pin)[-1] for pin in part.passive_leads]
        denominator=sum((b[i]-a[i])**2 for i in (0,1))
        return max(0,min(1,sum((part.position[i]-a[i])*(b[i]-a[i]) for i in (0,1))/denominator)) if denominator else .5

    def position_body_along_span(self,component_id,fraction):
        if not 0<=fraction<=1:raise ValueError('Body fraction must be between zero and one')
        part=self.components[component_id]
        if len(part.passive_leads)!=2:raise ValueError('Body positioning requires two independent passive leads')
        a,b=[self.passive_lead_path(part,pin)[-1] for pin in part.passive_leads]
        part.position=(a[0]+(b[0]-a[0])*fraction,a[1]+(b[1]-a[1])*fraction,part.position[2])

    def passive_lead_path(self, part, pin):
        definition=self.definition_for(part);anchor=part.transform(definition.terminals[pin])
        lead=part.passive_leads[pin]
        end=self.endpoint(lead.attachment) if lead.attachment else lead.endpoint
        # Explicit local package terminal is the fixed body/lead exit; controls are world coordinates.
        local=definition.terminals[pin];w,d,h=definition.dimensions
        exit=part.transform((max(-w/2,min(w/2,local[0])),max(-d/2,min(d/2,local[1])),max(0,min(h,local[2]))))
        return [exit,anchor,*lead.controls,end]

    def reassign_lead(self, component_id, pin, attachment):
        part=self.components[component_id]
        if attachment.component_id==component_id:raise ValueError('Lead cannot attach to its own body terminal')
        endpoint=self.endpoint(attachment)
        lead=part.passive_leads[pin];lead.attachment=attachment.model_copy();lead.endpoint=endpoint

    def placement_warnings(self):
        from .wire_geometry import length
        warnings=[]
        if not any(part.passive_leads for part in self.components.values()):return warnings
        # Resolve instance packages once, rather than once per possible overlap pair.
        dimensions={part.id:self.definition_for(part).dimensions for part in self.components.values()}
        boxes=[(part.id,part.name,part.position,dimensions[part.id]) for part in self.components.values()]
        for part in self.components.values():
            if not part.passive_leads:continue
            size=dimensions[part.id]
            paths={pin:self.passive_lead_path(part,pin) for pin in part.passive_leads}
            ends=[path[-1] for path in paths.values()]
            if len(ends)==2 and math.dist(*ends)<size[0]:
                warnings.append(part.name+': endpoint separation is shorter than body length; check bends and clearance')
            for target_id,name,position,other_size in boxes:
                if target_id==part.id:continue
                if abs(part.position[0]-position[0])<(size[0]+other_size[0])/2 and abs(part.position[1]-position[1])<(size[1]+other_size[1])/2 and max(part.position[2],position[2])<min(part.position[2]+size[2],position[2]+other_size[2]):
                    warnings.append(part.name+': possible body overlap with '+name+'; inspect installation clearance')
            for pin,lead in part.passive_leads.items():
                exposed=length(paths[pin])
                if lead.max_length_mm and exposed>lead.max_length_mm:
                    warnings.append(part.name+' / '+pin+': available exposed lead length exceeded')
                elif exposed>100:
                    warnings.append(part.name+' / '+pin+': lead exceeds 100 mm; available length is unverified')
        for wire in self.wires.values():
            if wire.minimum_bend_radius_mm and len(self.wire_path(wire))>2:
                warnings.append(f'Wire {wire.id[:8]}: sharp route corners do not demonstrate the documented {wire.minimum_bend_radius_mm:g} mm minimum bend radius; inspect routing')
        return warnings

    def remove(self, key: str) -> None:
        # Freeze body-relative route coordinates before removing their reference body.
        if key in self.components:
            for wire in self.wires.values():
                if wire.routing_reference_component==key:
                    wire.controls=self.wire_path(wire)[1:-1];wire.routing_segments=[];wire.routing_reference_component=None
            for cable in self.cables.values():
                if cable.routing_reference_component==key:
                    path=self.cable_path(cable)
                    if path:cable.jacket_start,cable.jacket_end=path[0],path[-1];cable.controls=path[1:-1]
                    cable.routing_reference_component=None
        if key in self.components:
            for owner in self.components.values():
                for lead in owner.passive_leads.values():
                    if lead.attachment and lead.attachment.component_id==key:
                        lead.endpoint=self.endpoint(lead.attachment);lead.attachment=None
            del self.components[key]
            self.wires = {k: w for k, w in self.wires.items()
                          if not any(t and t.component_id==key for t in (w.source,w.destination))}
        else:
            self.wires.pop(key, None)
        for net in self.named_nets.values():
            net.terminals = [t for t in net.terminals if t.component_id in self.components]
        # Deleting a member dissolves the bundle association, never the other conductors.
        self.cables={key:cable for key,cable in self.cables.items()
                     if all(w in self.wires for w in cable.conductor_wire_ids)
                     and (cable.shield_wire_id is None or cable.shield_wire_id in self.wires)
                     and all(w in self.wires for w in cable.subshield_wire_ids)}
        for cable in self.cables.values():
            if cable.pickup_component_id==key:cable.pickup_component_id=None;cable.pickup_exit_local=None;cable.pickup_terminal_map={}

    def create_cable(self, definition: CableDefinition, wire_ids: list[str], shield_wire_id: str | None = None, name='',subshield_wire_ids=None) -> Cable:
        subshield_wire_ids=subshield_wire_ids or []
        if len(subshield_wire_ids)!=definition.subshield_count:raise ValueError('Cable sub-shield count mismatch')
        all_members=[*wire_ids,*([shield_wire_id] if shield_wire_id else []),*subshield_wire_ids]
        if len(set(all_members))!=len(all_members) or any(w not in self.wires for w in all_members):raise ValueError('Cable requires separate existing conductor identities')
        if len(wire_ids)!=definition.conductor_count or len(set(wire_ids))!=len(wire_ids):
            raise ValueError('Cable requires exactly its defined number of distinct conductors')
        if definition.shielded != (shield_wire_id is not None):
            raise ValueError('Cable shield assignment does not match its definition')
        if any(w not in self.wires for w in wire_ids) or (shield_wire_id and (shield_wire_id not in self.wires or shield_wire_id in wire_ids)):
            raise ValueError('Cable requires existing, separate conductor and shield wires')
        used={w for cable in self.cables.values() for w in cable.conductors.values()}
        if used & set([*wire_ids,shield_wire_id,*subshield_wire_ids]):raise ValueError('A conductor may belong to only one cable')
        if definition.id in self.cable_definitions and self.cable_definitions[definition.id]!=definition:
            raise ValueError("Cable definition ID already has a different snapshot")
        self.cable_definitions.setdefault(definition.id,definition.model_copy(deep=True))
        cable=Cable(name=name or definition.name,kind=definition.kind,definition_id=definition.id,
                    conductor_wire_ids=wire_ids,shield_wire_id=shield_wire_id,jacket_diameter_mm=definition.jacket_diameter_mm,subshield_wire_ids=subshield_wire_ids)
        self.cables[cable.id]=cable
        return cable

    def update_definition(self, replacement: Definition, *, allow_electrical_change=False):
        replacement=Definition.model_validate(replacement.model_dump())
        old=self.definitions[replacement.definition_id]
        if set(old.terminals)!=set(replacement.terminals):
            raise ValueError('Terminal IDs changed; an explicit terminal migration is required')
        def meaning(d):
            pickup=d.engineering.pickup if d.engineering else None
            return (d.electrical_specification,d.states,
                    [(c.id,c.start,c.finish) for c in pickup.coils] if pickup else None,
                    pickup.internal_connections if pickup else None)
        if meaning(old)!=meaning(replacement) and not allow_electrical_change:
            raise ValueError('Electrical specification changed; explicit opt-in is required')
        self.definitions[replacement.definition_id]=replacement.model_copy(deep=True)

    def reassign_endpoint(self, wire_id: str, end: str, terminal: Terminal) -> None:
        if end not in ("source", "destination"):
            raise ValueError("Choose source or destination endpoint")
        self.endpoint(terminal)  # Validate before changing a live connection.
        wire = self.wires[wire_id]
        other = wire.destination if end == "source" else wire.source
        if terminal == other:
            raise ValueError("Choose two distinct terminals")
        setattr(wire, end, terminal.model_copy())

    def set_waypoint(self, wire_id: str, index: int, point: Point) -> None:
        self.wires[wire_id].controls[index] = point

    def definition_for(self, part: Component) -> Definition:
        definition = self.definitions[part.definition_id]
        changed = {name:value for name,value in part.properties.items()
                   if value != definition.properties.get(name) and
                   (name.endswith(("_ohms","_farads")) or name in ("taper","voltage_rating","power_watts","tolerance_percent","temperature_coefficient_ppm"))}
        standard_visual=False
        if part.model_asset_ref and definition.visual_asset_id:
            from .production_assets import model_binding
            visual=self.visual_model(part)
            reference=model_binding(definition.visual_asset_id)
            standard_visual=visual.production_id==definition.visual_asset_id and visual.sha256==reference.sha256 and all(getattr(visual,k)==getattr(reference,k) for k in ('format','units','offset_mm','rotation_degrees','mode','terminal_style','dynamic_bands','scale_to_package','reference_dimensions_mm'))
        if part.package_override is None and not changed and part.body_color is None and part.material_id is None and part.model_asset is None and (part.model_asset_ref is None or standard_visual):
            return definition
        engineering = definition.engineering.model_copy(deep=True) if definition.engineering else None
        if engineering:
            for name,value in changed.items():
                engineering.properties[name] = PropertyEvidence(value=value,status="PROVISIONAL",note="User-entered instance value; original manufacturer evidence applies to the catalog specification")
            if part.package_override:
                for name,value in (("dimensions_mm",list(part.package_override.dimensions)),
                                   ("terminal_positions_mm",{t:list(p) for t,p in part.package_override.terminals.items()})):
                    engineering.properties[name] = PropertyEvidence(value=value,status="PROVISIONAL",note="Instance-specific user package override; original catalog evidence remains in its snapshot")
        if engineering and (part.material_id or part.model_asset or part.model_asset_ref):
            engineering.properties["visible_appearance"]=PropertyEvidence(value=part.material_id or self.visual_model(part).name,status="PROVISIONAL",note="User visual model/material override; original catalog dimensions and evidence retained")
        updates={"engineering":engineering}
        if part.body_color:
            updates["color"]=part.body_color
            if engineering:engineering.properties["visible_appearance"]=PropertyEvidence(value=part.body_color,status="PROVISIONAL",note="User instance appearance override")
        if part.package_override:
            updates.update(dimensions=part.package_override.dimensions,terminals=part.package_override.terminals,physical_package=part.package_override)
        return definition.model_copy(update=updates)

    def set_package(self, component_id: str, package: PhysicalPackage) -> None:
        part = self.components[component_id]
        definition = self.definitions[part.definition_id]
        if set(package.terminals) != set(definition.terminals):
            raise ValueError("Package replacement must preserve every terminal ID")
        part.package_override = package.model_copy(deep=True)

    def endpoint(self, terminal: Terminal) -> Point:
        part = self.components[terminal.component_id]
        return part.transform(self.definition_for(part).terminals[terminal.terminal_id])

    def wire_path(self, wire: Wire) -> list[Point]:
        start, end = self.wire_endpoint(wire,'source'), self.wire_endpoint(wire,'destination')
        cable=next((c for c in self.cables.values() if wire.id in c.conductors.values() and c.jacket_start is not None),None)
        if cable:
            return [start,*wire.source_breakout_controls,*self.conductor_bundle_path(cable,wire),*wire.destination_breakout_controls,end]
        controls=[p for segment in wire.routing_segments for p in segment] if wire.routing_segments else wire.controls
        if wire.routing_reference_component:controls=[self.components[wire.routing_reference_component].transform(p) for p in controls]
        if controls:
            return [start, *controls, end]
        return [start, (start[0], end[1], max(start[2], end[2]) + 2), end]

    def wire_endpoint(self,wire,end):
        terminal=getattr(wire,end)
        return self.endpoint(terminal) if terminal else getattr(wire,end+'_free')

    def cable_path(self,cable):
        if cable.jacket_start is None:return []
        points=[cable.jacket_start,*cable.controls,cable.jacket_end]
        points=[self.components[cable.routing_reference_component].transform(p) for p in points] if cable.routing_reference_component else points
        if cable.pickup_exit_local is not None and cable.pickup_component_id in self.components:points[0]=self.components[cable.pickup_component_id].transform(cable.pickup_exit_local)
        return points

    def conductor_bundle_path(self,cable,wire):
        """Distinct insulated cores around a shared route; no net inference from proximity."""
        path=self.cable_path(cable)
        if len(cable.conductor_wire_ids)==1 and wire.id in cable.conductor_wire_ids:return path
        ids=[*cable.conductor_wire_ids,*([cable.shield_wire_id] if cable.shield_wire_id else []),*cable.subshield_wire_ids]
        index=ids.index(wire.id);count=len(cable.conductor_wire_ids)
        phase=math.tau*(index%max(1,count))/max(1,count)
        radius=(cable.jacket_diameter_mm or 3)*(.22 if index<count else .36)
        result=[]
        for i,point in enumerate(path):
            before=path[max(0,i-1)];after=path[min(len(path)-1,i+1)];direction=[b-a for a,b in zip(before,after)];norm=math.sqrt(sum(v*v for v in direction))
            if norm<1e-9:direction=[0,1,0]
            else:direction=[v/norm for v in direction]
            reference=(0,0,1) if abs(direction[2])<.95 else (0,1,0)
            n=[direction[1]*reference[2]-direction[2]*reference[1],direction[2]*reference[0]-direction[0]*reference[2],direction[0]*reference[1]-direction[1]*reference[0]]
            norm=math.sqrt(sum(v*v for v in n));n=[v/norm for v in n]
            b=[direction[1]*n[2]-direction[2]*n[1],direction[2]*n[0]-direction[0]*n[2],direction[0]*n[1]-direction[1]*n[0]]
            result.append(tuple(v+radius*(math.cos(phase)*a+math.sin(phase)*c) for v,a,c in zip(point,n,b)))
        return result

    @model_validator(mode="after")
    def check_references(self):
        for key,asset in self.model_assets.items():
            if key!=asset.sha256:raise ValueError("Visual asset snapshot hash does not match its identity")
        for key, part in self.components.items():
            if part.model_asset_ref and part.model_asset_ref not in self.model_assets:raise ValueError("Missing project visual asset snapshot")
            if key != part.id or part.definition_id not in self.definitions:
                raise ValueError(f"Invalid component or missing definition for {key}")
            definition = self.definitions[part.definition_id]
            from .materials import MATERIALS
            if part.material_id is not None and part.material_id not in MATERIALS:raise ValueError("Unknown surface material")
            if part.package_override and set(part.package_override.terminals) != set(definition.terminals):
                raise ValueError("Package override must preserve terminal IDs")
            for name, value in part.properties.items():
                if name.endswith(("_ohms", "_farads")) and (
                    isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0
                ):
                    raise ValueError(f"Invalid electrical value for {name}")
            if definition.states:
                position = part.properties.get("position")
                if type(position) is not int or not 1 <= position <= len(definition.states):
                    raise ValueError(f"Invalid switch position for {part.name}")
        for part in self.components.values():
            definition=self.definitions[part.definition_id]
            if part.passive_leads and (definition.shape not in ('cap','resistor') or set(part.passive_leads)!=set(definition.terminals)):
                raise ValueError('Passive leads must match a two-terminal passive definition')
            for lead in part.passive_leads.values():
                if lead.attachment:
                    if lead.attachment.component_id==part.id:raise ValueError('Self-attached passive lead')
                    try:self.endpoint(lead.attachment)
                    except KeyError as error:raise ValueError('Unknown passive lead attachment') from error
        for key, wire in self.wires.items():
            if wire.routing_reference_component and wire.routing_reference_component not in self.components:raise ValueError('Unknown wire routing reference')
            if key != wire.id:
                raise ValueError(f"Invalid wire identifier {key}")
            for terminal in (wire.source, wire.destination):
                if terminal is None:continue
                try:
                    self.endpoint(terminal)
                except KeyError as error:
                    raise ValueError(f"Unknown wire endpoint {terminal}") from error
            if wire.diagram_style != "solid":
                from .wire_geometry import dash_pattern, length
                pattern=dash_pattern(wire)
                if length(self.wire_path(wire))/sum(pattern)*len(pattern) > 19000:
                    raise ValueError("Wire dash pattern is too dense for this route; increase dash lengths")
        for key, net in self.named_nets.items():
            if key != net.id:
                raise ValueError("Invalid named net identifier")
            for terminal in net.terminals:
                try:
                    self.endpoint(terminal)
                except KeyError as error:
                    raise ValueError("Unknown named net terminal") from error
        occupied=set()
        for key,definition in self.cable_definitions.items():
            if key!=definition.id:raise ValueError('Invalid cable definition ID')
        for key, cable in self.cables.items():
            cable.stable_conductors()
            if cable.pickup_component_id is not None:
                if cable.pickup_component_id not in self.components:raise ValueError('Unknown source pickup instance')
                definition=self.definition_for(self.components[cable.pickup_component_id])
                if any(pin not in definition.terminals for pin in cable.pickup_terminal_map.values()):raise ValueError('Unknown documented pickup terminal')
            if cable.routing_reference_component and cable.routing_reference_component not in self.components:raise ValueError('Unknown cable routing reference')
            if any(w not in self.wires for w in cable.subshield_wire_ids):raise ValueError('Unknown sub-shield conductor')
            if cable.definition_id:
                definition=self.cable_definitions.get(cable.definition_id)
                if definition is None or definition.conductor_count!=len(cable.conductor_wire_ids) or definition.shielded!=(cable.shield_wire_id is not None):
                    raise ValueError('Cable definition/conductor count or shield mismatch')
                if definition.subshield_count!=len(cable.subshield_wire_ids):raise ValueError('Cable sub-shield count mismatch')
            members=set(cable.conductor_wire_ids)|({cable.shield_wire_id} if cable.shield_wire_id else set())|set(cable.subshield_wire_ids)
            if occupied & members:raise ValueError('A conductor belongs to multiple cables')
            occupied |= members
            if key != cable.id or any(w not in self.wires for w in cable.conductor_wire_ids):
                raise ValueError("Invalid cable conductor reference")
            if len(set(cable.conductor_wire_ids)) != len(cable.conductor_wire_ids):
                raise ValueError("Cable conductors must be individually addressable")
            if cable.shield_wire_id is not None:
                if cable.shield_wire_id not in self.wires or cable.shield_wire_id in cable.conductor_wire_ids:
                    raise ValueError("Cable shield must have a separate wire identity")
        return self


def load(path: Path) -> Project:
    p=Project.model_validate_json(path.read_bytes())
    if p.assembly and p.assembly.board:
        from .readiness import reconcile
        reconcile(p)
    return p


def save(project: Project, path: Path) -> None:
    from .user_data import validate_user_destination
    path=validate_user_destination(path)
    data = Project.model_validate(project.model_dump()).model_dump()
    if project.assembly is None:
        data.pop('assembly', None)  # Keep ordinary projects readable by older v8 clients.
    temporary = None
    try:
        with NamedTemporaryFile(mode="w", encoding="utf-8", newline="\n", dir=path.parent,
                                prefix=".diyilc-", delete=False) as stream:
            temporary = Path(stream.name)
            json.dump(data, stream, indent=2, sort_keys=True, allow_nan=False)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        temporary.replace(path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)

PassiveLead.model_rebuild()
Component.model_rebuild()
Project.model_rebuild()
