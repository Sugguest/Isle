"""Виджеты, которые рисуются из текущей темы (читают T.* в момент отрисовки)."""
from PySide6.QtCore import (QEasingCurve, QPointF, QPropertyAnimation, QRectF, Qt, QVariantAnimation, Property,
                            Signal)
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (QAbstractButton, QButtonGroup, QColorDialog, QFrame, QHBoxLayout, QLabel,
                               QPushButton, QVBoxLayout, QWidget)

from . import theme as T


def mixc(a, b, t) -> QColor:
    return QColor(T.mix(a, b, t))


class Toggle(QAbstractButton):
    def __init__(self, checked=False, parent=None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setChecked(checked)
        self.setFixedSize(40, 24)
        self.setCursor(Qt.PointingHandCursor)
        self._k = 1.0 if checked else 0.0
        self._anim = QPropertyAnimation(self, b"knob", self)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self.toggled.connect(self._on_toggled)

    def _on_toggled(self, on):
        self._anim.stop()
        self._anim.setDuration(max(1, int(150 / max(T.SPEED, 0.1))))
        self._anim.setStartValue(self._k)
        self._anim.setEndValue(1.0 if on else 0.0)
        self._anim.start()

    def getKnob(self): return self._k
    def setKnob(self, v): self._k = v; self.update()
    knob = Property(float, getKnob, setKnob)

    def paintEvent(self, _):
        qp = QPainter(self)
        qp.setRenderHint(QPainter.Antialiasing)
        off = mixc(T.BG3, T.MUTED, 0.55)
        track = mixc(off.name(), T.GREEN, self._k)
        qp.setPen(Qt.NoPen)
        qp.setBrush(track)
        qp.drawRoundedRect(QRectF(0, 0, 40, 24), 12, 12)
        cx = 12 + 16 * self._k
        qp.setBrush(QColor("white"))
        qp.drawEllipse(QPointF(cx, 12), 9, 9)
        qp.setPen(QPen(track, 1.8, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        if self._k > 0.5:
            qp.drawPolyline([QPointF(cx - 3.2, 12.2), QPointF(cx - 0.8, 14.4), QPointF(cx + 3.4, 9.6)])
        else:
            qp.drawLine(QPointF(cx - 2.8, 9.2), QPointF(cx + 2.8, 14.8))
            qp.drawLine(QPointF(cx - 2.8, 14.8), QPointF(cx + 2.8, 9.2))


class Segmented(QWidget):
    changed = Signal(str)

    def __init__(self, options, value, parent=None):
        super().__init__(parent)
        self.setObjectName("SegBox")
        self.setAttribute(Qt.WA_StyledBackground, True)
        h = QHBoxLayout(self)
        h.setContentsMargins(3, 3, 3, 3)
        h.setSpacing(2)
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        self._btns = {}
        for val, label in options:
            b = QPushButton(label)
            b.setObjectName("Seg")
            b.setCheckable(True)
            b.setChecked(val == value)
            b.setCursor(Qt.PointingHandCursor)
            self._group.addButton(b)
            self._btns[val] = b
            b.clicked.connect(lambda _=False, v=val: self.changed.emit(v))
            h.addWidget(b)

    def set_value(self, v):
        if v in self._btns:
            self._btns[v].setChecked(True)


def Button(text, primary=False, kind=None) -> QPushButton:
    b = QPushButton(text)
    b.setObjectName(kind or ("Primary" if primary else "Btn"))
    b.setCursor(Qt.PointingHandCursor)
    return b


class Card(QFrame):
    """Карточка: фон, рамка, свечение и «технические» уголки рисуются из темы."""

    def __init__(self):
        super().__init__()
        self.setObjectName("Card")
        self._lay = QVBoxLayout(self)
        self._lay.setContentsMargins(0, 0, 0, 0)
        self._lay.setSpacing(0)
        self._n = 0

    def paintEvent(self, _e):
        qp = QPainter(self)
        qp.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(.5, .5, -.5, -.5)
        rad = float(T.RADIUS)
        bg = QColor(T.BG2)
        bg.setAlphaF(T.PANEL_ALPHA)
        path = QPainterPath()
        path.addRoundedRect(r, rad, rad)
        qp.fillPath(path, bg)
        if T.GLOW > 0:
            g = QLinearGradient(0, 0, 0, 52)
            c = QColor(T.BRAND); c.setAlphaF(min(.3, T.GLOW * .28)); g.setColorAt(0, c)
            c.setAlpha(0); g.setColorAt(1, c)
            qp.save(); qp.setClipPath(path); qp.fillRect(QRectF(0, 0, r.width() + 1, 52), g); qp.restore()
        if T.BORDER > 0:
            qp.setPen(QPen(mixc(T.DIVIDER, T.BRAND, min(1.0, T.GLOW * 1.1)), T.BORDER))
            qp.setBrush(Qt.NoBrush)
            qp.drawPath(path)
        if T.ADVANCED:
            c = QColor(T.BRAND); c.setAlphaF(.9)
            qp.setPen(QPen(c, 1.5, Qt.SolidLine, Qt.SquareCap))
            L, m = 9, 3.5
            w, h = r.width(), r.height()
            for x, y, sx, sy in ((m, m, 1, 1), (w - m, m, -1, 1), (m, h - m, 1, -1), (w - m, h - m, -1, -1)):
                qp.drawLine(QPointF(x, y), QPointF(x + sx * L, y))
                qp.drawLine(QPointF(x, y), QPointF(x, y + sy * L))

    def add_row(self, title, desc, control, extra=None):
        if self._n:
            wrap = QWidget()
            wl = QHBoxLayout(wrap)
            wl.setContentsMargins(16, 0, 16, 0)
            line = QFrame(); line.setObjectName("Divider"); line.setFixedHeight(1)
            wl.addWidget(line)
            self._lay.addWidget(wrap)
        row = QWidget()
        h = QHBoxLayout(row)
        h.setContentsMargins(16, 12, 16, 12)
        h.setSpacing(16)
        left = QVBoxLayout()
        left.setSpacing(2)
        t = QLabel(title); t.setObjectName("RowTitle"); t.setWordWrap(True)
        left.addWidget(t)
        if desc:
            d = QLabel(desc); d.setObjectName("RowDesc"); d.setWordWrap(True)
            left.addWidget(d)
        h.addLayout(left, 1)
        if control is not None:
            h.addWidget(control, 0, Qt.AlignVCenter)
        self._lay.addWidget(row)
        self._n += 1
        return row

    def add_widget(self, w):
        if self._n:
            wrap = QWidget()
            wl = QHBoxLayout(wrap)
            wl.setContentsMargins(16, 0, 16, 0)
            line = QFrame(); line.setObjectName("Divider"); line.setFixedHeight(1)
            wl.addWidget(line)
            self._lay.addWidget(wrap)
        self._lay.addWidget(w)
        self._n += 1


class ColorButton(QPushButton):
    """Кнопка-образец цвета: клик открывает палитру. Пустое значение = «как в теме»."""
    picked = Signal(str)

    def __init__(self, effective_fn, empty="Из темы"):
        super().__init__()
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedSize(124, 30)
        self._value, self._eff, self._empty = "", effective_fn, empty
        self.clicked.connect(self._pick)

    def set_value(self, v):
        self._value = v or ""
        self.update()

    def _pick(self):
        start = QColor(self._value or self._eff())
        c = QColorDialog.getColor(start, self.window(), "Выбери цвет")
        if c.isValid():
            self.picked.emit(c.name())

    def paintEvent(self, _):
        qp = QPainter(self)
        qp.setRenderHint(QPainter.Antialiasing)
        qp.setPen(QPen(QColor(T.DIVIDER), 1))
        qp.setBrush(QColor(T.BG3))
        qp.drawRoundedRect(QRectF(.5, .5, self.width() - 1, self.height() - 1), 6, 6)
        qp.setPen(QPen(QColor(255, 255, 255, 60), 1))
        qp.setBrush(QColor(self._value or self._eff()))
        qp.drawRoundedRect(QRectF(6, 6, 30, 18), 4, 4)
        qp.setPen(QColor(T.HEAD if self._value else T.MUTED))
        qp.drawText(QRectF(42, 0, self.width() - 46, self.height()), Qt.AlignVCenter | Qt.AlignLeft,
                    self._value.upper() if self._value else self._empty)


class RailButton(QAbstractButton):
    """Круглая иконка слева, как «серверы» в Discord: при наведении становится квадратом."""

    def __init__(self, kind, tooltip, accent=None, selectable=True):
        super().__init__()
        self.kind, self.accent = kind, accent
        self.setCheckable(selectable)
        self.setFixedSize(72, 52)
        self.setToolTip(tooltip)
        self.setCursor(Qt.PointingHandCursor)
        self._hover = 0.0
        self._sel = 1.0 if self.isChecked() else 0.0
        self._anims = {}
        self.toggled.connect(lambda on: self._go("_sel", 1.0 if on else 0.0))

    def _go(self, name, target):
        old = self._anims.get(name)
        if old:
            old.stop()
        a = QVariantAnimation(self)
        a.setDuration(max(1, int(170 / max(T.SPEED, 0.1))))
        a.setStartValue(getattr(self, name))
        a.setEndValue(target)
        a.setEasingCurve(QEasingCurve.OutCubic)
        a.valueChanged.connect(lambda v, n=name: (setattr(self, n, float(v)), self.update()))
        self._anims[name] = a
        a.start()

    def enterEvent(self, e): self._go("_hover", 1.0)
    def leaveEvent(self, e): self._go("_hover", 0.0)

    def paintEvent(self, _):
        qp = QPainter(self)
        qp.setRenderHint(QPainter.Antialiasing)
        accent = QColor(self.accent or T.BRAND)
        t = max(self._hover, self._sel)
        cy = self.height() / 2
        qp.setPen(Qt.NoPen)
        qp.setBrush(QColor(T.HEAD))
        ih = 20 * self._hover + 20 * self._sel
        if ih > 1:
            qp.drawRoundedRect(QRectF(-4, cy - ih / 2, 8, ih), 4, 4)
        rad = 24 - 8 * t
        qp.setBrush(mixc(T.BG2, accent.name(), t))
        qp.drawRoundedRect(QRectF(12, cy - 24, 48, 48), rad, rad)
        on = QColor(T.ONACC)
        icol = mixc(accent.name() if self.kind == "plus" else T.TEXT, on.name(), t)
        c = QPointF(36, cy)
        qp.setBrush(Qt.NoBrush)
        if self.kind == "logo":
            qp.setPen(Qt.NoPen)
            qp.setBrush(icol)
            for i, h in enumerate([10, 20, 28, 16, 8]):
                qp.drawRoundedRect(QRectF(c.x() - 17 + i * 7.2, cy - h / 2, 4, h), 2, 2)
        elif self.kind == "plus":
            qp.setPen(QPen(icol, 2.6, Qt.SolidLine, Qt.RoundCap))
            qp.drawLine(QPointF(c.x() - 8, cy), QPointF(c.x() + 8, cy))
            qp.drawLine(QPointF(c.x(), cy - 8), QPointF(c.x(), cy + 8))
        elif self.kind == "bell":
            qp.setPen(QPen(icol, 2.2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p = QPainterPath()
            p.moveTo(c.x() - 8, cy + 5); p.lineTo(c.x() + 8, cy + 5)
            p.cubicTo(c.x() + 4, cy + 2, c.x() + 6, cy - 9, c.x(), cy - 9)
            p.cubicTo(c.x() - 6, cy - 9, c.x() - 4, cy + 2, c.x() - 8, cy + 5)
            qp.drawPath(p)
            qp.drawLine(QPointF(c.x() - 2.5, cy + 9), QPointF(c.x() + 2.5, cy + 9))
        elif self.kind == "gear":
            qp.setPen(QPen(icol, 2.4, Qt.SolidLine, Qt.RoundCap))
            qp.drawEllipse(c, 6.5, 6.5)
            qp.setPen(QPen(icol, 3.2, Qt.SolidLine, Qt.RoundCap))
            qp.translate(c)
            for _i in range(8):
                qp.drawLine(QPointF(0, -9.5), QPointF(0, -11.5))
                qp.rotate(45)
