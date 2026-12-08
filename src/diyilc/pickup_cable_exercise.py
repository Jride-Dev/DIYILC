"""Reusable real Qt mouse/keyboard acceptance, also executed inside the frozen app."""
from pathlib import Path
from PySide6.QtCore import Qt,QPointF,QPoint,QTimer
from PySide6.QtWidgets import QApplication,QPushButton,QMenu,QScrollArea,QToolButton,QComboBox
from PySide6.QtTest import QTest
from .model import Project,Terminal,load
from .smoke_phase81 import library_click,motion
from .electrical import analyze
from .validation import pickup_topology

def button(w,name):
    QApplication.processEvents()
    result=next((b for b in w.findChildren(QPushButton,name) if not b.isHidden() and b.parentWidget().isVisible()),None);assert result is not None,(name,w.selection,list(w.project.cables),[(b.objectName(),b.isVisible(),b.isHidden()) for b in w.findChildren(QPushButton) if b.objectName().startswith('cable.move')])
    parent=result.parentWidget()
    while parent and not isinstance(parent,QScrollArea):parent=parent.parentWidget()
    if parent:parent.ensureWidgetVisible(result)
    QApplication.processEvents();QTest.mouseClick(result,Qt.MouseButton.LeftButton);QApplication.processEvents()

def screen(w,terminal,mode='2D'):
    point=w.project.endpoint(terminal)
    if mode=='2D':return w.canvas.viewport(),w.canvas.mapFromScene(QPointF(*point[:2]))
    renderer=w.viewport.renderer;renderer.SetWorldPoint(*point,1);renderer.WorldToDisplay();x,y,_=renderer.GetDisplayPoint();return w.viewport,QPoint(round(x),round(w.viewport.height()-1-y))

def click_terminal(w,terminal,mode='2D'):
    view,pos=screen(w,terminal,mode);motion(view,pos);QTest.mouseClick(view,Qt.MouseButton.LeftButton,pos=pos);QApplication.processEvents()

def create_from_context(w,pickup,mode='2D'):
    errors=[];attempts=[]
    def choose():
        try:
            menu=next((widget for widget in QApplication.topLevelWidgets() if isinstance(widget,QMenu) and widget.isVisible()),None)
            if menu is None and len(attempts)<100:
                attempts.append(1);QTimer.singleShot(10,choose);return
            assert isinstance(menu,QMenu),'Context menu did not become visible'
            action=next(a for a in menu.actions() if a.objectName()=='pickup.create_cable')
            QTest.mouseClick(menu,Qt.MouseButton.LeftButton,pos=menu.actionGeometry(action).center())
            if menu.isVisible():menu.close()
        except Exception as e:
            errors.append(str(e));menu=QApplication.activePopupWidget()
            if menu:menu.close()
    QTimer.singleShot(0,choose)
    if mode=='2D':view=w.canvas.viewport();pos=w.canvas.mapFromScene(QPointF(*pickup.position[:2]))
    else:
        view=w.viewport;point=pickup.transform((0,-6,5));r=w.viewport.renderer;r.SetWorldPoint(*point,1);r.WorldToDisplay();x,y,_=r.GetDisplayPoint();pos=QPoint(round(x),round(view.height()-1-y))
    QTest.mouseClick(view,Qt.MouseButton.RightButton,pos=pos);QApplication.processEvents();assert not errors,errors
    assert len(w.project.cables)==1
    return next(iter(w.project.cables.values()))

def place_demo(w):
    w.raise_();w.activateWindow();QApplication.processEvents()
    w.clean=w.project.model_dump_json();w.replace(Project(name='Pickup cable GUI demonstration'));w.modes.setCurrentText('2D Layout');QApplication.processEvents();w.canvas.resetTransform();w.canvas.scale(2.5,2.5);w.canvas.centerOn(35,15);QApplication.processEvents()
    parts=[]
    for key,x,y in [('production82.pickup.sh4_jb',-50,-40),('production82.potentiometer.bourns_pdb241_gtr02',60,-50),('production82.potentiometer.bourns_pdb241_gtr02',60,40),('production82.switch.oak51993',-50,70),('production82.jack.switchcraft11_style',140,30)]:
        library_click(w,key);pos=w.canvas.mapFromScene(QPointF(x,y));motion(w.canvas.viewport(),pos);QTest.mouseClick(w.canvas.viewport(),Qt.MouseButton.LeftButton,pos=pos);QApplication.processEvents();parts.append(w.project.components[w.selection])
    return parts

def route(w,key,target,mode='2D',bend=None):
    button(w,'cable.route.'+key)
    assert w.routing_conductor==(key,'destination')
    if bend:
        pos=w.canvas.mapFromScene(QPointF(*bend));motion(w.canvas.viewport(),pos);QTest.mouseClick(w.canvas.viewport(),Qt.MouseButton.LeftButton,pos=pos);QApplication.processEvents()
        assert w.route_controls
    click_terminal(w,target,mode)
    assert w.project.wires[key].destination==target,(w.project.wires[key],target)

def exercise(w,scheme='series',output=None):
    parts=place_demo(w);pickup,volume,tone,selector,jack=parts;cable=create_from_context(w,pickup)
    by={w.project.wires[key].source.terminal_id:key for key in cable.conductors.values()}
    assert len(by)==5 and all(w.project.wires[k].destination is None for k in by.values())
    assert len(analyze(w.project).nets)>0
    def t(part,pin):return Terminal(component_id=part.id,terminal_id=pin)
    hot=t(volume,'lug_1');ground=t(volume,'case_ground');link=t(selector,'pole_b_common')
    targets={'coil_a_start':hot,'coil_a_finish':link,'coil_b_start':ground,'coil_b_finish':link,'shield':ground}
    if scheme=='parallel':targets.update(coil_a_finish=ground,coil_b_finish=hot)
    if scheme=='split':
        # Selected Switchcraft contact table is independently manufacturer verified.
        key='production83.switch.switchcraft12010x';library_click(w,key);pos=w.canvas.mapFromScene(QPointF(140,100));motion(w.canvas.viewport(),pos);QTest.mouseClick(w.canvas.viewport(),Qt.MouseButton.LeftButton,pos=pos);QApplication.processEvents();split_switch=w.project.components[w.selection];w.select(cable.id)
        assert w.project.definition_for(split_switch).engineering.properties['contact_matrix'].status=='VERIFIED_MANUFACTURER'
        link=t(split_switch,'output');targets.update(coil_a_finish=link,coil_b_finish=link)
    route(w,by['coil_a_start'],targets['coil_a_start'],bend=(-10,-10))
    assert sum(w.project.wires[k].destination is not None for k in by.values())==1
    # Cancel a second route without changing any stored connection or identity.
    before=w.project.model_dump_json();button(w,'cable.route.'+by['coil_a_finish']);motion(w.canvas.viewport(),w.canvas.mapFromScene(QPointF(20,20)));QTest.keyClick(w,Qt.Key.Key_Escape);QApplication.processEvents();assert w.project.model_dump_json()==before
    for pin in ('coil_a_finish','coil_b_start','coil_b_finish','shield'):route(w,by[pin],targets[pin])
    topology=pickup_topology(w.project,pickup.id)['topology'];assert topology==('parallel' if scheme=='parallel' else 'series'),topology
    # Explicit switch/ground and output paths are ordinary GUI wires, not edited coil metadata.
    def wire(a,b):
        w.set_tool('wire');click_terminal(w,a);click_terminal(w,b);w.set_tool('select')
    if scheme=='split':
        wire(t(split_switch,'neck'),ground)
        assert pickup_topology(w.project,pickup.id)['topology']=='coil_b_bypassed'
    wire(t(volume,'wiper'),t(jack,'tip'));wire(ground,t(jack,'sleeve'))
    w.select(cable.id);QApplication.processEvents()
    target_index={'series':1,'split':2,'parallel':3}[scheme]
    for _ in range(target_index):
        combo=w.findChild(QComboBox,'cable.intent');QTest.keyClick(combo,Qt.Key.Key_Down);QApplication.processEvents()
    assert w.project.cables[cable.id].wiring_intent==scheme
    identities=dict(cable.conductors);nets=analyze(w.project).nets;w.select(cable.id);button(w,'cable.move_breakout')
    pos=w.canvas.mapFromScene(QPointF(20,0));motion(w.canvas.viewport(),pos);QTest.mouseClick(w.canvas.viewport(),Qt.MouseButton.LeftButton,pos=pos);QApplication.processEvents();assert analyze(w.project).nets==nets
    # Native press/move/release moves both pickup and pot after cabling.
    for part in (pickup,volume):
        current=w.project.components[part.id];old=current.position;offset=-6 if part.id==pickup.id else 0
        w.set_tool('select');a=w.canvas.mapFromScene(QPointF(old[0],old[1]+offset));b=a+QPoint(15,10);QTest.mousePress(w.canvas.viewport(),Qt.MouseButton.LeftButton,pos=a);QTest.mouseMove(w.canvas.viewport(),b,delay=5);QApplication.processEvents();QTest.mouseRelease(w.canvas.viewport(),Qt.MouseButton.LeftButton,pos=b);QApplication.processEvents()
        assert w.project.components[part.id].position!=old,'Component drag did not move '+part.name
    assert analyze(w.project).nets==nets and w.project.cables[cable.id].conductors==identities
    w.select(cable.id);w.project.name='SH-4 '+scheme+' / independent conductor routing'
    if output:
        path=Path(output);path.parent.mkdir(parents=True,exist_ok=True);w.path=path
        save_button=next(b for b in w.findChildren(QToolButton) if b.text()=='Save');QTest.mouseClick(save_button,Qt.MouseButton.LeftButton);QApplication.processEvents();assert load(path)==w.project
        from .capture import capture_window
        w.modes.setCurrentText('Split View');w.viewport.fit(reset=True);QApplication.processEvents();capture_window(w,path.with_suffix('.png'))
    return dict(scheme=scheme,cable_id=cable.id,source_assignments=True,partial_completion=True,independent_mouse_routes=True,cancel_preserved=True,topology=pickup_topology(w.project,pickup.id)['topology'],breakout_and_component_moves_preserve_nets=True,roundtrip=bool(output))

def exercise_3d(w,mode):
    pickup,pot,*_=place_demo(w)
    w.modes.setCurrentText('3D Layout');w.set_render_quality(mode);QApplication.processEvents();r=w.viewport.renderer;cam=r.GetActiveCamera();cam.SetPosition(60,-170,180);cam.SetFocalPoint(60,-40,5);cam.SetViewUp(0,0,1);cam.ParallelProjectionOn();cam.SetParallelScale(110);r.ResetCameraClippingRange();w.viewport.draw()
    c=create_from_context(w,pickup,'3D');key=c.conductor_wire_ids[0]
    route(w,key,Terminal(component_id=pot.id,terminal_id='wiper'),'3D')
    button(w,'cable.disconnect.'+key);assert w.project.wires[key].destination is None
    route(w,key,Terminal(component_id=pot.id,terminal_id='lug_1'),'3D')
    before=analyze(w.project).nets;button(w,'cable.move_breakout');pos=w.viewport.rect().center();motion(w.viewport,pos);QTest.mouseClick(w.viewport,Qt.MouseButton.LeftButton,pos=pos);QApplication.processEvents()
    assert w.routing_breakout is None and analyze(w.project).nets==before
    return dict(quality=mode,qt_3d_terminal_click=True,disconnect_reconnect=True,breakout_preserves_nets=True)

def open_with_gui(w,path):
    """Only the native filename chooser is substituted; Open action and real loader run."""
    from PySide6.QtWidgets import QFileDialog
    original=QFileDialog.getOpenFileName
    try:
        QFileDialog.getOpenFileName=lambda *args,**kwargs:(str(path),'DIYILC (*.diyilc)')
        open_button=next(b for b in w.findChildren(QToolButton) if b.text()=='Open');QTest.mouseClick(open_button,Qt.MouseButton.LeftButton);QApplication.processEvents()
    finally:QFileDialog.getOpenFileName=original
    assert w.project==load(Path(path));return w.project
