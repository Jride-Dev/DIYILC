"""Selected advanced packages; uncalled geometry stays explicitly provisional."""
import math
BOURNS='https://www.bourns.com/docs/Product-Datasheets/'
CTS='https://www.ctscorp.com/Files/DataSheets/Potentiometers/Potentiometer-450-datasheet.pdf'
OAK='https://www.electro-nc.com/sites/electro-nc/files/'
FENDER='https://www.fmicassets.com/Damroot/Original/10001/SM_0176770717_PUII_Strat-Jazz_Deluxe.pdf'

def recipes():
    rows=[]
    def row(key,name,manufacturer,part,kind,dims,source,base,**kw):
        rows.append(dict(id=key,definition_id='production84.'+key,name=name,manufacturer=manufacturer,part_number=part,kind=kind,body_dimensions_mm=list(dims),source_url=source,base=base,**kw))
    row('potentiometer.bourns_pushpull','Bourns PDB183-GTR01-504A2 / DPDT push-pull','Bourns','PDB183-GTR01-504A2','push_pull',(17,17,26.2),BOURNS+'PDB183-GTR.pdf','potentiometer.bourns.pdb183_gtr01_504a2',facts={'housing_diameter_mm':17,'shaft_diameter_mm':6,'switch_type':'DPDT','resistance_ohms':500000},values={'resistance_ohms':500000,'taper':'audio','pot_type':'push_pull','position':1},housing_depth=9.8,bushing=9.5,shaft=11.3,shaft_diameter=6)
    row('potentiometer.cts_pushpush','CTS 450TM-x-H / molded shaft, 041 SPDT push-push configuration','CTS','450TM-x-H / 041','push_push',(23.8,23.8,29.95),CTS,'pot.generic.push_push',facts={'housing_diameter_mm':23.8,'switch_type':'SPDT push-on push-off','switch_pretravel_mm':5.2},values={'resistance_ohms':100000,'taper':'linear','pot_type':'push_push','position':1},housing_depth=11.89,bushing=6.35,shaft=15.9,shaft_diameter=6.35)
    row('potentiometer.cts_concentric','CTS 450T-C2 / dual concentric configuration','CTS','450T-C2','concentric',(23.8,23.8,22.2),CTS,'pot.generic.concentric',facts={'housing_diameter_mm':23.8,'housing_depth_mm':22.2,'gang_count':2},values={'resistance_ohms':250000,'gang_b_resistance_ohms':500000,'taper':'audio','gang_b_taper':'audio','pot_type':'concentric'},housing_depth=22.2,bushing=6.35,shaft=17,shaft_diameter=6.35)
    row('potentiometer.bourns_blend','Bourns PDB182-GTRB1-504MN / M-N blend-balance','Bourns','PDB182-GTRB1-504MN','blend',(17,17,18),BOURNS+'PDB182-GTRB.pdf','pot.generic.blend',facts={'nominal_housing_mm':17,'gang_count':2,'blend_tapers':['M','N'],'resistance_ohms':500000},values={'resistance_ohms':500000,'gang_b_resistance_ohms':500000,'taper':'custom','gang_b_taper':'custom','pot_type':'blend','blend_taper_family':'MN'},housing_depth=18,bushing=9.5,shaft=9.5,shaft_diameter=6)
    row('potentiometer.bourns_pcb9','Bourns PTV09A-4020F-B104 / insulated shaft PCB package','Bourns','PTV09A-4020F-B104','pcb_pot',(9.5,11,9.5),BOURNS+'PTV09.pdf','pot.standard.single_gang',facts={'nominal_package_mm':9,'shaft_material':'insulated'},values={'resistance_ohms':100000,'taper':'linear','pot_type':'single'},housing_depth=9.5,bushing=6,shaft=20,shaft_diameter=6,substitution='Distinct PCB package substitutes for a duplicate no-load exterior; no-load is an uncounted reuse variant')
    row('switch.oak51973','Oak Grigsby 51973 / two-pole four-way','Oak Grigsby','51973','four_way',(47.625,9.525,35),OAK+'catalogoak.pdf','switch.blade.4way.tele',facts={'pole_count':2,'position_count':4,'detent_angle_degrees':22.5,'mount_hole_pitch_mm':41.275},values={'position':1})
    row('switch.fender_super','Fender 0992251000 / four-pole five-way Super Switch','Fender','0992251000','fender_super',(47.6,18,35),FENDER,'switch.blade.5way.fender_super_0992251000',facts={'pole_count':4,'position_count':5,'terminal_count':24},values={'position':1})
    row('switch.oak51970','Oak Grigsby 51970 / four-pole five-way Super Switch','Oak Grigsby','51970','oak_super',(47.625,20.9,34.9),OAK+'OakGrigsbySuperSwitch.pdf','switch.blade.5way.oak_grigsby_super',facts={'pole_count':4,'position_count':5,'side_envelope_mm':20.9,'wafer_envelope_height_mm':34.9,'mount_hole_pitch_mm':41.275,'mount_plate_width_mm':16.1},values={'position':1})
    row('jack.neutrik_nmj6hcd2','Neutrik NMJ6HCD2 / switched stereo PCB jack','Neutrik','NMJ6HCD2','switched_stereo',(20.61,18.2,15.67),'https://www.neutrik.com/en/product/nmj6hcd2','output_jack.neutrik.nmj6hcd2',facts={'switching_contact_count':3,'terminal_count':6},values={'position':1})
    row('jack.switchcraft152b','Switchcraft 152B / enclosed long barrel stereo','Switchcraft','152B','barrel',(40,12,12),'https://www.switchcraft.com/assets/1/24/152b_cd.pdf','jack-trs',facts={},values={})
    row('capacitor.nichicon_uvr','Nichicon UVR1E221MPD / 220 uF 25 V radial','Nichicon','UVR1E221MPD','electrolytic',(8,8,11.5),'https://www.nichicon.co.jp/english/series_items/catalog_pdf/e-uvr.pdf','capacitor.generic.electrolytic',facts={'can_diameter_mm':8,'can_length_mm':11.5,'lead_pitch_mm':3.5,'lead_diameter_mm':.6,'capacitance_farads':220e-6,'voltage_rating':25,'tolerance_percent':20,'polarity':'polarized'},values={'capacitance_farads':220e-6,'voltage_rating':25,'tolerance_percent':20,'polarity':'polarized','dielectric':'aluminum_electrolytic'})
    row('capacitor.cde150','CDE 150223J630DB / 22 nF 630 V axial wrap-and-fill','CDE','150223J630DB','axial_film',(16.5,7,7),'https://www.cde.com/resources/catalogs/150.pdf','capacitor.generic.axial_film',facts={'body_length_max_mm':16.5,'body_diameter_max_mm':7,'lead_diameter_mm':.6,'capacitance_farads':22e-9,'voltage_rating':630,'tolerance_percent':5,'polarity':'nonpolar'},values={'capacitance_farads':22e-9,'voltage_rating':630,'tolerance_percent':5,'polarity':'nonpolar','dielectric':'metallized_polyester'})
    for r in rows:
        r['fact_locator']={
            'push_pull':'PDB183-GTR: model selection and product dimensions; 17 mm, 6 mm shaft, 504 audio and DPDT option',
            'push_push':'CTS 450 Rev E pp.5 and 8: 450TM molded-shaft outline and 041 SPDT push-on/push-off switch, pretravel 5.2 mm',
            'concentric':'CTS 450 Rev E p.4: 450T-C2 dual concentric drawing, 23.8 mm diameter and 22.2 mm housing; custom shaft/resistance not certified',
            'blend':'PDB182-GTRB: model selection table, 17 mm dual potentiometer, 504MN taper option; curves separately sourced',
            'pcb_pot':'PTV09 insulated-shaft potentiometer: 9 mm nominal family; uncalled selected suffix dimensions remain provisional',
            'four_way':'Oak catalog p.4: 51973 row and labeled outline: 2 poles, 4 positions, 22.5 degrees and 1.625 inch mounting pitch',
            'fender_super':'Fender service manual parts list, selected 0992251000 Super Switch; four poles and five states; no dimensional lug map',
            'oak_super':'Oak Grigsby Super Switch drawing: 51970 row (not 52026), 4 poles/5 positions, side 20.9, height 34.9, mount pitch 41.275 and plate width 16.1 mm',
            'switched_stereo':'NMJ6HCD2 product technical information and ST-NMJ6HCD2 drawing; six contacts, three normally closed pairs',
            'barrel':'Drawing retrieval denied; no manufacturer dimensional facts promoted',
            'electrolytic':'Nichicon UVR catalog p.2: 25 V / 220 uF standard-rating row, 8 x 11.5 can, 3.5 pitch, 0.6 lead; series specification +/-20%',
            'axial_film':'CDE 150 catalog p.4: 150223J630DB row, 0.022 uF/630 V, 7 x 16.5 maximum, 0.6 lead; J +/-5% ordering code'
        }[r['kind']]
        k=r['kind'];w,d,h=r['body_dimensions_mm'];pins={}
        if k in ('push_pull','push_push','concentric','blend','pcb_pot'):
            depth=r['housing_depth'];count=2 if k in ('concentric','blend') else 1
            for gang in range(count):
                for i,pin in enumerate(('lug_1','wiper','lug_3')):pins[('gang_b_' if gang else '')+pin]=[(i-1)*(10.41 if k=='concentric' else 5),d/2+4,1.5+gang*10]
            if k!='pcb_pot':pins['case_ground']=[0,-d/2-.15,depth*.45]
            if k=='push_pull':
                for pole,x in (('a',-3),('b',3)):
                    for i,role in enumerate(('throw_1','common','throw_2')):pins[f'switch_{pole}_{role}']=[x,-5+i*4,-18.4]
            if k=='push_push':
                for i,pin in enumerate(('switch_throw_1','switch_common','switch_throw_2')):pins[pin]=[(i-1)*6,14,-9]
        elif k=='four_way':
            names=['pole_a_common',*[f'pole_a_throw_{i}' for i in range(1,5)],*[f'pole_b_throw_{i}' for i in range(4,0,-1)],'pole_b_common']
            for i,pin in enumerate(names):
                a=math.radians(192+i*17.3);pins[pin]=[22*math.cos(a),0,25+22*math.sin(a)]
        elif k in ('oak_super','fender_super'):
            for bank,y in enumerate((-5,5) if k=='fender_super' else (-7.5,7.5)):
                for section in range(2):
                    pole='abcd'[bank*2+section];roles=['common',*[f'throw_{i}' for i in range(1,6)]]
                    for i,role in enumerate(roles):
                        a=math.radians(186+(section*6+i)*15.2);pins[f'pole_{pole}_{role}']=[22*math.cos(a),y,25+22*math.sin(a)] if k=='oak_super' else [(-1 if section==0 else 1)*(2.5+i*3.4),y,3+abs(i-2.5)*.4]
        elif k=='switched_stereo':pins={p:[x,y,0] for x,a,b in [(-6.395,'tip','tip_normal'),(-.045,'ring','ring_normal'),(6.305,'sleeve','sleeve_normal')] for p,y in [(a,-8.115),(b,8.115)]}
        elif k=='barrel':pins={'tip':[-21,-4,5],'ring':[-21,0,7],'sleeve':[-21,4,5]}
        elif k=='electrolytic':pins={'positive':[-1.75,0,-5],'negative':[1.75,0,-5]}
        else:pins={'a':[-12,0,3.5],'b':[12,0,3.5]}
        r['terminals']=pins;r['limitations']=['Original detailed exterior; uncalled fine geometry, finishes and mounting coordinates provisional','No whole-component manufacturer certification','Terminal coordinates provisional unless a named source independently establishes them']
        if k in ('fender_super','oak_super','four_way'):r['limitations']+=['Lug layout follows reference construction; metric fan-out coordinates are provisional, not dimensional measurements from photographs','Logical pole IDs do not certify installed viewing orientation; meter-check physical lug mapping']
        if k in ('push_push','concentric'):r['limitations']+=['Selected documented configurable model family; resistance/shaft length options shown are a design configuration, not a claim of a stocked custom ordering suffix']
    return rows

