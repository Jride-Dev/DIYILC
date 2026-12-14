"""Inspect source-linked RC groups without changing the project."""
from math import degrees
from cmath import phase
from .electrical import analyze
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor, QPen
from PySide6.QtWidgets import (QDialog, QComboBox, QTextBrowser, QVBoxLayout, QHBoxLayout,
                               QPushButton, QDoubleSpinBox, QLabel, QCheckBox)
from .compensation import inspect, impedance, positive, reflected_load, field, inspection_steps
from .schematic_ui import SchematicView

WARNING = ('Engineering review only. Tube amplifiers can retain lethal voltage after unplugging. '
           'Qualified verification required. No installation steps or power-up approval.')


def technical(project,g,hz):
    link = project.imported_schematic
    lines = [link.ir.source.filename+'  •  '+link.ir.source.format, *g.evidence]
    if all(map(positive,g.values)):
        lines.append('Series branch only  •  Z = R − j/(2πfC)')
        for f in sorted({100,1000,10000,hz}):
            try:
                z = impedance(*g.values,f)
            except ValueError as exc:
                lines.append(str(exc))
                continue
            lines.append(f'{f:g} Hz    {z.real:.5g} − j{abs(z.imag):.5g} Ω    |Z| {abs(z):.5g} Ω    {degrees(phase(z)):.2f}°')
    else:
        lines.append('Check both component values before calculating impedance.')
    lines.append('Total load, acoustic response and amplifier stability are unknown.')
    for ref,c in link.ir.components.items():
        if not g.location.startswith(ref+' ') or c.kind != 'output_transformer':
            continue
        ratio = field(c,'Turns ratio')
        load = field(c,'Load at frequency')
        lines.append('Ideal reflected load = (Np/Ns)² × Zload(f). Ratio must apply to the selected taps.')
        if g.location != ref+' secondary':
            continue
        try:
            a,b = map(float,ratio.split(':'))
            frequency,ohms = load.split('Hz')
            tap_ids = {s.strip() for s in field(c,'Ratio secondary pins').split(',')}
            graph = analyze(project)
            terminals = [(link.component_ids[ref],link.pin_maps[ref][s]) for s in tap_ids]
            if (len(terminals)==2 and positive(a) and positive(b) and float(frequency)==hz
                    and {graph.net_for(t) for t in terminals} == {graph.net_for(g.endpoints[i]) for i in (0,-1)}):
                z = reflected_load(a/b,complex(ohms.strip()))
                lines.append(f'Ideal reflection of supplied load alone at {hz:g} Hz = {z:.5g} Ω')
        except (KeyError,ValueError,OverflowError,ZeroDivisionError):
            pass
    for ref,cid in zip(g.refs,g.ids):
        c = link.ir.components[ref]
        part = project.components[cid]
        d = project.definition_for(part)
        pkg = d.physical_package
        lines.append(f'\n{ref}  •  original {c.value_text}  •  source position {c.position or "unknown"}')
        lines.extend(f'{k} = {v}' for k,v in c.properties.items() if v)
        if c.kind == 'resistor':
            lines.append('Tolerance • '+(field(c,'Tolerance') or 'unspecified'))
        else:
            lines.append('Technology • '+(field(c,'Technology') or 'unspecified'))
            lines.append('Polarity • '+(field(c,'Polarity') or ('polarized' if c.kind=='polarized_capacitor' else 'no explicit polarity')))
        lines.append(f'Package {pkg.id if pkg else d.name} • {pkg.verification if pkg else "unverified envelope"}')
        lines.append(f'Model dimensions {d.dimensions} mm  •  orientation {part.orientation}°')
        lines.append('Mounting • '+str((pkg.mechanical if pkg else {}).get('mounting','unknown')))
        for n,p in c.pins.items():
            t = link.pin_maps[ref][n]
            lines.append(f'Pin {n} ({p.function}) → {t} at {part.transform(d.terminals[t])} mm')
    return '\n'.join(lines)


def routes(project,g):
    lines = ['Inspection checklist • compare against the drawing before any construction review.']
    lines.extend('□ '+s.title+'   '+s.text for s in inspection_steps(project,g))
    lines.append('□ Verify tap identity, return isolation, physical support, creepage and thermal margins with a qualified engineer.')
    return '\n'.join(lines)


class NetworkReview(QDialog):
    def __init__(self,w):
        super().__init__(w)
        self.w = w
        self.setWindowTitle('Output networks • series RC review')
        self.setObjectName('rc.review')
        self.resize(1020,710)
        self.review = inspect(w.project)
        box = QVBoxLayout(self)
        heading = QLabel('Output networks     /     '+self.review.status)
        heading.setStyleSheet('color:#65e1ce; font-size:14pt; font-weight:bold')
        box.addWidget(heading)
        for q in self.review.questions:
            if w.build.selector.currentIndex():
                box.addWidget(QLabel(q,wordWrap=True,textFormat=Qt.TextFormat.PlainText))
        if not self.review.groups:
            box.addWidget(QLabel('No supported series pair established. This does not imply that a network is needed.'))
            self.resize(650,180)
            return
        self.choose = QComboBox()
        for g in self.review.groups:
            self.choose.addItem(' + '.join(g.refs)+'   /   '+g.location+'   /   '+g.purpose)
        box.addWidget(self.choose)
        self.summary = QLabel(wordWrap=True,textFormat=Qt.TextFormat.PlainText)
        box.addWidget(self.summary)
        body = QHBoxLayout()
        box.addLayout(body,1)
        self.body = body
        self.viewport = None
        self.diagram = SchematicView()
        # Never write diagram positions from an inspection window.
        self.diagram.sync(w.project)
        self.diagram.setInteractive(False)
        body.addWidget(self.diagram,1)
        right = QVBoxLayout()
        body.addLayout(right,1)
        options = QHBoxLayout()
        right.addLayout(options)
        self.expert = QCheckBox('Technical details')
        self.expert.setChecked(bool(w.build.selector.currentIndex()))
        options.addWidget(self.expert)
        self.frequency = QDoubleSpinBox()
        self.frequency.setRange(.01,10000000)
        self.frequency.setSuffix(' Hz')
        self.frequency.setValue(1000)
        options.addWidget(self.frequency)
        self.info = QTextBrowser()
        right.addWidget(self.info)
        self.step = QComboBox()
        self.step.addItem('Highlighted schematic')
        box.addWidget(self.step)
        self.step.currentIndexChanged.connect(self.step_changed)
        self.caption = QLabel(wordWrap=True,textFormat=Qt.TextFormat.PlainText)
        box.addWidget(self.caption)
        controls = QHBoxLayout()
        box.addLayout(controls)
        for name,which in [('Highlight group in 3D',None),('Inspect resistor',0),('Inspect capacitor',1)]:
            b = QPushButton(name)
            b.clicked.connect(lambda checked=False,i=which:self.show_part(i))
            controls.addWidget(b)
        warning = QLabel(WARNING,wordWrap=True)
        warning.setStyleSheet('color:#ffba76; padding:6px')
        box.addWidget(warning)
        self.choose.currentIndexChanged.connect(self.reset_steps)
        self.reset_steps()
        self.frequency.valueChanged.connect(self.update_view)
        self.expert.toggled.connect(self.update_view)
        self.update_view()
        QTimer.singleShot(0,self.update_view)

    def reset_steps(self):
        g = self.review.groups[self.choose.currentIndex()]
        self.steps = list(inspection_steps(self.w.project,g))
        self.step.blockSignals(True)
        self.step.clear()
        self.step.addItem('Highlighted schematic')
        for i,s in enumerate(self.steps,1):
            self.step.addItem(f'3D inspection {i}   /   '+s.title)
        self.step.blockSignals(False)
        self.step_changed(0)
        self.update_view()

    def step_changed(self,index):
        self.diagram.setVisible(index==0)
        self.caption.setVisible(index>0)
        if index:
            if not self.viewport:
                from .viewport import Viewport
                self.viewport = Viewport()
                self.body.insertWidget(0,self.viewport,1)
                self.viewport.sync(self.w.project,None)
            step = self.steps[index-1]
            self.caption.setText(step.text)
            self.viewport.show()
            self.viewport.highlight(step.owner)
            self.viewport.fit(reset=True)
        elif self.viewport:
            self.viewport.hide()
            QTimer.singleShot(0,self.update_view)

    def done(self,result):
        if getattr(self,'viewport',None):
            self.viewport.Finalize()
        super().done(result)

    def update_view(self):
        g = self.review.groups[self.choose.currentIndex()]
        tech = self.expert.isChecked()
        self.frequency.setVisible(tech)
        r,c = g.values
        values = f'{r:g} Ω  +  {c*1e9:g} nF' if all(map(positive,g.values)) else 'Values need review'
        if 'unresolved' in g.purpose.lower():
            explanation = 'These parts are connected in series. The drawing does not establish their exact purpose.'
        elif 'snubber' in g.purpose:
            explanation = 'The drawing identifies this pair as a way to damp ringing on the transformer input side.'
        elif 'Conjunctive' in g.purpose:
            explanation = 'The drawing identifies this pair as a filter that shapes the load seen by the output tubes.'
        else:
            explanation = 'This resistor and capacitor may change how the amplifier responds to its speaker load.'
        self.summary.setText(f'Proposal • {g.purpose}    |    {values}\n{explanation}')
        rect = None
        for node in self.diagram.nodes.values():
            active = node.cid in g.ids
            node.setPen(QPen(QColor('#65e1ce' if active else '#637280'),4 if active else 1))
            if active:
                rect = node.sceneBoundingRect() if rect is None else rect.united(node.sceneBoundingRect())
        if rect:
            self.diagram.fitInView(rect.adjusted(-45,-40,45,40),Qt.AspectRatioMode.KeepAspectRatio)
        text = '\n'.join(g.checks)
        if tech:
            text = technical(self.w.project,g,self.frequency.value())+'\n\n'+text+'\n\n'+routes(self.w.project,g)
        self.info.setPlainText(text)

    def show_part(self,index):
        g = self.review.groups[self.choose.currentIndex()]
        w = self.w
        self.accept()
        if index is not None:
            w.build.selector.setCurrentIndex(1)
        w.modes.setCurrentText('3D Layout')
        w.select(g.ids[index or 0])
        v = w.viewport
        if index is None:
            if not w.build.selector.currentIndex():
                w.build.parts_visible.setChecked(True)
            v.trace_wires = set(g.wires)
            v.trace_net = set(g.endpoints)
            v.highlight(g.ids[0],g.ids)
        v.fit()
