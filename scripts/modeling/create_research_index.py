"""Research inventory; photographic morphology is never numeric/manufacturer electrical evidence."""
import json
from pathlib import Path
root=Path(__file__).resolve().parents[2]
entries=[
('commons_pots','potentiometer','https://commons.wikimedia.org/wiki/Category:Potentiometers','photograph_index','REVIEWED','Housing, terminal-board and shaft morphology; license must be checked per file'),
('tedss_pots','potentiometer','https://www.tedss.com/Potentiometers','reseller','REVIEWED','Package variety; no photo-derived dimensions'),
('jlc_symbols','potentiometer','https://jlcpcb.com/blog/potentiometer-symbol-guide','secondary','REVIEWED','Symbol/terminal concepts; not physical lug-coordinate evidence'),
('pot_library','potentiometer','https://www.potentiometers.com/pdf_library.cfm?tab=BR','document_index','REVIEWED','Links to Bourns data; individual part suffix matters'),
('tedss_caps','capacitor','https://capacitor.tedss.com/CapacitorGuide','secondary','INACCESSIBLE_403','No facts extracted'),
('eeworld_caps','capacitor','https://en.eeworld.com.cn/news/mndz/eic104148.html','secondary','INACCESSIBLE_502','No facts extracted'),
('fuzzfaced_caps','capacitor','https://www.fuzzfaced.net/stratocaster-capacitors.html','secondary','REVIEWED','Vintage construction/marking examples; historical text includes unit ambiguities and is not promoted to ratings'),
('montances_caps','capacitor','https://montancesguitarwiring.com/pages/capacitor-guide','secondary','REVIEWED','Construction and application guide; not dimension evidence'),
('ic_caps','capacitor','https://www.ic-online.com/blog/post/the-ultimate-capacitor-color-code-chart','secondary','REVIEWED','Marking overview; model markings will not assert an unverified rating'),
('northcoast_resistors','resistor','https://northcoastsynthesis.com/resistor-gallery/','render_reference','REVIEWED','Ray-traced resistor examples; not photographs or wattage dimensional evidence'),
('digikey_color','resistor','https://www.digikey.com/en/resources/conversion-calculators/conversion-calculator-resistor-color-code','distributor','INACCESSIBLE_403','Use manufacturer color-code reference instead'),
('vishay_color','resistor','https://www.vishay.com/en/resistors/color-code-calculator/','manufacturer','REVIEWED','Digit/multiplier/tolerance behavior; existing runtime band algorithm retained'),
('pickup_database','pickup','https://guitarpickupdatabase.com/','secondary','REVIEWED','Construction-family taxonomy; no copied dimension/color maps'),
('bizarre_pickups','pickup','https://drowninginguitars.com/2012/06/29/the-bizarre-guitar-pickup-encyclopedia/','photograph_reference','REVIEWED','Unusual housing morphology; resistance is not output level'),
('commons_pickups','pickup','https://commons.wikimedia.org/wiki/Category:Guitar_pickups','photograph_index','REVIEWED','License varies by file; no images redistributed'),
('producerhive_types','pickup','https://producerhive.com/buyer-guides/guitar-pickups/types-of-guitar-pickups/','secondary','REVIEWED','Family overview; not product-specific construction proof'),
('stringjoy_types','pickup','https://stringjoy.com/types-of-guitar-pickups-explained-compared/','secondary','REVIEWED','Construction overview; brand variations require separate evidence'),
('montances_switch','switch','https://montancesguitarwiring.com/pages/switch-guide','secondary','REVIEWED','Switch-family guide; exact lug arrangement not inferred from appearance'),
('stewmac_lugs','switch','https://www.stewmac.com/video-and-ideas/online-resources/learn-about-guitar-pickups-and-electronics-and-wiring/lug-maps-for-lever-switches/','technical_instruction','REVIEWED','Existing conventional overlap/pole maps retained; not an exact manufacturer mechanical drawing'),
('future_electricherald','future_templates','https://www.electricherald.com/guitar-templates/','deferred_reference','DEFERRED','Recorded only; no body/cavity work'),
('future_genone','future_templates','https://genone-luthier-supply.com/collections/free-plans','deferred_reference','DEFERRED','Recorded only; no model reuse or body/cavity work'),
('cts450g','potentiometer','https://www.ctscorp.com/Files/DataSheets/Potentiometers/Potentiometer-450G-datasheet.pdf','manufacturer','REVIEWED','Rev B; existing 23.8 mm diameter / 11.3 mm depth facts retained for exact CTS variant'),
('bourns183','potentiometer','https://www.bourns.com/docs/Product-Datasheets/PDB183-GTR.pdf','manufacturer','REVIEWED','17 mm housing, split/plain shafts, DPDT; exact suffix/actuator map remains important'),
('alpha_pots','potentiometer','https://www.taiwanalpha.com/downloads?id=99&target=products','manufacturer','SEARCH_INDEX_ONLY_TIMEOUT','RV16 family photographs/drawings found; no new dimensions promoted'),
('sd_jb','pickup','https://www.seymourduncan.com/single-product/jb-model','manufacturer','REVIEWED','Traditional two-bobbin screw/slug visual reference; generic reference is not SH-4 CAD'),
('dimarzio_dp100','pickup','https://www.dimarzio.com/pickups/high-power/super-distortion','manufacturer','REVIEWED','Hex-pole visual family distinct from conventional screw/slug'),
('emg81','pickup','https://www.emgpickups.com/81.html','manufacturer','REVIEWED','Sealed active housing; hidden coil construction not inferred'),
('fender_texas','pickup','https://www.fender.com/products/custom-shop-texas-special-strat-pickup-set','manufacturer','SEARCH_INDEX_ONLY_403','Exact prior Texas Special product identity retained; no new mechanical geometry promoted'),
('fishman_modern','pickup','https://fishman.com/doc/fluence-modern-humbuckers-install-guide/','manufacturer','REVIEWED','Installation guide entry; active multivoice model deferred'),
('bareknuckle','pickup','https://www.bareknucklepickups.co.uk/support','manufacturer','REVIEWED','Separate dimensions/wiring support; specific products deferred'),
('lollar','pickup','https://www.lollarguitars.com/lollar-pickup-wiring-diagrams','manufacturer','REVIEWED','Installation/wiring library; specific models deferred'),
('fralin','pickup','https://www.fralinpickups.com/2021/10/27/demystifying-humbucker-color-codes/','manufacturer','INACCESSIBLE_403','No new conductor mapping claimed'),
('railhammer','pickup','https://railhammer.com/pickups/','manufacturer','INACCESSIBLE','No dimensions promoted'),
('lace_dimensions','pickup','https://lacemusic.com/pages/pickup-dimensions','manufacturer','INACCESSIBLE','Alternative manufacturer wiring page identifies product pages as dimension source'),
('lace_wiring','pickup','https://lacemusic.com/pages/wiring-diagrams','manufacturer','REVIEWED','Wiring library found; individual product geometry deferred'),
('tvjones','pickup','https://tvjones.com/pages/dimensions','manufacturer','INACCESSIBLE','Filtertron generic target does not claim TV Jones dimensions'),
('gibson','pickup','https://www.gibson.com/en-US/Collection/pickups','manufacturer','INACCESSIBLE','Generic P90/PAF-style targets do not claim Gibson CAD'),
('electroswitch_selectors','switch','https://www.electro-nc.com/open-frame-selector-guide','manufacturer','REVIEWED_SEARCH','CRL/Oak families and independent pole counts; no new lug sequence inferred'),
('switchcraft11','jack','https://www.switchcraft.com/assets/1/24/11_cd.pdf','manufacturer','REVIEWED','Rev F; TS contacts, phenolic washers and spring/frame construction; proprietary drawing is not redistributed')]
rows=[]
for key,category,url,kind,status,note in entries:
 rows.append({'id':key,'component_category':category,'manufacturer':key.split('_')[0] if kind=='manufacturer' else None,'product_name':key,'part_number':{'cts450g':'450G','bourns183':'PDB183-GTR','sd_jb':'SH-4','dimarzio_dp100':'DP100','emg81':'81','switchcraft11':'11'}.get(key),'source_url':url,'source_type':kind,'reviewed_date':'2026-12-01','access_status':status,'photograph_reference':url if kind in ('photograph_index','photograph_reference','manufacturer') else None,'mechanical_drawing_reference':url if key in ('cts450g','bourns183','alpha_pots','switchcraft11') else None,'electrical_diagram_reference':url if category in ('switch','pickup','potentiometer') else None,'verified_dimensions':{},'verified_terminal_assignments':{},'known_visual_construction':note,'missing_information':['No photo-derived dimensions','Exact model-specific geometry/terminal coordinates require independent evidence'],'verification_status':'REFERENCE_ONLY; NOT A WHOLE-COMPONENT ACCURACY CLAIM','license_and_attribution':'Link-only research; no third-party image or CAD redistribution. Commons licensing is file-specific.'})
# Existing manufacturer facts remain separate, with their own original per-property sources.
from diyilc.model import catalog
products=[]
for d in catalog().values():
 if d.manufacturer_product:products.append({'definition_id':d.definition_id,'manufacturer':d.engineering.manufacturer_id,'part_number':d.engineering.part_number,'mechanical_evidence':{k:p.model_dump() for k,p in d.engineering.properties.items() if k.endswith('_mm') or k=='dimensions_mm'},'electrical_evidence':{k:p.model_dump() for k,p in d.engineering.properties.items() if k in ('terminal_roles','conductor_mapping','coil_terminals','contact_matrix')},'sources':{k:s.model_dump() for k,s in d.engineering.sources.items()}})
names={'cts450g':'CTS','bourns183':'Bourns','alpha_pots':'Alpha','sd_jb':'Seymour Duncan','dimarzio_dp100':'DiMarzio','emg81':'EMG','fender_texas':'Fender','fishman_modern':'Fishman','bareknuckle':'Bare Knuckle','lollar':'Lollar','fralin':'Fralin','railhammer':'Railhammer','lace_dimensions':'Lace','lace_wiring':'Lace','tvjones':'TV Jones','gibson':'Gibson','electroswitch_selectors':'Electroswitch / CRL / Oak Grigsby','switchcraft11':'Switchcraft','vishay_color':'Vishay'}
for row in rows:
 # A category page or product photograph is not an electrical diagram.
 row['electrical_diagram_reference']=row['source_url'] if row['id'] in ('jlc_symbols','stewmac_lugs','fishman_modern','bareknuckle','lollar','lace_wiring','cts450g','bourns183','switchcraft11') and row['access_status'].startswith('REVIEWED') else None
 if not row['access_status'].startswith('REVIEWED'):
  row['photograph_reference']=None;row['mechanical_drawing_reference']=None
 if row['id'] in names:row['manufacturer']=names[row['id']]
 for d in catalog().values():
  if not d.manufacturer_product:continue
  source_ids={key for key,source in d.engineering.sources.items() if source.url==row['source_url']}
  if not source_ids:continue
  dimensions={name:prop.model_dump() for name,prop in d.engineering.properties.items() if prop.status.startswith('VERIFIED_') and source_ids.intersection(prop.sources) and (name.endswith('_mm') or name=='dimensions_mm')}
  terminals={name:prop.model_dump() for name,prop in d.engineering.properties.items() if prop.status.startswith('VERIFIED_') and source_ids.intersection(prop.sources) and name in ('terminal_roles','coil_terminals','conductor_mapping','contact_matrix')}
  if dimensions:row['verified_dimensions'][d.definition_id]=dimensions
  if terminals:row['verified_terminal_assignments'][d.definition_id]=terminals
(root/'docs/research/component_sources.json').write_text(json.dumps({'sources':rows,'existing_product_evidence':products,'asset_rights_policy':'All production geometry is original. Reference images/CAD are not bundled without permission.'},indent=2)+'\n',encoding='utf-8')
print(str(len(rows))+' research records, '+str(len(products))+' separate existing manufacturer evidence records')
