"""Слой эффектов поверх окна: декор в углах, сугробы на кнопках и частицы (снег, листья, лепестки...)."""
import math
import random
import time

from PySide6.QtCore import QPoint, QPointF, QRect, Qt, QTimer
from PySide6.QtGui import QColor, QCursor, QFont, QPainter, QPainterPath, QRadialGradient, QRegion
from PySide6.QtWidgets import QWidget
from shiboken6 import isValid

from . import theme as T
from .decor import DECOR, LEAF_COLORS, render_decor, shape_bat, shape_leaf, shape_petal
from .widgets import RailButton

import math as _m

SNOW = QColor(247, 250, 255)
SHADE = QColor(160, 184, 224, 210)

FX = {"none": "Выключено", "snow": "Снег", "leaves": "Листья", "petals": "Лепестки", "embers": "Искры",
      "bats": "Летучие мыши", "bubbles": "Пузыри", "matrix": "Матрица"}


def snow_cap_path(x0, x1, y, hmax, seed, taper=10.0, drop=1.5) -> QPainterPath:
    """Сугроб вдоль верхней кромки: от x0 до x1 по линии y, высота до hmax, к краям сходит на нет."""
    from PySide6.QtCore import QPointF as P
    taper = max(2.0, min(taper, (x1 - x0) / 2))
    n = max(3, int((x1 - x0) / 5))
    pts = []
    for i in range(n + 1):
        x = x0 + (x1 - x0) * i / n
        edge = _m.sin(min(1.0, (x - x0) / taper, (x1 - x) / taper) * _m.pi / 2)
        noise = 0.55 + 0.45 * (0.6 * _m.sin(x * 0.075 + seed) + 0.4 * _m.sin(x * 0.21 + seed * 2.3))
        pts.append(P(x, y - hmax * max(0.2, noise) * edge))
    path = QPainterPath()
    path.moveTo(x0, y + drop)
    path.lineTo(pts[0])
    for i in range(1, len(pts) - 1):
        path.quadTo(pts[i], P((pts[i].x() + pts[i + 1].x()) / 2, (pts[i].y() + pts[i + 1].y()) / 2))
    path.lineTo(pts[-1])
    path.lineTo(x1, y + drop)
    path.closeSubpath()
    return path


def draw_cap(qp, path):
    qp.save()
    qp.setPen(Qt.NoPen)
    qp.translate(0, 1.3)
    qp.setBrush(SHADE)
    qp.drawPath(path)
    qp.translate(0, -1.3)
    qp.setBrush(SNOW)
    qp.drawPath(path)
    qp.restore()


class _P:
    __slots__ = ("x", "y", "r", "vx", "vy", "ph", "sw", "rot", "vr", "ci", "ch", "ph2")


# параметры эффектов: (множитель количества, размер_мин, размер_макс, vy_мин, vy_макс, sway, вращение°/с)
SPEC = {"snow": (1.0, 1.1, 3.4, 40, 80, 14, 0), "leaves": (.45, 10, 18, 30, 58, 38, 100),
        "petals": (.55, 8, 13, 25, 48, 30, 120), "embers": (.6, 1.0, 2.8, -75, -30, 18, 0),
        "bats": (.07, 14, 26, 0, 0, 0, 0), "bubbles": (.35, 3, 9, -55, -22, 12, 0),
        "matrix": (.45, 11, 14, 60, 150, 0, 0)}


class FxOverlay(QWidget):
    WIND_R = 110.0

    def __init__(self, host, cfg, pages):
        super().__init__(host)
        self.cfg, self.pages = cfg, pages
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.style_ = {}
        self._p, self._targets, self._seeds, self._pix = [], [], {}, {}
        self._last = time.perf_counter()
        self._cur_prev = QPointF(-1000, -1000)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._rt = QTimer(self)
        self._rt.timeout.connect(self.refresh_targets)
        self._rt.start(1500)
        self.set_style({})

    # --- настройка -----------------------------------------------------------------
    def set_style(self, style):
        self.style_ = dict(style)
        self._pix.clear()
        self._p.clear()
        self.refresh_targets()
        fps = max(10, min(60, self.cfg.get("fps_ui")))
        self._timer.start(int(1000 / fps))
        self.update()

    def refresh_targets(self):
        host = self.parentWidget()
        if host is None:
            return
        out = []
        for w in host.findChildren(QWidget):
            n = w.objectName()
            if isinstance(w, RailButton):
                out.append((w, "rail", 5.0))
            elif n in ("Btn", "Primary"):
                out.append((w, "rect", 5.0))
            elif n in ("Card", "Preview"):
                out.append((w, "rect", 6.5))
            elif n == "UserPanel":
                out.append((w, "rect", 6.0))
        self._targets = out

    # --- сугробы --------------------------------------------------------------------
    def _paint_caps(self, qp):
        host = self.parentWidget()
        pages_top = self.pages.mapTo(host, QPoint(0, 0)).y() + 48
        for w, kind, hmax in self._targets:
            if not isValid(w) or not w.isVisible():
                continue
            vr = w.visibleRegion().boundingRect()
            if vr.isEmpty() or vr.top() > 0:
                continue
            seed = self._seeds.setdefault(w, random.uniform(0, 100))
            hm = hmax * (0.85 + 0.3 * ((seed * 7) % 1))
            tl = w.mapTo(host, QPoint(0, 0))
            if kind == "rail":
                path = snow_cap_path(tl.x() + 24, tl.x() + 48, tl.y() + w.height() / 2 - 24, hm, seed, 9, drop=3.0)
            else:
                if tl.y() - hm < (pages_top if self.pages.isAncestorOf(w) else 0):
                    continue
                path = snow_cap_path(tl.x() + 2, tl.x() + w.width() - 2, tl.y(), hm, seed, min(10, w.width() / 4))
            draw_cap(qp, path)

    # --- декор --------------------------------------------------------------------------
    def _paint_decor(self, qp):
        W, H = self.width(), self.height()
        for it in self.style_.get("decor", []):
            did = it.get("id")
            if did not in DECOR:
                continue
            kind = DECOR[did][1]
            size = max(40, int(150 * it.get("scale", 100) / 100))
            tint = it.get("color") or ""
            key = (did, size, tint, W if kind == "strip" else 0)
            pm = self._pix.get(key)
            if pm is None:
                pm = self._pix[key] = render_decor(did, size, tint or None, W if kind == "strip" else 0)
            qp.save()
            qp.setOpacity(max(0.0, min(1.0, it.get("opacity", 90) / 100)))
            c = it.get("corner", "tl")
            if kind == "strip" or c == "bottom":
                qp.drawPixmap(0, H - pm.height(), pm)
            else:
                qp.translate(W if "r" in c else 0, H if "b" in c else 0)
                qp.scale(-1 if "r" in c else 1, -1 if "b" in c else 1)
                qp.drawPixmap(0, 0, pm)
            qp.restore()

    # --- частицы --------------------------------------------------------------------------
    def _spawn(self, eff, anywhere):
        m, smin, smax, vmin, vmax, sway, vr = SPEC[eff]
        f = _P()
        f.r = random.uniform(smin, smax)
        f.x = random.uniform(0, max(1, self.width()))
        up = vmax < 0
        f.y = (random.uniform(0, self.height()) if anywhere else (self.height() + 10 if up else -10.0))
        f.vy = random.uniform(vmin, vmax) if eff != "bats" else 0.0
        f.vx = 0.0
        f.ph, f.ph2, f.sw = random.uniform(0, 6.28), random.uniform(0, 6.28), random.uniform(.6, 1.6)
        f.rot, f.vr = random.uniform(0, 360), random.uniform(-vr, vr)
        f.ci = random.randrange(5)
        f.ch = random.choice("01ABCDEF<>/$#")
        if eff == "bats":
            f.vx = random.choice((-1, 1)) * random.uniform(45, 95)
            f.y = random.uniform(30, max(60, self.height() * .6))
        return f

    @staticmethod
    def _rect(f):
        s = int(f.r * 1.9 + 6)
        return QRect(int(f.x) - s, int(f.y) - s, 2 * s, 2 * s)

    def _tick(self):
        now = time.perf_counter()
        dt = min(now - self._last, 0.1)
        self._last = now
        win = self.window()
        if not win.isVisible() or win.isMinimized():
            return
        if self.cfg.get("perf_pause_inactive") and not win.isActiveWindow():
            return
        eff = self.style_.get("fall", "none")
        if eff not in SPEC or not self.cfg.get("fx_particles"):
            if self._p:
                self._p.clear()
                self.update()
            return
        w, h = self.width(), self.height()
        target = int(w * h / 6000 * self.style_.get("fall_amount", 50) / 50 * SPEC[eff][0])
        while len(self._p) < target:
            self._p.append(self._spawn(eff, anywhere=True))
        del self._p[target:]
        curp = QPointF(self.mapFromGlobal(QCursor.pos()))
        cvx = (curp.x() - self._cur_prev.x()) / max(dt, 1e-3)
        cvy = (curp.y() - self._cur_prev.y()) / max(dt, 1e-3)
        if abs(self._cur_prev.x()) > 900:
            cvx = cvy = 0.0
        self._cur_prev = curp
        cvx, cvy = max(-2500, min(2500, cvx)), max(-2500, min(2500, cvy))
        R, sway, speed = self.WIND_R, SPEC[eff][5], T.SPEED
        dirty = QRegion()
        for f in self._p:
            old = self._rect(f)
            dx, dy = f.x - curp.x(), f.y - curp.y()
            d2 = dx * dx + dy * dy
            if d2 < R * R and eff != "matrix":
                d = math.sqrt(d2) + 0.001
                push = 1.0 - d / R
                f.vx += (dx / d * push * 520 + cvx * push * 1.6) * dt
                f.y += (dy / d * push * 260 + cvy * push * 0.9) * dt
            f.vx *= math.exp(-dt * (0.6 if eff == "bats" else 1.6))
            if eff == "bats":
                f.x += f.vx * dt * speed
                f.y += math.sin(now * 1.7 + f.ph) * 28 * dt
                f.rot = now * 14 * f.sw + f.ph2
                if f.x < -40 or f.x > w + 40:
                    f.x = w + 30 if f.vx < 0 else -30
                    f.y = random.uniform(30, max(60, h * .6))
            else:
                f.x += (f.vx + math.sin(now * f.sw + f.ph) * sway * (f.r / 3 if eff == "snow" else 1)) * dt * speed
                f.y += f.vy * dt * speed
                f.rot += f.vr * dt
                if f.y > h + 14 or f.y < -60:
                    f.y, f.x, f.vx = (h + 10 if f.vy < 0 else -10.0), random.uniform(0, w), 0.0
                if f.x < -14:
                    f.x = w + 14
                elif f.x > w + 14:
                    f.x = -14
            dirty += old.united(self._rect(f))
        self.update(dirty)

    # --- рисование ----------------------------------------------------------------------------
    def paintEvent(self, e):
        qp = QPainter(self)
        qp.setRenderHint(QPainter.Antialiasing)
        self._paint_decor(qp)
        if self.style_.get("caps"):
            self._paint_caps(qp)
        eff = self.style_.get("fall", "none")
        if eff not in SPEC:
            return
        clip = e.rect()
        qp.setPen(Qt.NoPen)
        now = time.perf_counter()
        acc = QColor(T.BRAND)
        font = None
        if eff == "matrix":
            font = QFont("Consolas")
            font.setPixelSize(12)
            qp.setFont(font)
        for f in self._p:
            if not clip.intersects(self._rect(f)):
                continue
            if eff == "snow":
                a = 0.4 + 0.5 * (f.r - 1.1) / 2.3
                if f.r > 2.2:
                    qp.setBrush(QColor(255, 255, 255, int(255 * a * 0.35)))
                    qp.drawEllipse(QPointF(f.x, f.y), f.r * 1.7, f.r * 1.7)
                qp.setBrush(QColor(255, 255, 255, int(255 * a)))
                qp.drawEllipse(QPointF(f.x, f.y), f.r, f.r)
            elif eff == "embers":
                fl = 0.55 + 0.45 * math.sin(now * 6 + f.ph)
                g = QRadialGradient(QPointF(f.x, f.y), f.r * 4)
                g.setColorAt(0, QColor(255, 190, 80, int(230 * fl)))
                g.setColorAt(1, QColor(255, 110, 20, 0))
                qp.setBrush(g)
                qp.drawEllipse(QPointF(f.x, f.y), f.r * 4, f.r * 4)
            elif eff == "bubbles":
                qp.setBrush(QColor(255, 255, 255, 40))
                qp.setPen(QColor(255, 255, 255, 120))
                qp.drawEllipse(QPointF(f.x, f.y), f.r, f.r)
                qp.setPen(Qt.NoPen)
                qp.setBrush(QColor(255, 255, 255, 170))
                qp.drawEllipse(QPointF(f.x - f.r * .35, f.y - f.r * .35), f.r * .22, f.r * .22)
            elif eff == "matrix":
                c = QColor(acc)
                c.setAlphaF(0.25 + 0.5 * ((f.y / max(1, self.height())) % 1))
                qp.setPen(c)
                qp.drawText(QPointF(f.x, f.y), f.ch)
                qp.setPen(Qt.NoPen)
            else:
                qp.save()
                qp.translate(f.x, f.y)
                if eff == "bats":
                    qp.rotate(math.sin(now * 2 + f.ph) * 10)
                    qp.scale(1, 0.55 + 0.45 * abs(math.sin(now * 9 * f.sw + f.ph2)))
                    shape_bat(qp, f.r * 2.2, QColor(8, 4, 14, 220) if T.DARK else QColor(40, 30, 60, 200))
                else:
                    qp.rotate(f.rot)
                    if eff == "leaves":
                        shape_leaf(qp, f.r * 1.6, None, LEAF_COLORS[f.ci])
                    else:
                        shape_petal(qp, f.r * 1.7, QColor(["#f9b4cf", "#f7a6c4", "#fbc8dc", "#ffd1e0", "#f48fb1"][f.ci]))
                qp.restore()
