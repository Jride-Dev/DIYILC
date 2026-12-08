"""Identify 100 non-color geometry targets before production. Only acceptance-gated rows count."""
import json
from pathlib import Path
root=Path(__file__).resolve().parents[2]
families={
'potentiometer':['24_split','16_split','16_dshaft','24_solid_635','24_long_bushing','25_split','28_sealed','9_right_angle_pcb','12_right_angle_pcb','16_push_pull','24_push_pull','24_push_push','24_concentric','24_dual_gang','24_dual_gang_pcb'],
'capacitor':['disc_12','disc_5','disc_10','disc_15','multilayer_4x3','polyester_box_7x3','polyester_box_12x6','polypropylene_axial_16x8','polypropylene_axial_25x13','polyester_radial_dip','polypropylene_box_18x9','paper_oil_axial_25x10','paper_oil_axial_35x15','molded_rectangular_vintage','vintage_tubular_30x8','electrolytic_radial_5x11','electrolytic_radial_8x16','electrolytic_axial_10x20','tantalum_dipped','feedthrough_ceramic'],
'resistor':['axial_metal_0p25','carbon_composition_0p25','carbon_composition_0p5','carbon_composition_1w','carbon_film_0p25','carbon_film_0p5','metal_film_0p5','metal_film_1w','metal_oxide_2w','wirewound_3w','ceramic_power_5w','ceramic_power_10w','smd_0603','smd_1206','smd_2512'],
'pickup':['traditional_49','strat_flush','strat_staggered','tele_bridge','tele_neck','covered_screw_slug','p90_soapbar','p90_dogear','jazzmaster','jaguar_claw','filtertron','mini_humbucker','wide_range','lipstick','single_rail_strat','dual_rail_humbucker','dual_hex_humbucker','dual_screw_humbucker','stacked_strat','precision_split','jazz_bass_neck','active_sealed','bass_soapbar','seven_string_humbucker','p90_seven_string','sd_sh4_standard','dimarzio_dp100_standard','emg81_solderless','fender_texas_neck','sd_shr1_bridge'],
'switch':['blade5_open','blade3_open','blade4_detent','super4pole5way','mini_spdt_toggle','full_dpdt_toggle','submini_dpdt_toggle','lp_straight_toggle','lp_right_angle_toggle','rotary_2p6way','slide_dpdt','enclosed3_blade'],
'jack':['open_ts','open_trs','open_ts_normal','open_trs_longbushing','enclosed_pcb_six_contact','barrel_trs','endpin_trs','mini_35mm_pcb']}
refs={'potentiometer':['cts450g','bourns183','commons_pots'],'capacitor':['tedss_caps','fuzzfaced_caps','montances_caps'],'resistor':['vishay_color','northcoast_resistors'],'pickup':['sd_jb','pickup_database','commons_pickups'],'switch':['stewmac_lugs','electroswitch_selectors'],'jack':['switchcraft11']}
first={'potentiometer.24_split':{'base':'pot.standard.single_gang','body_dimensions_mm':[24,24,10]},'capacitor.disc_12':{'base':'capacitor.generic.ceramic_disc','body_dimensions_mm':[12,3,12]},'resistor.axial_metal_0p25':{'base':'resistor.generic.metal_film','body_dimensions_mm':[6.3,2.3,2.3]},'pickup.traditional_49':{'base':'pickup.generic.covered_screw_slug','body_dimensions_mm':[70,38,17]},'switch.blade5_open':{'base':'switch.blade.5way.strat','body_dimensions_mm':[40,17,14]},'jack.open_ts':{'base':'output_jack.switchcraft.11','body_dimensions_mm':[28,18,18]}}
assets=[]
for category,names in families.items():
 for name in names:
  key=category+'.'+name
  row={'id':key,'name':'Generic '+name.replace('_',' ')+' '+category,'category':category,'manufacturer':None,'part_number':None,'distinct_geometry_basis':name.replace('_',' '),'source_ids':refs[category],'status':'PLANNED','geometry_completion':'NOT_STARTED','material_completion':'NOT_STARTED','terminal_accuracy':'UNREVIEWED','dimensional_accuracy':'PROVISIONAL_GENERIC_TARGET','electrical_mapping':'UNREVIEWED','source_verification':'RESEARCH_REQUIRED','application_integration':False,'screenshot_approval':'PENDING','performance_testing':False,'model_file':None,'source_file':None,'missing_information':['Model not produced; does not count toward completed assets']}
  if key in first:row.update(first[key],production_batch='reference_six')
  assets.append(row)
assert len(assets)==100
manufacturer_rows={'sd_sh4_standard':('Seymour Duncan','SH-4 / standard / bridge / 4c'),'dimarzio_dp100_standard':('DiMarzio','DP100 / standard'),'emg81_solderless':('EMG','81 solderless'),'fender_texas_neck':('Fender','0992111000 neck'),'sd_shr1_bridge':('Seymour Duncan','SHR-1 bridge')}
for row in assets:
 tail=row['id'].split('.')[1]
 if tail in manufacturer_rows:row.update(manufacturer=manufacturer_rows[tail][0],part_number=manufacturer_rows[tail][1],name=manufacturer_rows[tail][1],dimensional_accuracy='REQUIRES_MODEL_SPECIFIC_EVIDENCE')
manifest={'target_count':100,'completed_count':0,'coordinate_convention':'Body local XY centered, +Z elevation, all source dimensions in mm; GLB exports meters explicitly','count_policy':'No value-only, color-only or mesh duplicate assets; completed only after all acceptance gates pass','assets':assets}
(root/'docs/phase8_asset_manifest.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
print('Identified 100 geometry targets; 6 reference recipes; 0 claimed complete')
