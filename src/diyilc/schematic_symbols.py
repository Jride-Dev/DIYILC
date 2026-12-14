"""Electrical symbol families and source-pin functions, independent of packages."""
import re
from dataclasses import dataclass

@dataclass(frozen=True)
class SymbolKind:
    id:str
    category:str
    unit:str=''
    style:str='box'

def symbol_registry():
    result={}
    groups={
      'Passives':'resistor variable_resistor potentiometer trimmer capacitor polarized_capacitor inductor transformer coupled_inductor',
      'Semiconductors':'diode zener schottky led rectifier npn pnp nmos pmos njfet pjfet transistor',
      'Integrated circuits':'opamp comparator timer regulator audio_amplifier ic',
      'Power':'battery dc_source ac_source positive_rail negative_rail ground chassis_ground protective_earth virtual_ground power_flag fuse',
      'Connectors':'mono_jack stereo_jack switched_jack dc_jack rca xlr pin_header',
      'Switches':'spst spdt dpdt 3pdt rotary_switch momentary latching selector relay',
      'Amplifier':'tube multi_section_tube pentode tube_socket output_transformer power_transformer choke terminal_strip turret_board eyelet_board loudspeaker',
      'Guitar':'single_coil_pickup humbucker multi_coil_pickup special_pot',
      'Unresolved':'unknown'}
    for category,kinds in groups.items():
        for kind in kinds.split():
            unit='Ω' if kind in ('resistor','variable_resistor','potentiometer','trimmer','special_pot') else 'F' if 'capacitor' in kind else 'H' if kind in ('inductor','choke') else 'V' if kind in ('battery','dc_source','ac_source','positive_rail','negative_rail') else ''
            style=kind if kind in ('resistor','capacitor','polarized_capacitor','battery','diode','led','npn','pnp','opamp','tube','ground') else 'box'
            result[kind]=SymbolKind(kind,category,unit,style)
    return result

ALIASES={
 'r':'resistor','r_small':'resistor','r_us':'resistor','r_variable':'variable_resistor','r_potentiometer':'potentiometer','r_potentiometer_trim':'trimmer',
 'c':'capacitor','c_small':'capacitor','c_polarized':'polarized_capacitor','c_pol':'polarized_capacitor','c_polarized_small':'polarized_capacitor',
 'l':'inductor','l_small':'inductor','transformer_1p_1s':'transformer','coupled_inductors':'coupled_inductor',
 'd':'diode','d_small':'diode','d_zener':'zener','d_schottky':'schottky','led':'led','d_bridge':'rectifier',
 'q_npn_bce':'npn','q_npn_bec':'npn','q_npn_cbe':'npn','q_pnp_bce':'pnp','q_pnp_bec':'pnp','q_nmos_gds':'nmos','q_pmos_gds':'pmos','q_njfet_gds':'njfet','q_pjfet_gds':'pjfet',
 'opamp_dual':'opamp','opamp':'opamp','comparator':'comparator','timer':'timer','regulator':'regulator','audio_amplifier':'audio_amplifier',
 'battery':'battery','battery_cell':'battery','vdc':'dc_source','vac':'ac_source','voltage_dc':'dc_source','voltage_ac':'ac_source',
 'gnd':'ground','gnda':'ground','gndd':'ground','gns':'chassis_ground','chassis':'chassis_ground','earth':'protective_earth','gnvpwr':'chassis_ground','pwr_flag':'power_flag','vref':'virtual_ground','fuse':'fuse',
 'audiojack2':'mono_jack','audiojack3':'stereo_jack','audiojack2_switch':'switched_jack','audiojack3_switch':'switched_jack','barrel_jack':'dc_jack','rca':'rca','xlr3':'xlr',
 'sw_spst':'spst','sw_spdt':'spdt','sw_dpdt':'dpdt','sw_3pdt':'3pdt','sw_push':'momentary','sw_rotary':'rotary_switch',
 'triode':'tube','double_triode':'tube','tube_socket':'tube_socket','terminal_strip':'terminal_strip','turret_board':'turret_board','eyelet_board':'eyelet_board',
 'single_coil_pickup':'single_coil_pickup','singlecoil':'single_coil_pickup','humbucker':'humbucker','multi_coil_pickup':'multi_coil_pickup','multicoil':'multi_coil_pickup','selector':'selector'}

def identify_symbol(symbol,description=''):
    library,_,name=symbol.rpartition(':');name=name.casefold();library=library.casefold()
    if name in ALIASES:return ALIASES[name]
    if name in ('speaker','loudspeaker','speaker_small'):return 'loudspeaker'
    if name in ('output_transformer','transformer_output') or re.search(r'\boutput transformer\b',description,re.I):
        return 'output_transformer'
    if re.fullmatch(r'transformer_\d+p\d*c?_\d+s\d*c?',name):return 'transformer'
    for pattern,kind in [('npn','npn'),('pnp','pnp'),('n-channel mosfet','nmos'),('p-channel mosfet','pmos'),('operational amplifier','opamp'),('triode','tube')]:
        if re.search(r'\b'+re.escape(pattern)+r'\b',description.casefold()):return kind
    if library=='amplifier_operational':return 'opamp'
    if library=='comparator':return 'comparator'
    if library.startswith('regulator_'):return 'regulator'
    if library=='amplifier_audio':return 'audio_amplifier'
    if library.startswith('connector') and (name.startswith('conn_') or name.startswith('pinheader')):return 'pin_header'
    if library.startswith('relay'):return 'relay'
    if library=='power':return 'negative_rail' if name.startswith('-') else 'positive_rail'
    return 'unknown'

def pin_function(name,kind,number='',symbol=''):
    name=name.strip();lower=name.casefold()
    if lower in ('','~'):return {'Device:C_Polarized':{'1':'positive','2':'negative'},'Device:C_Polarized_Small':{'1':'positive','2':'negative'}}.get(symbol,{}).get(number,'unknown')
    if kind in ('npn','pnp','transistor'):return {'b':'base','c':'collector','e':'emitter'}.get(lower,lower)
    if kind in ('nmos','pmos','njfet','pjfet'):return {'g':'gate','d':'drain','s':'source'}.get(lower,lower)
    if kind in ('mono_jack','stereo_jack','switched_jack'):return {'t':'tip','r':'ring','s':'sleeve','tn':'tip_normal','rn':'ring_normal','sn':'sleeve_normal'}.get(lower,lower)
    if kind in ('opamp','comparator'):return {'+':'non_inverting','-':'inverting','in+':'non_inverting','in-':'inverting','out':'output','v+':'positive_supply','v-':'negative_supply','vcc':'positive_supply','vee':'negative_supply'}.get(lower,lower)
    if kind in ('diode','zener','schottky','led','rectifier'):return {'a':'anode','k':'cathode'}.get(lower,lower)
    if kind in ('battery','polarized_capacitor','dc_source','ac_source'):return {'+':'positive','-':'negative'}.get(lower,lower)
    if kind=='tube':return {'a':'plate','g':'grid','k':'cathode'}.get(lower,lower)
    if kind in ('potentiometer','trimmer','special_pot'):return {'1':'lug_1','2':'wiper','3':'lug_3'}.get(lower,lower)
    return lower

def net_domain(name):
    n=name.casefold()
    if n in ('earth','pe','protective_earth'):return 'protective_earth'
    if n in ('chassis','chassis_gnd','cgnd','gns'):return 'chassis_ground'
    if n in ('vref','vbias','vgnd','virtual_ground','reference'):return 'reference'
    if n in ('gnd','agnd','dgnd','pgnd','gnda','gndd','signal_ground'):return 'signal_ground'
    if n.startswith(('+','-')) or n in ('vcc','vdd','vee','vss','ht','b+'):return 'power'
    return 'signal'
