"""Qt tube-stage acceptance with independent functional source/net annotations."""
from pathlib import Path
from PySide6.QtWidgets import QApplication
from diyilc.desktop import Window
from diyilc.net_tube_exercise import exercise

def test_cathode_resistor_tube_stage_actual_qt_trace_and_layout(tmp_path):
 app=QApplication.instance() or QApplication([]);window=Window();window.show();app.processEvents()
 try:
  result=exercise(window,Path(__file__).parent/'fixtures/net_tube',tmp_path/'tube')
  assert result['independent_oracle_match'] and result['high_voltage_warning_retained']
 finally:window.clean=window.project.model_dump_json();window.close();app.processEvents()

def test_overlapping_value_text_leaves_capacitor_wire_unresolved():
 import json
 from diyilc.visual_document import analyze
 from diyilc.visual_review import VisualCandidate
 from diyilc.net_trace import trace
 app=QApplication.instance() or QApplication([]);folder=Path(__file__).parent/'fixtures/net_tube'
 document=analyze((folder/'tube_stage.svg').read_bytes(),'.svg',0,{})
 seeds=[VisualCandidate(id=c['reference'],reference=c['reference'],kind=c['kind'],bounds=c['bounds'],pins=c['pins'],functions=c['functions'],state='CONFIRMED',evidence={'body_bounds':c['bounds']}) for c in json.loads((folder/'review.json').read_text())['components']]
 candidates,stats=trace(document,seeds,document['texts'],'overlap-negative',False,False)
 assert not any(set(c.endpoints)=={('C1','right'),('J2','tip')} for c in candidates if c.category=='path')
 assert all(c.state!='CONFIRMED' for c in candidates if c.category!='component')
