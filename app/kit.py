"""Конструктор страниц настроек: каждая строка привязана к хранилищу (конфиг или черновик) и сама обновляется."""
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (QComboBox, QFrame, QHBoxLayout, QLabel, QScrollArea, QSlider, QVBoxLayout, QWidget)

from . import theme as T
from .backdrop import draw_backdrop
from .decor import DECOR, render_decor
from .themes import THEMES
from .widgets import Button, Card, ColorButton, Segmented, Toggle


class Page(QWidget):
    def __init__(self, title, topic):
        super().__init__()
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)
        head = QWidget(); head.setObjectName("PageHeader"); head.setAttribute(Qt.WA_StyledBackground, True)
        head.setFixedHeight(48)
        h = QHBoxLayout(head); h.setContentsMargins(20, 0, 20, 0); h.setSpacing(12)
        t = QLabel(title); t.setObjectName("Title"); h.addWidget(t)
        sep = QFrame(); sep.setFixedSize(1, 24); sep.setObjectName("Divider"); h.addWidget(sep)
        tp = QLabel(topic); tp.setObjectName("Topic"); h.addWidget(tp); h.addStretch()
        self.head_extra = h
        v.addWidget(head)
        scroll = QScrollArea(); scroll.setWidgetResizable(True); scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.viewport().setAutoFillBackground(False)
        body = QWidget(); body.setObjectName("Page"); body.setAttribute(Qt.WA_StyledBackground, True)
        outer = QHBoxLayout(body); outer.setContentsMargins(28, 16, 28, 28)
        col = QWidget(); col.setMaximumWidth(760)
        self.col = QVBoxLayout(col); self.col.setContentsMargins(0, 0, 0, 0); self.col.setSpacing(8)
        outer.addWidget(col, 1); outer.addStretch(0)
        scroll.setWidget(body)
        v.addWidget(scroll, 1)

    def section(self, text):
        lbl = QLabel(("// " if T.ADVANCED else "") + text.upper()); lbl.setObjectName("Section")
        lbl.setContentsMargins(2, 12, 0, 8)
        self.col.addWidget(lbl)
        return lbl

    def add(self, w): self.col.addWidget(w)
    def card(self): c = Card(); self.col.addWidget(c); return c
    def finish(self): self.col.addStretch(1)


def _bind(store, key, apply):
    store.changed.connect(lambda k, a=apply: a() if k == key else None)


def r_toggle(card, store, key, title, desc=""):
    t = Toggle(bool(store.get(key)))
    t.toggled.connect(lambda v: store.set(key, v))
    def sync():
        if t.isChecked() != bool(store.get(key)):
            t.blockSignals(True); t.setChecked(bool(store.get(key))); t.blockSignals(False); t._on_toggled(t.isChecked())
    _bind(store, key, sync)
    card.add_row(title, desc, t)
    return t


def r_seg(card, store, key, options, title, desc=""):
    s = Segmented(options, store.get(key))
    s.changed.connect(lambda v: store.set(key, v))
    _bind(store, key, lambda: s.set_value(store.get(key)))
    card.add_row(title, desc, s)
    return s


def _slider(store, key, lo, hi, suffix, step=1):
    sl = QSlider(Qt.Horizontal); sl.setRange(lo, hi); sl.setPageStep(max(1, (hi - lo) // 10)); sl.setFixedWidth(150)
    sl.setValue(int(store.get(key)))
    val = QLabel(f"{sl.value()}{suffix}"); val.setFixedWidth(54); val.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
    sl.valueChanged.connect(lambda v: (val.setText(f"{v}{suffix}"), store.set(key, v)))
    def sync():
        if sl.value() != int(store.get(key)):
            sl.blockSignals(True); sl.setValue(int(store.get(key))); val.setText(f"{sl.value()}{suffix}"); sl.blockSignals(False)
    _bind(store, key, sync)
    box = QWidget(); bl = QHBoxLayout(box); bl.setContentsMargins(0, 0, 0, 0); bl.addWidget(sl); bl.addWidget(val)
    return box


def r_slider(card, store, key, lo, hi, title, desc="", suffix="%"):
    card.add_row(title, desc, _slider(store, key, lo, hi, suffix))


def r_color(card, store, key, title, desc, effective, empty="Из темы"):
    b = ColorButton(effective, empty)
    b.set_value(store.get(key))
    b.picked.connect(lambda c: store.set(key, c))
    reset = Button("Сбросить"); reset.clicked.connect(lambda: store.set(key, ""))
    _bind(store, key, lambda: b.set_value(store.get(key)))
    box = QWidget(); bl = QHBoxLayout(box); bl.setContentsMargins(0, 0, 0, 0); bl.setSpacing(6)
    bl.addWidget(b); bl.addWidget(reset)
    card.add_row(title, desc, box)
    return b


def combo(options, value, fn):
    c = QComboBox()
    for val, label in options:
        c.addItem(label, val)
    c.setCurrentIndex(max(0, c.findData(value)))
    c.setMinimumWidth(150)
    c.currentIndexChanged.connect(lambda _i: fn(c.currentData()))
    return c


def r_combo(card, store, key, options, title, desc=""):
    c = combo(options, store.get(key), lambda v: store.set(key, v))
    def sync():
        i = c.findData(store.get(key))
        if i >= 0 and i != c.currentIndex():
            c.blockSignals(True); c.setCurrentIndex(i); c.blockSignals(False)
    _bind(store, key, sync)
    card.add_row(title, desc, c)
    return c


def r_button(card, title, desc, text, fn, kind=None):
    b = Button(text, kind=kind); b.clicked.connect(fn)
    card.add_row(title, desc, b)
    return b


class StylePreview(QWidget):
    """Мини-макет окна: показывает черновик оформления до применения."""

    def __init__(self, draft, island_preview=True):
        super().__init__()
        self.draft, self._tiles, self._pix = draft, {}, {}
        self.setFixedHeight(210)
        self.setSizePolicy(self.sizePolicy().horizontalPolicy(), self.sizePolicy().verticalPolicy())
        draft.changed.connect(self._changed)

    def _changed(self, key):
        if key in ("patterns", "theme"):
            self._tiles.clear()
        self.update()

    def paintEvent(self, _e):
        st = self.draft.values
        pal = T.palette(st)
        qp = QPainter(self)
        qp.setRenderHint(QPainter.Antialiasing)
        R = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        clip = QPainterPath(); clip.addRoundedRect(R, 10, 10)
        qp.setClipPath(clip)
        draw_backdrop(qp, self.rect(), st, pal, self._tiles, 0, 0.55)
        a, rad = pal["panel_alpha"], min(10.0, pal["radius"] * .7)
        def col(c, al=1.0):
            q = QColor(c); q.setAlphaF(al); return q
        W, H = R.width(), R.height()
        qp.setPen(Qt.NoPen)
        qp.setBrush(col(pal["bg3"], a)); qp.drawRect(QRectF(1, 1, 34, H))
        qp.setBrush(col(pal["bg2"], a)); qp.drawRect(QRectF(35, 1, 92, H))
        for i in range(4):
            qp.setBrush(col(pal["accent"] if i == 0 else pal["bg2"], 1)); qp.drawRoundedRect(QRectF(7, 12 + i * 34, 22, 22), 11 - 5 * (i == 0), 11 - 5 * (i == 0))
        qp.setBrush(col(pal["muted"], .6)); qp.drawRoundedRect(QRectF(44, 14, 50, 7), 3, 3)
        for i in range(4):
            qp.setBrush(col(pal["active"] if i == 1 else pal["bg2"], 1 if i == 1 else 0))
            qp.drawRoundedRect(QRectF(42, 34 + i * 24, 76, 18), rad * .5, rad * .5)
            qp.setBrush(col(pal["head"] if i == 1 else pal["muted"], .8)); qp.drawRoundedRect(QRectF(50, 41 + i * 24, 30 + (i * 7) % 20, 5), 2.5, 2.5)
        x0 = 140.0
        qp.setBrush(col(pal["head"], .9)); qp.drawRoundedRect(QRectF(x0, 14, 90, 8), 4, 4)
        cw = (W - x0 - 18) / 2
        for k in range(2):
            r = QRectF(x0 + k * (cw + 8), 34, cw, 96)
            p = QPainterPath(); p.addRoundedRect(r, rad, rad)
            qp.fillPath(p, col(pal["bg2"], a))
            if pal["border"] > 0:
                qp.setPen(QPen(col(pal["divider"]), min(2, pal["border"]))); qp.setBrush(Qt.NoBrush); qp.drawPath(p); qp.setPen(Qt.NoPen)
            for j in range(3):
                qp.setBrush(col(pal["head"], .85)); qp.drawRoundedRect(QRectF(r.left() + 10, r.top() + 12 + j * 26, cw * .5, 6), 3, 3)
                qp.setBrush(col(pal["muted"], .7)); qp.drawRoundedRect(QRectF(r.left() + 10, r.top() + 22 + j * 26, cw * .35, 4), 2, 2)
                if k == 0:
                    qp.setBrush(col(pal["good"] if j != 1 else pal["muted"], 1)); qp.drawRoundedRect(QRectF(r.right() - 34, r.top() + 10 + j * 26, 24, 13), 6.5, 6.5)
                    qp.setBrush(QColor("white")); qp.drawEllipse(QPointF(r.right() - 16 if j != 1 else r.right() - 28, r.top() + 16.5 + j * 26), 4.6, 4.6)
            if pal["advanced"]:
                qp.setPen(QPen(col(pal["accent"], .9), 1.3))
                for xx, yy, sx, sy in ((r.left() + 3, r.top() + 3, 1, 1), (r.right() - 3, r.bottom() - 3, -1, -1)):
                    qp.drawLine(QPointF(xx, yy), QPointF(xx + sx * 7, yy)); qp.drawLine(QPointF(xx, yy), QPointF(xx, yy + sy * 7))
                qp.setPen(Qt.NoPen)
        qp.setBrush(col(pal["accent"])); qp.drawRoundedRect(QRectF(x0, 140, 70, 22), rad * .6, rad * .6)
        qp.setBrush(col(pal["onacc"], .9)); qp.drawRoundedRect(QRectF(x0 + 14, 148, 42, 6), 3, 3)
        # мини-островок
        pill = QRectF(W - 170, H - 46, 150, 26)
        qp.setBrush(QColor(17, 18, 20, 240)); qp.drawRoundedRect(pill, 13, 13)
        qp.setBrush(col(pal["accent"])); qp.drawRoundedRect(QRectF(pill.left() + 6, pill.top() + 5, 16, 16), 5, 5)
        for i in range(14):
            h = 4 + (i * 7 % 11)
            qp.drawRoundedRect(QRectF(pill.left() + 32 + i * 8, pill.center().y() - h / 2, 4, h), 2, 2)
        # декор
        for it in st.get("decor", [])[:4]:
            did = it.get("id")
            if did not in DECOR:
                continue
            size = max(34, int(52 * it.get("scale", 100) / 100))
            key = (did, size, it.get("color") or "")
            pm = self._pix.get(key) or self._pix.setdefault(key, render_decor(did, size, it.get("color") or None, int(W) if DECOR[did][1] == "strip" else 0))
            qp.save(); qp.setOpacity(it.get("opacity", 90) / 100)
            c = it.get("corner", "tl")
            if DECOR[did][1] == "strip" or c == "bottom":
                qp.drawPixmap(0, int(H - pm.height()), pm)
            else:
                qp.translate(W if "r" in c else 0, H if "b" in c else 0); qp.scale(-1 if "r" in c else 1, -1 if "b" in c else 1)
                qp.drawPixmap(0, 0, pm)
            qp.restore()
        qp.setClipping(False)
        qp.setPen(QPen(col(pal["divider"]), 1)); qp.setBrush(Qt.NoBrush); qp.drawPath(clip)


class ThemeCard(QFrame):
    def __init__(self, tid, draft):
        super().__init__()
        self.tid, self.draft = tid, draft
        self.setFixedHeight(104)
        self.setCursor(Qt.PointingHandCursor)
        draft.changed.connect(lambda k: self.update() if k == "theme" else None)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.draft.select_theme(self.tid)

    def paintEvent(self, _e):
        th = THEMES[self.tid]
        qp = QPainter(self)
        qp.setRenderHint(QPainter.Antialiasing)
        R = QRectF(self.rect()).adjusted(1.5, 1.5, -1.5, -1.5)
        p = QPainterPath(); p.addRoundedRect(R, 10, 10)
        qp.setClipPath(p)
        from PySide6.QtGui import QLinearGradient
        g = QLinearGradient(R.topLeft(), R.bottomRight())
        gr = th["grad"] or [th["bg1"], th["bg2"]]
        for i, c in enumerate(gr):
            g.setColorAt(i / (len(gr) - 1), QColor(c))
        qp.fillRect(R, g)
        for i, c in enumerate((th["bg3"], th["bg2"], th["accent"], th["good"])):
            qp.setPen(Qt.NoPen); qp.setBrush(QColor(c)); qp.drawRoundedRect(QRectF(R.left() + 12 + i * 22, R.top() + 12, 18, 18), 5, 5)
        panel = QColor(th["bg2"]); panel.setAlpha(210)
        qp.setBrush(panel); qp.drawRect(QRectF(R.left(), R.bottom() - 40, R.width(), 40))
        f = qp.font(); f.setPixelSize(14); f.setBold(True); qp.setFont(f)
        qp.setPen(QColor(th["head"])); qp.drawText(QPointF(R.left() + 12, R.bottom() - 21), th["name"])
        f.setBold(False); f.setPixelSize(11); qp.setFont(f); qp.setPen(QColor(th["muted"]))
        qp.drawText(QPointF(R.left() + 12, R.bottom() - 7), th["desc"])
        qp.setClipping(False)
        sel = self.draft.get("theme") == self.tid
        qp.setBrush(Qt.NoBrush)
        qp.setPen(QPen(QColor(T.BRAND) if sel else QColor(T.DIVIDER), 3 if sel else 1))
        qp.drawPath(p)
