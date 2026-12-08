"""Production recipes with field-scoped mechanical evidence; unspecified details stay provisional."""
BOURNS='https://www.bourns.com/docs/Product-Datasheets/PDB241-GTR.pdf'
CTS='https://www.ctscorp.com/Files/DataSheets/Potentiometers/Potentiometer-450G-datasheet.pdf'
ALPHA='https://www.taiwanalpha.com/downloads?id=95&target=products'
CDE='https://www.cde.com/resources/catalogs/225p.pdf'
VISHAY='https://www.vishay.com/docs/28724/mrs16m25.pdf'
SD='https://www.seymourduncan.com/single-product/jb-model'
SD_DRAW='https://www.seymourduncan.com/wp-content/uploads/2019/08/HB-6-String-Uncovered-Short-Magnet-Short-Leg-Bottom-Plate.gif'
X2N='https://d2emr0qhzqfj88.cloudfront.net/s3fs-public/diagrams/X2N_DAXdim_1.pdf'
OAK='https://www.electro-nc.com/sites/electro-nc/files/catalogoak.pdf'
JACK='https://www.switchcraft.com/assets/1/24/11_cd.pdf'
VINTAGE='https://www.worldradiohistory.com/Archive-Radio-Maintenance/50s/Radio-Maintenance-1950-05.pdf'

def recipes():
 rows=[]
 def row(key,name,base,dims,pins,source,facts,**extra):
  rows.append(dict(id=key,name=name,base=base,body_dimensions_mm=dims,terminals=pins,source_url=source,verified_dimensions=facts,provisional=['Small construction details, surface finish, body markings and terminal coordinates unless individually sourced','No whole-component manufacturer dimensional certification'],**extra))
 def potpins(spacing,y,z,ground):return {'lug_1':[-spacing,y,z],'wiper':[0,y,z],'lug_3':[spacing,y,z],'case_ground':ground}
 row('potentiometer.bourns_pdb241_gtr02','Bourns PDB241-GTR02-504A2 / short plain shaft','pot.standard.single_gang',[24,24,11.5],potpins(6.7,16,1.5,[0,-8,.5]),BOURNS,{'body_diameter_mm':24,'body_depth_mm':11.5,'bushing_length_mm':9.5,'shaft_length_from_mount_mm':19,'shaft_diameter_mm':6.35,'lug_pitch_mm':6.7,'lug_eyelet_diameter_mm':2},manufacturer='Bourns',part_number='PDB241-GTR02-504A2',values={'resistance_ohms':500000,'taper':'audio','tolerance_percent':20},shaft='plain',bushing=9.5,shaft_total=19,shaft_diameter=6.35)
 row('potentiometer.cts_450g_split','CTS 450GT24K504B4S / split 24-tooth shaft','potentiometer.cts.450gt24k504b4s',[23.8,23.8,11.3],potpins(6.8,19,1,[0,-8,.5]),CTS,{'body_diameter_mm':23.8,'body_depth_mm':11.3,'shaft_length_from_mount_mm':12.7,'shaft_diameter_mm':6,'bushing_length_mm':6.35},manufacturer='CTS',part_number='450GT24K504B4S',shaft='split',bushing=6.35,shaft_total=12.7,shaft_diameter=6)
 row('potentiometer.alpha16_style','Generic Alpha RV16AF-10-style mini / provisional','pot.standard.single_gang',[16,16,7],potpins(5,11.5,1,[0,-5,.4]),ALPHA,{'nominal_housing_mm':16},shaft='mini_split',bushing=6,shaft_total=15,shaft_diameter=6,provisional_variant='RV16AF-10 family referenced; suffix and small geometry unverified')
 row('capacitor.cde225p_223_400','CDE 225P22394XA3 / 22 nF 400 V','capacitor.generic.polyester_film',[20.3,7.9,14.7],{'a':[-7.8,0,-4],'b':[7.8,0,-4]},CDE,{'body_length_max_mm':20.3,'body_thickness_max_mm':7.9,'body_height_max_mm':14.7,'lead_spacing_mm':15.6,'lead_diameter_mm':.6},manufacturer='Cornell Dubilier',part_number='225P22394XA3',values={'capacitance_farads':22e-9,'voltage_rating':400,'tolerance_percent':10,'dielectric':'polyester'},marking_style='cde225p')
 row('capacitor.disc75','Generic dipped ceramic disc / 22 nF','capacitor.generic.ceramic_disc',[7.5,2.6,7.5],{'a':[-2.5,0,-3],'b':[2.5,0,-3]},'https://www.vishay.com/en/product/28549/',{},values={'capacitance_farads':22e-9,'tolerance_percent':20,'dielectric':'ceramic'},marking_style='disc')
 row('capacitor.vintage_paper_tubular','Generic vintage molded paper tubular / Telecap-style','capacitor.generic.polyester_film',[25,8,8],{'a':[-14,0,4],'b':[14,0,4]},VINTAGE,{},values={'capacitance_farads':22e-9,'tolerance_percent':20,'dielectric':'paper','voltage_rating':0},marking_style='tubular',provisional_variant='1950 Sprague Telecap paper/oil molded tubular construction referenced; no Sprague product identity, voltage or dimensions claimed')
 row('resistor.carbon_comp_half','Generic carbon composition / half-watt-style','resistor.generic.carbon_composition',[9.5,3.5,3.5],{'a':[-6,0,1.75],'b':[6,0,1.75]},'https://www.ohmite.com/CompositIOn/',{},values={'resistance_ohms':470000,'tolerance_percent':5},marking_style='bands',provisional_variant='Generic construction and dimensions; half-watt-style is not a certified power rating')
 row('resistor.mrs25','Vishay MRS25 / 47 kOhm 1%','resistor.generic.metal_film',[6.5,2.5,2.5],{'a':[-4.5,0,1.25],'b':[4.5,0,1.25]},VISHAY,{'body_length_max_mm':6.5,'body_diameter_max_mm':2.5,'lead_diameter_mm':.6},manufacturer='Vishay',part_number='MRS25000C4702FCT00',values={'resistance_ohms':47000,'tolerance_percent':1},marking_style='bands')
 pins={pin:[x,25,2] for pin,x in zip(('coil_a_start','coil_a_finish','coil_b_start','coil_b_finish','shield'),(-8,-4,0,4,8))}
 row('pickup.sh4_jb','Seymour Duncan SH-4 JB / uncovered black, standard spacing','pickup.seymour_duncan.sh4.bridge.4c.uncovered',[68.453,36.5252,19.7104],pins,SD_DRAW,{'bobbin_length_mm':2.624*25.4,'baseplate_length_mm':2.695*25.4,'mount_hole_pitch_mm':3.063*25.4,'width_mm':1.438*25.4,'overall_height_mm':.776*25.4},manufacturer='Seymour Duncan',part_number='SH-4',pickup_style='screw_slug',photo_url=SD)
 row('pickup.x2n_dp102','DiMarzio DP102 X2N / black dual blade','pickup.dimarzio.dp102',[68.58,38.1,24.9428],pins,X2N,{'baseplate_length_mm':2.7*25.4,'bobbin_length_mm':2.635*25.4,'width_mm':1.5*25.4,'blade_length_mm':2.2*25.4,'mount_hole_pitch_mm':3.1*25.4,'body_height_mm':.663*25.4,'overall_height_mm':.982*25.4},manufacturer='DiMarzio',part_number='DP102',pickup_style='dual_blade',photo_url='https://www.dimarzio.com/pickups/high-power/x2n')
 import math
 pins={pin:[17.5*math.cos(math.radians(200+i*20)),0,18+17.5*math.sin(math.radians(200+i*20))] for i,pin in enumerate(('pole_a_common','pole_a_throw_1','pole_a_throw_2','pole_a_throw_3','pole_b_throw_3','pole_b_throw_2','pole_b_throw_1','pole_b_common'))}
 row('switch.oak51993','Oak Grigsby 51993 five-way / provisional small geometry','switch.blade.5way.strat',[47.625,9.525,30],pins,OAK,{'frame_length_mm':1.875*25.4,'mount_hole_pitch_mm':1.625*25.4,'frame_width_mm':.375*25.4,'lever_length_mm':.625*25.4,'lever_thickness_mm':.05*25.4,'detent_angle_degrees':15},manufacturer='Oak Grigsby',part_number='51993',lug_coordinate_status='PROVISIONAL; functional pole IDs/contact matrix retained, precise angular clip positions require product drawing')
 row('jack.switchcraft11_style','Generic Switchcraft 11-style open TS / provisional details','output_jack.switchcraft.11',[25.78,14.3,25.4],{'tip':[-10,7,3],'sleeve':[7,7,3]},JACK,{'bushing_thread':'3/8-32 UNEF','maximum_width_mm':14.3},provisional_variant='Switchcraft 11 reference; spring profile and solder coordinates unverified, no exact-replica claim')
 for r in rows:
  r['definition_id']='production82.'+r['id'];r['marking_style']=r.get('marking_style','none')
  if r['id'].startswith('pickup.'):
   r['provisional'].append('Row centers use the explicit provisional 18 mm design spacing; unlabeled/tab-offset callouts are not treated as row-pitch evidence')
 return rows
