"""Read-only native Qt curve visualization."""
from datetime import datetime, timezone
from math import floor, ceil
from PySide6.QtCore import Qt, QPointF, QTimer, Signal
from PySide6.QtGui import QPainter, QPen, QColor
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QGroupBox, QToolTip, QSizePolicy, QDialog, QSpinBox, QGridLayout

from .curves import HeatingCurve

class CurvePlot(QWidget):
    moved = Signal(int, int, int)
    def __init__(self):
        super().__init__()
        self.setMinimumSize(300, 240)
        self.curve = None
        self.bounds = (0, 60)
        self.hits = []
        self.draft = None
        self.drag = None
        self.edit_hits = []
        self.setMouseTracking(True)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.outdoor = self.supply = self.target = None
        self.fi = False

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.draft is not None:
            for i, point in enumerate(self.edit_hits):
                if (point-event.position()).manhattanLength() <= 14:
                    self.drag = i
                    return

    def mouseReleaseEvent(self, event):
        self.drag = None

    def mouseMoveEvent(self, event):
        if self.drag is not None and self.draft is not None:
            left, top, w, h, xmin, xmax, lo, hi = self.geometry_scale
            x = round(xmin+(event.position().x()-left)*(xmax-xmin)/w)
            y = round(hi-(event.position().y()-top)*(hi-lo)/h)
            self.moved.emit(self.drag,x,y)
            return
        for point, label in self.hits:
            if (point - event.position()).manhattanLength() <= 12:
                QToolTip.showText(event.globalPosition().toPoint(), label, self)
                return
        QToolTip.hideText()

    def trace_colors(self):
        dark = self.palette().window().color().lightness() < 128
        return ('#70dc9c','#ffbe72','#ff918a','#91c9ff') if dark else ('#176b37','#9a4c00','#b52d25','#165b9e')

    def paintEvent(self, event):
        self.hits = []
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        ink = self.palette().text().color()
        p.setPen(ink)
        if self.curve is None:
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "Ei käyrätietoa" if self.fi else "No curve data")
            return
        points = self.curve.active
        lo, hi = self.bounds
        xmin = min(-20, self.outdoor if self.outdoor is not None else -20)
        xmax = max(20, self.outdoor if self.outdoor is not None else 20)
        left, top, w, h = 45, 28, self.width()-65, self.height()-70
        self.geometry_scale = (left,top,w,h,xmin,xmax,lo,hi)
        def pos(x,y):
            return QPointF(left+(x-xmin)*w/(xmax-xmin), top+(hi-y)*h/(hi-lo))
        for y in range(int(lo), int(hi)+1, 10):
            a,c = pos(xmin,y),pos(xmax,y)
            p.setPen(QPen(ink, 1, Qt.PenStyle.DotLine))
            p.drawLine(a,c)
            p.setPen(ink)
            p.drawText(QPointF(5,a.y()+4),str(y))
        for x in (-20,-10,0,10,20):
            a,c = pos(x,lo),pos(x,hi)
            p.setPen(QPen(ink,1,Qt.PenStyle.DotLine))
            p.drawLine(a,c)
            p.setPen(ink)
            p.drawText(QPointF(a.x()-10,a.y()+17),str(x))
        p.drawText(5,16,"Menovesi °C" if self.fi else "Supply °C")
        p.drawText(left,self.height()-5,"Ulkolämpötila °C" if self.fi else "Outdoor °C")
        original_color,draft_color,supply_color,target_color = self.trace_colors()
        p.setPen(QPen(QColor(original_color),2))
        for a,c in zip(points,points[1:]):
            p.drawLine(pos(*a),pos(*c))
        for x,y in points:
            p.drawEllipse(pos(x,y),4,4)
            self.hits.append((pos(x,y), f'{x} °C → {y} °C'))
        self.edit_hits = []
        if self.draft is not None:
            p.setPen(QPen(QColor(draft_color),2,Qt.PenStyle.DashLine))
            for a,c in zip(self.draft.active,self.draft.active[1:]):
                p.drawLine(pos(*a),pos(*c))
            for x,y in self.draft.active:
                point = pos(x,y)
                self.edit_hits.append(point)
                p.drawEllipse(point,6,6)
        if self.outdoor is not None:
            p.setPen(QPen(ink,1,Qt.PenStyle.DashLine))
            p.drawLine(pos(self.outdoor,lo),pos(self.outdoor,hi))
            for value,color in ((self.supply,supply_color),(self.target,target_color)):
                if value is not None:
                    p.setPen(QPen(QColor(color),3))
                    p.drawEllipse(pos(self.outdoor,value),5,5)
                    self.hits.append((pos(self.outdoor,value), f'{value:.1f} °C'))

class CurveEditor(QDialog):
    """Local draft only; no transport or write operations."""
    def __init__(self, curve, outdoor, fi, parent=None, *, writable=False, experimental=False):
        super().__init__(parent)
        self.original, self.fi = curve, fi
        self.writable = writable
        self.experimental = experimental
        self.setWindowTitle("Säätökäyrän luonnos" if fi else "Heating curve draft")
        self.resize(650, 550)
        layout = QVBoxLayout(self)
        self.plot = CurvePlot()
        self.plot.fi, self.plot.curve, self.plot.outdoor = fi, curve, outdoor
        self.plot.bounds = (0, max(80, 10*ceil(max(y for x,y in curve.active)/10)))
        layout.addWidget(self.plot,1)
        grid = QGridLayout()
        layout.addLayout(grid)
        self.fields = []
        for col, label in enumerate(("Piste", "Ulkolämpötila (°C)", "Menovesi (°C)") if fi else ("Point", "Outdoor (°C)", "Supply (°C)")):
            grid.addWidget(QLabel(label),0,col)
        for i,(x,y) in enumerate(curve.active):
            a,b = QSpinBox(),QSpinBox()
            a.setRange(-20,20)
            b.setRange(min(5,y),max(120,y))
            a.setValue(x)
            b.setValue(y)
            a.setEnabled(curve.mode == 0 and i not in (0,len(curve.active)-1))
            grid.addWidget(QLabel(str(i+1)),i+1,0)
            grid.addWidget(a,i+1,1)
            grid.addWidget(b,i+1,2)
            self.fields.append((a,b))
            a.valueChanged.connect(self.refresh)
            b.valueChanged.connect(self.refresh)
        self.info = QLabel()
        self.info.setWordWrap(True)
        layout.addWidget(self.info)
        reset = QPushButton("Palauta alkuperäinen" if fi else "Reset draft")
        reset.clicked.connect(self.reset)
        layout.addWidget(reset)
        self.apply_button = QPushButton("Hyväksy luonnos" if fi else "Accept draft")
        self.apply_button.clicked.connect(self.accept)
        self.apply_button.setVisible(writable)
        layout.addWidget(self.apply_button)
        close = QPushButton("Sulje luonnos" if fi else "Close draft")
        close.clicked.connect(self.reject)
        layout.addWidget(close)
        self.plot.moved.connect(self.move_point)
        self.refresh()

    def reset(self):
        for (a,b),(x,y) in zip(self.fields,self.original.active):
            a.setValue(x)
            b.setValue(y)

    def move_point(self,i,x,y):
        a,b = self.fields[i]
        if a.isEnabled():
            a.setValue(max(self.fields[i-1][0].value()+1,min(self.fields[i+1][0].value()-1,x)))
        b.setValue(max(5,min(120,y)))

    def points(self):
        return tuple((a.value(),b.value()) for a,b in self.fields)

    def refresh(self,*_):
        points = self.points()
        ordered = all(a[0]<b[0] for a,b in zip(points,points[1:]))
        descending = all(a[1]>=b[1] for a,b in zip(points,points[1:]))
        valid = ordered and all(5<=y<=120 for x,y in points)
        self.within_test_bounds = valid and descending and all(15<=y<=70 for x,y in points)
        self.plot.bounds = (0, max(80, 10*ceil(max(y for x,y in points+self.original.active)/10)))
        stored = list(self.original.stored)
        for i,point in zip((0,2,4) if self.original.mode==1 and len(stored)==5 else range(len(points)),points):
            stored[i] = point
        self.plot.draft = HeatingCurve(self.original.mode,tuple(stored),self.original.provisional)
        estimate = None
        if valid and self.plot.outdoor is not None:
            for (x,y),(z,w) in zip(points,points[1:]):
                if x<=self.plot.outdoor<=z:
                    estimate = y+(w-y)*(self.plot.outdoor-x)/(z-x)
                    break
        msg = "Luonnos – ei kirjoituksia. Vihreä: alkuperäinen; oranssi: luonnos." if self.fi else "Draft only – no writes. Green: original; orange: draft."
        if not ordered:
            msg += "\n" + ("Virhe: X-pisteiden on oltava kasvavassa järjestyksessä." if self.fi else "Error: X points must be strictly increasing.")
        if not all(5<=y<=120 for x,y in points):
            msg += "\n" + ("Virhe: menoveden asettelualue 5–120 °C." if self.fi else "Error: supply setting range 5–120 °C.")
        if not descending:
            msg += "\n" + ("Varoitus: käyrässä on nouseva osuus." if self.fi else "Warning: curve contains a rising segment.")
        if not self.experimental and (not self.within_test_bounds or self.original.provisional):
            msg += "\n" + ("Kirjoitusrajoitus: nykyisen validoidun kirjoitusalueen ulkopuolella (tunnistettu moderni käyrä, 15–70 °C, laskeva tai vaakasuora)." if self.fi else "Write restriction: outside current validated write envelope (recognized modern curve, 15–70 °C, non-increasing).")
        if estimate is not None:
            msg += (" Arvio: " if self.fi else " Estimate: ")+f"{estimate:.1f} °C"
        if self.experimental:
            msg += '\n' + ('Kokeellinen käyrä: tarkista LCD ja toiminta.' if self.fi else 'Experimental curve: check LCD and operation.')
        allowed = valid if self.experimental else not self.original.provisional and self.within_test_bounds
        self.apply_button.setEnabled(self.writable and allowed and points!=self.original.active)
        self.info.setText(msg)
        self.plot.update()

class CurvePage(QWidget):
    def __init__(self, help_callback, settings_callback=None):
        super().__init__()
        self.samples = {}
        self.connected = False
        self.fi = False
        layout = QVBoxLayout(self)
        row = QHBoxLayout()
        layout.addLayout(row, 1)
        self.panels = []
        for circuit in (1,2):
            group = QGroupBox(f"L{circuit}")
            box = QVBoxLayout(group)
            status, details, plot = QLabel(), QLabel(), CurvePlot()
            details.setWordWrap(True)
            box.addWidget(status)
            box.addWidget(plot, 1)
            box.addWidget(details)
            row.addWidget(group)
            self.panels.append((status,details,plot))
        self.note = QLabel()
        self.note.setWordWrap(True)
        self.legend = QLabel()
        self.legend.setWordWrap(True)
        layout.addWidget(self.legend)
        layout.addWidget(self.note)
        self.settings_button = QPushButton()
        self.settings_button.setEnabled(False)
        self.settings_button.setVisible(settings_callback is not None)
        if settings_callback is not None:
            self.settings_button.clicked.connect(settings_callback)
        layout.addWidget(self.settings_button)
        self.help = QPushButton()
        self.help.clicked.connect(lambda: help_callback(4))
        layout.addWidget(self.help, 0, Qt.AlignmentFlag.AlignRight)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(1000)
        self.translate("en")

    def translate(self, lang):
        self.fi = lang == "fi"
        self.settings_button.setText("Lue ja muokkaa lämmityskäyriä" if self.fi else "Read and edit heating curves")
        self.help.setText("Käsikirja" if self.fi else "Manual")
        self.refresh()

    def begin(self):
        self.samples.clear()
        self.connected = True
        self.refresh()

    def end(self):
        self.connected = False
        self.refresh()

    def update_sample(self,key,value,stamp):
        self.samples[key] = (value,stamp)
        self.refresh()

    def refresh(self):
        original,_,supply,target = self.panels[0][2].trace_colors()
        names = ('Säätökäyrä','Mitattu menovesi','Laskennallinen tavoite') if self.fi else ('Heating curve','Measured supply','Calculated target')
        legend = ' &nbsp; '.join(f'<span style="color:{color}">●</span> {name}' for color,name in zip((original,supply,target),names))
        if self.legend.text()!=legend:
            self.legend.setText(legend)
        if self.connected:
            self.note.setText("Valvonta käynnissä. Pysäytä valvonta ennen käyrien muokkaamista." if self.fi else "Monitoring active. Stop monitoring before editing curves.")
        else:
            self.note.setText("Voit lukea ja muokata käyriä ilman käytönvalvontaa. Valitse kohdelaite tai varmuuskopiosimulaattori." if self.fi else "Read and edit curves without starting monitoring. Select a target controller or backup simulator.")
        now = datetime.now(timezone.utc)
        def fresh(key):
            item = self.samples.get(key)
            return item[0] if self.connected and item and (now-datetime.fromisoformat(item[1])).total_seconds() <= 10 else None
        values = [0, 50]
        for key in (65, 66):
            curve = fresh(key)
            if curve is not None:
                values.extend(y for x,y in curve.active)
        values.extend(v for v in (fresh(20), fresh(26), fresh("l1_target")) if v is not None)
        bounds = (10*floor(min(values)/10), 10*ceil((max(values)+5)/10))
        for i,(status,details,plot) in enumerate(self.panels):
            plot.bounds = bounds
            curve = fresh(65+i)
            plot.fi = self.fi
            plot.curve = curve
            plot.outdoor = fresh(18)
            plot.supply = fresh(20 if i==0 else 26)
            plot.target = fresh("l1_target") if i==0 else None
            if curve is None:
                status.setText("Ei ajantasaista käyrää" if self.fi else "No current curve")
                details.clear()
            else:
                n = len(curve.active)
                status.setText((f"{n}-pistekäyrä" if self.fi else f"{n}-point curve") +
                    ((" · alustava, tarkista LCD" if self.fi else " · provisional, check LCD") if curve.provisional else ""))
                def fmt(value):
                    return "—" if value is None else f"{value:.1f} °C"
                names = ("Ulko", "Menovesi", "Tavoite", "Käyrän arvio") if self.fi else ("Outdoor", "Supply", "Target", "Curve estimate")
                estimate = None
                if plot.outdoor is not None:
                    for (a,y), (b,z) in zip(curve.active, curve.active[1:]):
                        if a <= plot.outdoor <= b:
                            estimate = y + (z-y)*(plot.outdoor-a)/(b-a)
                            break
                details.setText("  ·  ".join(f"{x} → {y} °C" for x,y in curve.active) + "\n" + "  ·  ".join(f"{name}: {fmt(value)}" for name,value in zip(names,(plot.outdoor,plot.supply,plot.target,estimate))))
            plot.update()
