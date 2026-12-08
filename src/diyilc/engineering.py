"""Property-level evidence and component engineering data, independent of display labels."""
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, JsonValue, model_validator

VERIFICATION_CATEGORIES = ('electrical','terminals','conductors','magnetic_polarity','winding_direction',
    'dimensions','mounting','pole_construction','appearance','switch_contacts','lug_orientation','unclassified')


def property_category(name):
    if 'polarity' in name or name.startswith('magnet'): return 'magnetic_polarity'
    if 'winding' in name:return 'winding_direction'
    if 'conductor' in name:return 'conductors'
    if 'mount' in name:return 'mounting'
    if 'orientation' in name or 'lever' in name:return 'lug_orientation'
    if 'contact' in name:return 'switch_contacts'
    if 'terminal' in name or 'coil_terminals' == name:return 'terminals'
    if 'pole' in name:return 'pole_construction'
    if name in ('body_geometry','visible_appearance','physical_parts'):return 'appearance'
    if name.endswith('_mm') or name=='dimensions_mm':return 'dimensions'
    return 'electrical'


Verification = Literal['VERIFIED_MANUFACTURER','VERIFIED_MEASUREMENT','VERIFIED_SECONDARY','PROVISIONAL','UNKNOWN']
CONSTRUCTIONS = ('single_coil','humbucker','p90','single_coil_sized_humbucker','rail_humbucker',
    'dual_rail_humbucker','stacked_hum_canceling','precision_split_coil','jazz_single_coil',
    'soapbar_bass','active_humbucker','active_single_coil','dual_mode','multi_voice_active')
POLE_STYLES = ('round_slug','slotted_screw','hex_screw','dual_hex_rows','single_blade','dual_blades',
    'mixed_blade_screw','mixed_slug_screw','staggered','flush','magnetic_rod','covered','concealed')


class EngineeringRecord(BaseModel):
    model_config = ConfigDict(extra='forbid', allow_inf_nan=False)


class EvidenceSource(EngineeringRecord):
    id: str
    title: str
    url: str = ''
    revision: str = 'Not stated'
    accessed: str = '2026-12-01'
    document_hash: str | None = None
    kind: Literal['manufacturer','measurement','secondary'] = 'manufacturer'
    conditions: str = ''

    @model_validator(mode='after')
    def traceable(self):
        if self.kind == 'measurement':
            if not self.conditions:
                raise ValueError('Measurements require instrument and measurement conditions')
        elif not self.url.startswith(('https://','http://')):
            raise ValueError('Documentary evidence requires a source URL')
        return self


class PropertyEvidence(EngineeringRecord):
    category: str = 'unclassified'
    locator: str = ''
    value: JsonValue = None
    status: Verification = 'UNKNOWN'
    sources: list[str] = Field(default_factory=list)
    note: str = ''


class Coil(EngineeringRecord):
    id: str
    start: str | None = None
    finish: str | None = None
    magnetic_polarity: Literal['north','south','unknown'] = 'unknown'
    winding_direction: str = 'unknown'


class Conductor(EngineeringRecord):
    terminal_id: str
    color_name: str = 'Unspecified (functional identity only)'
    color_hex: str | None = Field(default=None, pattern=r'^#[0-9a-fA-F]{6}$')
    coil_id: str | None = None
    function: str
    evidence_property: str | None = None


class PolePiece(EngineeringRecord):
    style: Literal['round_slug','slotted_screw','hex_screw','blade','magnetic_rod','covered','concealed']
    position: tuple[float,float,float]
    dimensions: tuple[float,float,float]

    @model_validator(mode='after')
    def dimensions_positive(self):
        if any(value <= 0 for value in self.dimensions):
            raise ValueError('Pole dimensions must be positive')
        return self


class PhysicalPart(EngineeringRecord):
    id: str
    kind: Literal['housing','bobbin','cover','baseplate','mounting_tab','mounting_screw','cable_exit']
    primitive: Literal['box','cylinder'] = 'box'
    position: tuple[float,float,float]
    dimensions: tuple[float,float,float]
    material: str = 'unknown'
    color: str = Field(default='#394454',pattern=r'^#[0-9a-fA-F]{6}$')
    evidence_property: str | None = None

    @model_validator(mode='after')
    def valid_dimensions(self):
        if any(d<=0 for d in self.dimensions):raise ValueError('Physical part dimensions must be positive')
        return self


class MagneticConstruction(EngineeringRecord):
    magnet_type: str = 'unknown'
    configuration: str = 'unknown'
    pole_orientations: dict[str,str] = Field(default_factory=dict)


class PickupEngineering(EngineeringRecord):
    physical_parts: list[PhysicalPart] = Field(default_factory=list)
    magnetic: MagneticConstruction = Field(default_factory=MagneticConstruction)
    internal_connections: list[tuple[str,str]] = Field(default_factory=list)
    active_circuitry: str = 'unknown'
    construction: str
    pole_style: str
    coils: list[Coil]
    topology: str = 'Unspecified'
    active: bool = False
    supply_voltage: float | None = Field(default=None,gt=0)
    power_terminals: list[str] = Field(default_factory=list)
    conductors: list[Conductor] = Field(default_factory=list)
    poles: list[PolePiece] = Field(default_factory=list)
    mounting_points: list[tuple[float,float,float]] = Field(default_factory=list)
    cable_exit: tuple[float,float,float] | None = None
    cover_material: str = 'unknown'
    phase_convention: str = 'unknown'
    spacing_variant: str = 'unspecified'

    @model_validator(mode='after')
    def construction_known(self):
        if self.construction not in CONSTRUCTIONS or self.pole_style not in POLE_STYLES:
            raise ValueError('Unsupported pickup construction or pole-piece style')
        if len({coil.id for coil in self.coils}) != len(self.coils):
            raise ValueError('Coil IDs must be unique')
        return self


class EngineeringData(EngineeringRecord):
    manufacturer_id: str | None = None
    model: str = ''
    part_number: str = ''
    product_variant: str = ''
    sources: dict[str,EvidenceSource] = Field(default_factory=dict)
    properties: dict[str,PropertyEvidence] = Field(default_factory=dict)
    pickup: PickupEngineering | None = None
    renderer_2d: str = 'procedural.v1'
    renderer_3d: str = 'vtk.procedural.v1'
    limitations: list[str] = Field(default_factory=list)

    @model_validator(mode='after')
    def check_evidence(self):
        for key,source in self.sources.items():
            if key != source.id:
                raise ValueError('Evidence source key must match its ID')
        for name,prop in self.properties.items():
            if prop.category not in VERIFICATION_CATEGORIES:raise ValueError(f'Unknown verification category for {name}')
            if any(ref not in self.sources for ref in prop.sources):
                raise ValueError(f'Unknown evidence source for {name}')
            if prop.status.startswith('VERIFIED_'):
                if prop.value is None or not prop.sources:
                    raise ValueError(f'Verified property {name} requires a value and evidence')
                required={'VERIFIED_MANUFACTURER':'manufacturer','VERIFIED_MEASUREMENT':'measurement','VERIFIED_SECONDARY':'secondary'}[prop.status]
                if not any(self.sources[ref].kind == required for ref in prop.sources):
                    raise ValueError(f'Evidence kind does not support {name}')
        if self.manufacturer_id and (not self.model or not self.part_number or not self.sources):
            raise ValueError('Manufacturer entries require model, exact part/variant and documentation')
        return self

    def verification_groups(self):
        groups={category:[] for category in VERIFICATION_CATEGORIES if category!='unclassified'}
        for name,prop in self.properties.items():groups.setdefault(property_category(name) if prop.category=='unclassified' else prop.category,[]).append((name,prop.status))
        return groups

    @property
    def verification_summary(self):
        states={prop.status for prop in self.properties.values()}
        if not states or states == {'UNKNOWN'}:
            return 'UNKNOWN'
        if 'UNKNOWN' in states or 'PROVISIONAL' in states:
            return 'PARTIAL / PROVISIONAL'
        return 'DOCUMENTED PROPERTIES (see individual evidence)'


def validation_issues(definition):
    """Report missing engineering evidence; never promote a partially documented product."""
    issues=[]
    data=definition.engineering
    if not data:
        return ['Legacy/generic definition: no property-level engineering record']
    required={'dimensions_mm','terminal_positions_mm','terminal_roles','body_geometry','terminal_dimensions_mm','mounting_geometry'}
    if data.pickup:
        required |= {'construction','coil_count','coil_terminals','pole_geometry','conductor_mapping','active'}
        if data.pickup.active:
            required |= {'power_requirements'}
    if definition.states:
        required.add('contact_matrix')
    for name in sorted(required):
        prop=data.properties.get(name)
        if prop is None or not prop.status.startswith('VERIFIED_'):
            issues.append(f'{name}: {prop.status if prop else "UNKNOWN"}')
    return issues


def require_verified_definition(definition):
    issues=validation_issues(definition)
    if issues:
        raise ValueError('Cannot promote component to verified: '+ '; '.join(issues))
    return definition
