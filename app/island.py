"""Островок: плавающая «таблетка» с обложкой, названием, источником, управлением и живой волной."""
import ctypes
import math
import time

import numpy as np
from PySide6.QtCore import QPoint, QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import (QColor, QFont, QFontMetrics, QGuiApplication, QImage, QLinearGradient, QPainter,
                           QPainterPath, QPen, QPixmap, QRadialGradient, QRegion, QTransform)
from PySide6.QtWidgets import QMenu, QWidget

from . import theme as T
from .audio import BANDS
from .constants import IS_WINDOWS
from .dock import _taskbar_info
from .effects import draw_cap, snow_cap_path
from .media import MediaState

PAD = 12.0
EWB = 372.0

BASE = {"isl_bg": "", "isl_bg_alpha": 97, "isl_border_mode": "subtle", "isl_glow": 0, "isl_radius": 28,
        "isl_cover": "rounded", "isl_wave": "bars", "isl_show_cover": True, "isl_show_artist": True,
        "isl_show_source": True, "isl_show_progress": True, "isl_show_times": True,
        "isl_show_title_collapsed": False, "isl_btn_prev": True, "isl_btn_next": True, "isl_btn_size": "m",
        "wave_color": "cover"}
PRESETS = {
    "classic": ("Классика", {}),
    "glass": ("Стекло", {"isl_bg": "#27325f", "isl_bg_alpha": 58, "isl_border_mode": "soft", "isl_glow": 20,
                         "isl_radius": 30, "isl_wave": "wave"}),
    "neon": ("Неон", {"isl_bg": "#07070f", "isl_bg_alpha": 96, "isl_border_mode": "accent", "isl_glow": 70,
                      "isl_radius": 24, "isl_cover": "square", "wave_color": "theme"}),
    "minimal": ("Минимал", {"isl_bg": "#101012", "isl_bg_alpha": 94, "isl_border_mode": "none", "isl_radius": 22,
                            "isl_cover": "circle", "isl_wave": "none", "isl_show_title_collapsed": True,
                            "isl_btn_size": "s", "isl_show_source": False, "isl_show_times": False}),
    "retro": ("Ретро", {"isl_bg": "#2a1a0e", "isl_bg_alpha": 98, "isl_border_mode": "accent", "isl_glow": 25,
                        "isl_radius": 12, "isl_cover": "square", "isl_wave": "dots", "wave_color": "custom"}),
    "vinyl": ("Винил", {"isl_bg": "#141416", "isl_bg_alpha": 97, "isl_glow": 10, "isl_radius": 30,
                        "isl_cover": "vinyl", "isl_wave": "line", "isl_show_title_collapsed": True}),
}


def preset_values(name):
    v = dict(BASE)
    v.update(PRESETS[name][1])
    if name == "retro":
        v["wave_custom"] = "#ffb347"
    v["isl_preset"] = name
    return v


def lerp(a, b, t): return a + (b - a) * t
def clamp(x, lo=0.0, hi=1.0): return max(lo, min(hi, x))
def fmt_time(s): s = int(max(0, s)); return f"{s // 60}:{s % 60:02d}"
def _mid(a, b): return QPointF((a.x() + b.x()) / 2, (a.y() + b.y()) / 2)


def lerp_rect(a, b, t):
    return QRectF(lerp(a.x(), b.x(), t), lerp(a.y(), b.y(), t), lerp(a.width(), b.width(), t), lerp(a.height(), b.height(), t))


def dominant_color(img: QImage) -> QColor:
    small = img.scaled(24, 24, Qt.IgnoreAspectRatio, Qt.SmoothTransformation).convertToFormat(QImage.Format_RGB32)
    r = g = b = w = 0.0
    for y in range(24):
        for x in range(24):
            c = QColor(small.pixel(x, y))
            _, s, v, _ = c.getHsv()
            k = (s / 255.0) ** 2 * (v / 255.0) + 0.001
            r += c.red() * k; g += c.green() * k; b += c.blue() * k; w += k
    avg = QColor(int(r / w), int(g / w), int(b / w))
    h, s, v, _ = avg.getHsv()
    if h < 0 or s < 35:
        return QColor("#dbdee1")
    return QColor.fromHsv(h, max(s, 150), max(v, 215))


def draw_wave(qp, rect, vals, style, color, alpha):
    n = len(vals)
    cy, maxh = rect.center().y(), rect.height()
    c = QColor(color)
    c.setAlphaF(alpha)
    if style == "wave":
        dx = rect.width() / (n - 1)
        top = [QPointF(rect.left() + i * dx, cy - max(1.2, v * maxh / 2)) for i, v in enumerate(vals)]
        bot = [QPointF(p.x(), 2 * cy - p.y()) for p in top]
        path = QPainterPath(top[0])
        for i in range(1, n - 1):
            path.quadTo(top[i], _mid(top[i], top[i + 1]))
        path.lineTo(top[-1]); path.lineTo(bot[-1])
        for i in range(n - 2, 0, -1):
            path.quadTo(bot[i], _mid(bot[i], bot[i - 1]))
        path.lineTo(bot[0]); path.closeSubpath()
        g = QLinearGradient(0, rect.top(), 0, rect.bottom())
        c2 = QColor(c); c2.setAlphaF(alpha * 0.55)
        g.setColorAt(0, c); g.setColorAt(0.5, c2); g.setColorAt(1, c)
        qp.setPen(Qt.NoPen); qp.setBrush(g); qp.drawPath(path)
    elif style == "line":
        dx = rect.width() / (n - 1)
        pts = [QPointF(rect.left() + i * dx, cy + (v * maxh / 2) * (-1 if i % 2 else 1)) for i, v in enumerate(vals)]
        path = QPainterPath(pts[0])
        for i in range(1, n - 1):
            path.quadTo(pts[i], _mid(pts[i], pts[i + 1]))
        path.lineTo(pts[-1])
        qp.setPen(QPen(c, 2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)); qp.setBrush(Qt.NoBrush); qp.drawPath(path)
    elif style == "dots":
        rows = 5 if maxh > 30 else 4
        pitch = rect.width() / n
        d = max(2.0, min(pitch * 0.62, maxh / rows * 0.72))
        qp.setPen(Qt.NoPen)
        dim = QColor(c); dim.setAlphaF(alpha * 0.18)
        for i, v in enumerate(vals):
            for k in range(rows):
                qp.setBrush(c if (k + 0.5) / rows <= v else dim)
                qp.drawRoundedRect(QRectF(rect.left() + i * pitch + (pitch - d) / 2,
                                          rect.bottom() - (k + 1) * (maxh / rows) + (maxh / rows - d) / 2, d, d), d / 3, d / 3)
    else:  # bars
        pitch = rect.width() / n
        bw = max(2.0, pitch * 0.58)
        qp.setPen(Qt.NoPen); qp.setBrush(c)
        for i, v in enumerate(vals):
            h = max(bw, v * maxh)
            qp.drawRoundedRect(QRectF(rect.left() + i * pitch + (pitch - bw) / 2, cy - h / 2, bw, h), bw / 2, bw / 2)


def _skip(qp, c, color, forward, k=1.0):
    d = 1 if forward else -1
    p = QPainterPath()
    p.moveTo(c.x() - d * 6 * k, c.y() - 7 * k); p.lineTo(c.x() + d * 4 * k, c.y()); p.lineTo(c.x() - d * 6 * k, c.y() + 7 * k)
    p.closeSubpath()
    qp.setPen(QPen(color, 2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)); qp.setBrush(color); qp.drawPath(p)
    qp.drawLine(QPointF(c.x() + d * 7.5 * k, c.y() - 7 * k), QPointF(c.x() + d * 7.5 * k, c.y() + 7 * k))


class IslandWidget(QWidget):
    open_requested = Signal()

    def __init__(self, cfg, media, audio, embedded=False, parent=None):
        super().__init__(parent)
        self.cfg, self.media, self.audio, self.embedded = cfg, media, audio, embedded
        self.state, self._last_ok = MediaState(), None
        self._stamp = time.perf_counter()
        self.cover, self._key = None, ""
        self.vis = 1.0 if embedded else 0.0
        self.p = 1.0 if embedded else 0.0
        self.lv = np.zeros(BANDS, np.float32)
        self._hover = self._pinned = self._dragging = False
        self._flash_until, self._spin = 0.0, 0.0
        self._hits, self._hit_key, self._press_key = {}, None, None
        self._press_pos = self._drag_off = None
        self._seek_frac = None
        self._pressed, self._pressed_t = None, 0.0
        self._opt_until, self._opt_playing = 0.0, False
        self._col_cur, self._col_tgt = QColor(T.BRAND), QColor(T.BRAND)
        self._last = time.perf_counter()
        self._dock, self._anchor_bottom, self._ch = None, False, 44.0
        self._autohide, self._band, self._warned = False, None, False
        self.dock_vis, self._tb_t, self._tb_target = 1.0, 0.0, 1.0
        self._scale = 1.0 if embedded else cfg.get("island_scale") / 100.0
        self.o = {}
        self._leave = QTimer(self)
        self._leave.setSingleShot(True)
        self._leave.setInterval(300)
        self._leave.timeout.connect(lambda: setattr(self, "_hover", False))
        self.setMouseTracking(True)
        if not embedded:
            self.setWindowFlags(Qt.FramelessWindowHint | Qt.Tool | Qt.WindowDoesNotAcceptFocus | Qt.NoDropShadowWindowHint
                                | (Qt.WindowStaysOnTopHint if cfg.get("always_on_top") else Qt.Widget))
            self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self._timer = QTimer(self)
        self._timer.setTimerType(Qt.PreciseTimer)
        self._timer.timeout.connect(self._tick)
        self._top_timer = QTimer(self)
        self._top_timer.timeout.connect(self._keep_on_top)
        self._top_timer.start(500)
        self._reload()
        media.state_changed.connect(self._on_state)
        cfg.changed.connect(self._on_cfg)

    # --- настройки и геометрия ---------------------------------------------------------------
    def _reload(self):
        keys = list(BASE) + ["isl_layout", "isl_anim", "isl_anim_ms", "isl_idle", "wave_custom", "wave_sensitivity",
                             "expand_on_hover", "expand_on_track", "fps_island", "src_badge"]
        self.o = {k: self.cfg.get(k) for k in set(keys)}
        self._timer.start(int(1000 / max(15, min(144, self.o["fps_island"]))))
        o = self.o
        cover, prog = o["isl_show_cover"], o["isl_show_progress"]
        bs = {"s": 32, "m": 40, "l": 48}[o["isl_btn_size"]]
        hdr = 56 if cover else 40
        y = 16 + hdr
        prog_y = y + 18 if prog else None
        after = prog_y + 10 if prog else y + 6
        cy = after + bs / 2 - 2
        eh = cy + bs / 2 + 14
        cw = 24 + (38 if cover else 0) + (130 if o["isl_show_title_collapsed"] else 0) + (150 if o["isl_wave"] != "none" else 0)
        self._g = dict(ew=EWB, eh=eh, cw=max(cw, 124.0), hdr=hdr, prog_y=prog_y, cy=cy, bs=bs)
        self._apply_size()

    def _apply_size(self):
        g, s = self._g, self._scale
        self._W = max(g["ew"], g["cw"])
        self.setFixedSize(round((self._W + 2 * PAD) * s), round((g["eh"] + 2 * PAD) * s))
        self._update_mask()

    def _on_cfg(self, key):
        if key == "island_scale" and not self.embedded:
            cx = self.x() + self.width() / 2
            self._scale = self.cfg.get("island_scale") / 100.0
            self._reload()
            self.move(round(cx - self.width() / 2), self.y())
            if self._dock:
                self._redock()
        elif key.startswith(("isl_", "wave_", "fps_", "expand_", "src_badge")):
            self._reload()
        elif key == "dock_to_taskbar" and not self.embedded and not self.cfg.get(key) and self._dock:
            self._undock()
            self._place_default()
        elif key == "always_on_top" and not self.embedded:
            vis, pos = self.isVisible(), self.pos()
            self.setWindowFlag(Qt.WindowStaysOnTopHint, bool(self.cfg.get("always_on_top")))
            if vis:
                self.show()
            self.move(pos)
        self.update()

    def _pill_rect(self):
        g, p = self._g, self.p
        w, h = lerp(g["cw"], g["ew"], p), lerp(self._ch, g["eh"], p)
        return QRectF((self._W - w) / 2, (g["eh"] - h) if self._anchor_bottom else 0, w, h)

    def _radius(self):
        return lerp(self._ch / 2, float(self.o["isl_radius"]), self.p)

    def _appear_xf(self):
        v, a = clamp(self.vis), self.o["isl_anim"]
        if self.embedded or a in ("none", "fade") or v >= 0.999:
            return QTransform()
        if a == "slide":
            return QTransform.fromTranslate(0, (-1 if not self._anchor_bottom else 1) * (1 - v) * 16)
        r = self._pill_rect()
        c = r.center()
        s = 0.82 + 0.18 * v
        return QTransform().translate(c.x(), c.y()).scale(s, s).translate(-c.x(), -c.y())

    def _update_mask(self):
        if self.embedded:
            return
        glow = self.o["isl_glow"] / 100.0 * 10 if self.o["isl_glow"] else 0
        ext = 1.5 + glow
        top = max(ext, 6.0 if T.STYLE.get("caps") else ext)
        r = self._pill_rect().adjusted(-ext, -top, ext, ext)
        path = QPainterPath()
        path.addRoundedRect(r, self._radius() + ext, self._radius() + ext)
        s = self._scale
        xf = self._appear_xf() * QTransform.fromTranslate(PAD, PAD) * QTransform.fromScale(s, s)
        self.setMask(QRegion(xf.map(path).toFillPolygon().toPolygon()))

    # --- позиция и док ---------------------------------------------------------------------------
    def _place_default(self):
        scr = QGuiApplication.primaryScreen().availableGeometry()
        self.move(scr.center().x() - self.width() // 2, scr.top() + 6 - round(PAD * self._scale))

    def place_anchor(self, anchor):
        """Быстрая расстановка: tl/tc/tr/bl/bc/br."""
        self._undock()
        scr = QGuiApplication.primaryScreen().availableGeometry()
        w, h = self.width(), self.height()
        x = {"l": scr.left() + 8, "c": scr.center().x() - w // 2, "r": scr.right() - w - 8}[anchor[1]]
        y = scr.top() + 6 if anchor[0] == "t" else scr.bottom() - h - 6
        self.move(x - round(PAD * self._scale) * (anchor[1] == "l") + round(PAD * self._scale) * (anchor[1] == "r"), y)
        self.cfg.set_many({"island_x": self.x(), "island_y": self.y(), "island_dock": ""})

    def _restore_pos(self):
        x, y = self.cfg.get("island_x"), self.cfg.get("island_y")
        if x is not None and y is not None:
            c = QPoint(int(x + self.width() / 2), int(y + self.height() / 2))
            scr = QGuiApplication.screenAt(c)
            if scr is not None:
                dock = self.cfg.get("island_dock")
                if dock and self.cfg.get("dock_to_taskbar"):
                    kind, band = self._taskbar_band(scr)
                    if kind == dock:
                        self._apply_dock(kind, band, int(x), scr)
                        return
                self._undock()
                self.move(int(x), int(y))
                return
        self._place_default()

    def reset_position(self):
        self._undock()
        self.cfg.set_many({"island_x": None, "island_y": None, "island_dock": ""})
        self._place_default()

    @staticmethod
    def _taskbar_band(scr):
        info = _taskbar_info(scr)
        if info:
            return info[0], info[1]
        g, a = scr.geometry(), scr.availableGeometry()
        from PySide6.QtCore import QRect
        if a.bottom() < g.bottom():
            return "bottom", QRect(g.left(), a.bottom() + 1, g.width(), g.bottom() - a.bottom())
        if a.top() > g.top():
            return "top", QRect(g.left(), g.top(), g.width(), a.top() - g.top())
        return None, None

    def _apply_dock(self, kind, band, x_left, scr):
        s = self._scale
        self._dock, self._anchor_bottom, self._band = kind, kind == "bottom", band
        info = _taskbar_info(scr)
        self._autohide = bool(info and info[2])
        self._ch = max(30.0, min(44.0, (band.height() - 8) / s))
        cy = band.center().y()
        eh = self._g["eh"]
        y = cy - (PAD + eh - self._ch / 2) * s if kind == "bottom" else cy - (PAD + self._ch / 2) * s
        g = scr.geometry()
        self.move(round(max(g.left(), min(x_left, g.right() - self.width()))), round(y))
        self._update_mask()
        self.update()

    def _undock(self):
        self._dock, self._anchor_bottom, self._ch = None, False, 44.0
        self._autohide, self._band, self.dock_vis, self._tb_target = False, None, 1.0, 1.0
        self._update_mask()

    def _redock(self):
        scr = QGuiApplication.screenAt(self.geometry().center())
        if scr is None or not self._dock:
            return
        kind, band = self._taskbar_band(scr)
        if kind == self._dock:
            self._apply_dock(kind, band, self.x(), scr)
        else:
            self._undock()

    def _drag_to(self, gp):
        if self.cfg.get("dock_to_taskbar"):
            scr = QGuiApplication.screenAt(gp)
            if scr is not None:
                kind, band = self._taskbar_band(scr)
                if kind:
                    dist = band.top() - gp.y() if kind == "bottom" else gp.y() - band.bottom()
                    if dist < (90 if self._dock == kind else 50):
                        self._apply_dock(kind, band, (gp - self._drag_off).x(), scr)
                        return
                if scr is not None and not self._warned:
                    g = scr.geometry()
                    if gp.y() > g.bottom() - 120 or gp.y() < g.top() + 120:
                        self._warned = True
                        import logging
                        logging.getLogger("isle.island").warning("прилипание: панель задач не найдена (%s)", _taskbar_info(scr))
        if self._dock:
            self._undock()
        self.move(gp - self._drag_off)

    def _update_dock_vis(self, now, dt):
        if not (self._dock and self._autohide):
            self.dock_vis = 1.0
            return
        if now - self._tb_t > 0.05:
            self._tb_t = now
            scr = QGuiApplication.screenAt(self.geometry().center()) or QGuiApplication.primaryScreen()
            res = _taskbar_info(scr)
            keep = self._hover or self._dragging or self.p > 0.02 or res is None
            self._tb_target = 1.0 if keep else clamp(res[3] * 1.25)
        self.dock_vis += (self._tb_target - self.dock_vis) * (1 - math.exp(-dt * 18))
        if abs(self._tb_target - self.dock_vis) < 0.01:
            self.dock_vis = self._tb_target

    def _keep_on_top(self):
        if IS_WINDOWS and self._dock and self.isVisible() and self.cfg.get("always_on_top"):
            try:
                ctypes.windll.user32.SetWindowPos(ctypes.c_void_p(int(self.winId())), ctypes.c_void_p(-1), 0, 0, 0, 0, 0x0013)
            except Exception:
                pass

    # --- события извне ------------------------------------------------------------------------------
    def _on_state(self, st: MediaState):
        now = time.perf_counter()
        if now < self._opt_until:                       # оптимистичное состояние кнопки живёт доли секунды
            st.playing = self._opt_playing
        if st.key != self._key:
            self._key = st.key
            self.cover = None
            self._col_tgt = QColor(T.BRAND)
            if st.title and self.o["expand_on_track"] and not self.embedded:
                self._flash_until = now + 3.2
        if st.cover:
            img = QImage.fromData(st.cover)
            if not img.isNull():
                side = min(img.width(), img.height())
                sq = img.copy((img.width() - side) // 2, (img.height() - side) // 2, side, side)
                self.cover = QPixmap.fromImage(sq)
                self._col_tgt = dominant_color(sq)
        if st.has_session:
            self._last_ok = st
        self.state, self._stamp = st, now
        self.update()

    def _view(self):
        st = self.state
        if not st.has_session and self.o["isl_idle"] == "last" and self._last_ok is not None:
            return self._last_ok, True
        return st, False

    def _should_show(self):
        if self.embedded:
            return True
        if not self.cfg.get("island_enabled"):
            return False
        if self.state.has_session:
            return True
        return self.o["isl_idle"] != "hide" and not (self.o["isl_idle"] == "last" and self._last_ok is None and False)

    # --- анимация ------------------------------------------------------------------------------------
    def _synthetic(self, t):
        i = np.arange(BANDS)
        v = (0.5 + 0.5 * np.sin(t * 5.0 + i * 0.9)) * (0.5 + 0.5 * np.sin(t * 2.3 - i * 0.37))
        v = v * (0.9 * np.exp(-i / 22.0) + 0.1)
        v[:6] += 0.45 * max(0.0, math.sin(t * 12.5)) ** 6
        return np.clip(v, 0, 1).astype(np.float32)

    def _tick(self):
        now = time.perf_counter()
        dt = min(now - self._last, 0.05)
        self._last = now
        o, dirty = self.o, False
        if not self.embedded:
            self._update_dock_vis(now, dt)
            tv = 1.0 if self._should_show() else 0.0
            if o["isl_anim"] == "none":
                self.vis = tv
            elif self.vis != tv:
                self.vis += (tv - self.vis) * (1 - math.exp(-dt * 3000.0 / max(60, o["isl_anim_ms"])))
                if abs(tv - self.vis) < 0.01:
                    self.vis = tv
                self._update_mask()
                dirty = True
            op = self.vis * self.dock_vis
            if op > 0.01 and not self.isVisible():
                self._restore_pos()
                self.show()
            if not self.isVisible():
                return
            if op <= 0.01:
                self.hide()
                return
            if abs(self.windowOpacity() - op) > 0.004:
                self.setWindowOpacity(op)
        layout = o["isl_layout"]
        want = (self.embedded or layout == "expanded" or (layout == "auto" and (
            self._pinned or now < self._flash_until or (self._hover and o["expand_on_hover"]))))
        if layout == "compact" and not self.embedded:
            want = False
        tgt = 1.0 if want else 0.0
        if self.p != tgt:
            self.p += (tgt - self.p) * (1 - math.exp(-dt * 16))
            if abs(tgt - self.p) < 0.002:
                self.p = tgt
            self._update_mask()
            dirty = True
        st, _dim = self._view()
        if not st.playing:
            target = np.zeros(BANDS, np.float32)
        elif self.audio.ok:
            if time.monotonic() - self.audio.stamp < 0.3:
                gain = (o["wave_sensitivity"] - 100) * 0.2
                target = np.clip((self.audio.db + 72.0 + gain) / 56.0 + self.audio.tilt, 0.0, 1.0)
            else:
                target = np.zeros(BANDS, np.float32)
        else:
            target = self._synthetic(now)
        up, down = 1 - math.exp(-dt * 28), 1 - math.exp(-dt * 9)
        self.lv += (target - self.lv) * np.where(target > self.lv, up, down)
        if st.playing or self.lv.max() > 0.004:
            dirty = True
        if o["isl_cover"] == "vinyl" and st.playing:
            self._spin = (self._spin + dt * 80) % 360
            dirty = True
        if self._pressed and now - self._pressed_t > 0.14:
            self._pressed = None
            dirty = True
        k = 1 - math.exp(-dt * 6)
        a, b = self._col_cur, self._col_tgt
        if abs(a.red() - b.red()) + abs(a.green() - b.green()) + abs(a.blue() - b.blue()) > 2:
            self._col_cur = QColor(round(a.red() + (b.red() - a.red()) * k), round(a.green() + (b.green() - a.green()) * k),
                                   round(a.blue() + (b.blue() - a.blue()) * k))
            dirty = True
        if dirty:
            self.update()

    # --- рисование -------------------------------------------------------------------------------------
    def _bars(self, n):
        half = (n + 1) // 2
        v = np.interp(np.linspace(0, BANDS * 0.78, half), np.arange(BANDS), self.lv)
        full = np.concatenate([v[::-1], v[1:]]) if n % 2 else np.concatenate([v[::-1], v])
        return np.clip(full ** 0.9, 0, 1)

    def _position(self, st):
        pos = st.position + ((time.perf_counter() - self._stamp) if st.playing else 0.0)
        return min(pos, st.duration) if st.duration > 0 else pos

    def _accent(self):
        m = self.o["wave_color"]
        if m == "custom":
            return QColor(self.o["wave_custom"])
        if m == "theme":
            return QColor(T.BRAND)
        return QColor(self._col_cur)

    def _paint_cover(self, qp, cr, p, light_bg):
        shape = self.o["isl_cover"]
        if cr.width() < 2:
            return
        path = QPainterPath()
        if shape in ("circle", "vinyl"):
            path.addEllipse(cr)
        else:
            rr = 3 if shape == "square" else lerp(8, 12, p)
            path.addRoundedRect(cr, rr, rr)
        qp.save()
        qp.setClipPath(path)
        if shape == "vinyl":
            qp.translate(cr.center())
            qp.rotate(self._spin)
            qp.translate(-cr.center().x(), -cr.center().y())
        if self.cover is not None:
            qp.drawPixmap(cr, self.cover, QRectF(self.cover.rect()))
        else:
            qp.fillPath(path, QColor("#2b2d31"))
            qp.setPen(QColor("#949ba4"))
            f = QFont(T.FONT); f.setPixelSize(int(cr.height() * 0.5)); qp.setFont(f)
            qp.drawText(cr, Qt.AlignCenter, "♪")
        if shape == "vinyl":
            c = cr.center()
            qp.setPen(QPen(QColor(0, 0, 0, 70), 1)); qp.setBrush(Qt.NoBrush)
            for k in (.34, .26):
                qp.drawEllipse(c, cr.width() * k, cr.height() * k)
            qp.setPen(Qt.NoPen); qp.setBrush(QColor(17, 18, 20)); qp.drawEllipse(c, cr.width() * .1, cr.height() * .1)
        qp.restore()

    def paintEvent(self, _e):
        s, p, o = self._scale, self.p, self.o
        st, dim = self._view()
        qp = QPainter(self)
        qp.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing | QPainter.SmoothPixmapTransform)
        qp.scale(s, s)
        qp.translate(PAD, PAD)
        qp.setTransform(self._appear_xf(), True)
        g = self._g
        r, rad = self._pill_rect(), self._radius()
        accent = self._accent()
        bgc = QColor(o["isl_bg"] or "#111214")
        bgc.setAlphaF(o["isl_bg_alpha"] / 100.0)
        light = T.lum(bgc.name()) > 0.6 and o["isl_bg_alpha"] >= 60
        head, muted = ("#15151a", "#5d5d6a") if light else ("#f2f3f5", "#949ba4")
        # свечение вокруг
        if o["isl_glow"] > 0:
            ga = o["isl_glow"] / 100.0
            gc = QColor(T.BRAND if o["isl_border_mode"] == "accent" else accent)
            qp.setBrush(Qt.NoBrush)
            for i in range(1, 9):
                gc.setAlphaF(ga * 0.30 * (1 - i / 9.0) ** 1.6)
                qp.setPen(QPen(gc, 2))
                qp.drawRoundedRect(r.adjusted(-i, -i, i, i), rad + i, rad + i)
        path = QPainterPath()
        path.addRoundedRect(r, rad, rad)
        mode = o["isl_border_mode"]
        if mode == "accent":
            bc = QColor(T.BRAND); bc.setAlphaF(.9)
            qp.setPen(QPen(bc, 1.5))
        elif mode == "soft":
            qp.setPen(QPen(QColor(255, 255, 255, 80), 1.2))
        elif mode == "subtle":
            qp.setPen(QPen(QColor(255, 255, 255, 24) if not light else QColor(0, 0, 0, 40), 1))
        else:
            qp.setPen(Qt.NoPen)
        qp.setBrush(bgc)
        qp.drawPath(path)
        if T.STYLE.get("caps"):
            draw_cap(qp, snow_cap_path(r.left() + rad * 0.5, r.right() - rad * 0.5, r.top() + 0.8, 3.6, 7.3, 14))
        # блик от обложки
        qp.save()
        qp.setClipPath(path)
        cover_on = o["isl_show_cover"]
        ch = self._ch
        c0 = QRectF(r.left() + 8, r.top() + (ch - 28) / 2, 28, 28) if cover_on else QRectF(r.left() + 8, r.top() + ch / 2, 0, 0)
        c1 = QRectF(r.left() + 16, r.top() + 16, 56, 56) if cover_on else QRectF(r.left() + 16, r.top() + 16, 0, 0)
        cr = lerp_rect(c0, c1, p)
        gr = QRadialGradient(cr.center(), 170)
        gc = QColor(accent); gc.setAlpha(52); gr.setColorAt(0, gc); gc.setAlpha(0); gr.setColorAt(1, gc)
        qp.fillRect(r, gr)
        qp.restore()
        if dim:
            qp.setOpacity(0.55)
        self._paint_cover(qp, cr, p, light)
        if cover_on and o["src_badge"] and st.n_eligible > 1 and p > 0.3:
            qp.setPen(Qt.NoPen); qp.setBrush(accent if T.lum(accent.name()) < 0.8 else QColor("#333"))
            bc = QPointF(cr.right() - 2, cr.top() + 2)
            qp.drawEllipse(bc, 7, 7)
            qp.setPen(QColor("white")); f = QFont(T.FONT); f.setPixelSize(10); f.setBold(True); qp.setFont(f)
            qp.drawText(QRectF(bc.x() - 7, bc.y() - 7, 14, 14), Qt.AlignCenter, str(st.n_eligible))
        # волна
        wave = o["isl_wave"]
        ex_x = r.left() + 16 + (70 if cover_on else 0)
        col_x = r.left() + (46 if cover_on else 14)
        tt = o["isl_show_title_collapsed"]
        if wave != "none":
            wx0 = col_x + (130 if tt else 0)
            w0 = QRectF(wx0, r.top() + (ch - 24) / 2, max(10.0, r.right() - 14 - wx0), 24)
            w1 = QRectF(r.right() - 16 - 72, r.top() + 16 + g["hdr"] / 2 - 22, 72, 44)
            wr = lerp_rect(w0, w1, p)
            n = max(8, int(round(lerp(26, 12, p))))
            draw_wave(qp, wr, self._bars(n), wave, accent, 1.0 if st.playing else 0.45)
        tw1 = (r.right() - 16 - (84 if wave != "none" else 0)) - ex_x
        self._hits = {}
        title = st.title if st.has_session else "Ничего не играет"
        sub = []
        if o["isl_show_artist"] and st.has_session and st.artist:
            sub.append(st.artist)
        if not st.has_session:
            sub.append("Запусти музыку в любом плеере")
        # свёрнутое название
        if tt and p < 0.9:
            qp.save()
            qp.setOpacity((1 - clamp(p / 0.5)) * (0.55 if dim else 1))
            f = QFont(T.FONT); f.setPixelSize(13); f.setWeight(QFont.DemiBold); qp.setFont(f)
            qp.setPen(QColor(head))
            qp.drawText(QPointF(col_x, r.top() + ch / 2 + 4.5), QFontMetrics(f).elidedText(title, Qt.ElideRight, 118))
            qp.restore()
        a = clamp((p - 0.5) / 0.5)
        if a > 0.01:
            qp.save()
            qp.setOpacity(a * (0.55 if dim else 1))
            cyh = r.top() + 16 + g["hdr"] / 2
            two = bool(sub) or (o["isl_show_source"] and st.has_session and st.source)
            ft = QFont(T.FONT); ft.setPixelSize(14); ft.setWeight(QFont.DemiBold)
            qp.setFont(ft); qp.setPen(QColor(head))
            qp.drawText(QPointF(ex_x, cyh - 4 if two else cyh + 5), QFontMetrics(ft).elidedText(title, Qt.ElideRight, int(tw1)))
            fa = QFont(T.FONT); fa.setPixelSize(12)
            qp.setFont(fa); qp.setPen(QColor(muted))
            fm = QFontMetrics(fa)
            line = " · ".join(sub)
            x = ex_x
            if line:
                el = fm.elidedText(line, Qt.ElideRight, int(tw1))
                qp.drawText(QPointF(x, cyh + 15), el)
                x += fm.horizontalAdvance(el)
            if o["isl_show_source"] and st.has_session and st.source:
                label = ("  ·  " if line else "") + st.source
                room = int(ex_x + tw1 - x)
                if room > 30:
                    el = fm.elidedText(label, Qt.ElideRight, room)
                    qp.setPen(QColor(accent) if st.n_eligible > 1 else QColor(muted))
                    qp.drawText(QPointF(x, cyh + 15), el)
                    wpx = fm.horizontalAdvance(el)
                    if st.n_eligible > 1:
                        tx = x + wpx + 5
                        tri = QPainterPath(); tri.moveTo(tx, cyh + 8); tri.lineTo(tx + 7, cyh + 8); tri.lineTo(tx + 3.5, cyh + 13); tri.closeSubpath()
                        qp.fillPath(tri, QColor(accent))
                        self._hits["src"] = QRectF(x, cyh + 3, wpx + 14, 16)
            # прогресс
            if g["prog_y"] is not None:
                y = r.top() + g["prog_y"]
                times = o["isl_show_times"]
                x0 = r.left() + 16 + (36 if times else 0)
                x1 = r.right() - 16 - (36 if times else 0)
                pos = self._position(st)
                frac = self._seek_frac if self._seek_frac is not None else (pos / st.duration if st.duration > 0 else 0.0)
                frac = clamp(frac)
                if times:
                    ftm = QFont(T.FONT); ftm.setPixelSize(10); qp.setFont(ftm); qp.setPen(QColor(muted))
                    qp.drawText(QRectF(r.left() + 16, y - 8, 30, 16), Qt.AlignRight | Qt.AlignVCenter,
                                fmt_time(frac * st.duration if self._seek_frac is not None else pos))
                    qp.drawText(QRectF(x1 + 6, y - 8, 30, 16), Qt.AlignLeft | Qt.AlignVCenter, fmt_time(st.duration))
                hov = self._hit_key == "bar" or self._press_key == "bar"
                bh = 6 if hov else 4
                qp.setPen(Qt.NoPen)
                qp.setBrush(QColor(0, 0, 0, 60) if light else QColor("#4e5058"))
                qp.drawRoundedRect(QRectF(x0, y - bh / 2, x1 - x0, bh), bh / 2, bh / 2)
                qp.setBrush(QColor(head) if hov else accent)
                qp.drawRoundedRect(QRectF(x0, y - bh / 2, (x1 - x0) * frac, bh), bh / 2, bh / 2)
                if hov:
                    qp.setBrush(QColor(head)); qp.drawEllipse(QPointF(x0 + (x1 - x0) * frac, y), 6, 6)
                if a > 0.7:
                    self._hits["bar"] = QRectF(x0, y - 10, x1 - x0, 20)
            # кнопки
            cy, cx, bs = r.top() + g["cy"], r.center().x(), g["bs"]
            en = st.has_session and not dim
            qp.setOpacity(a * (1.0 if en else 0.35) * (0.55 if dim else 1))
            gap = bs / 2 + 12 + (bs - 6) / 2
            buttons = [("play", 0, bs)]
            if o["isl_btn_prev"]:
                buttons.append(("prev", -gap, bs - 6))
            if o["isl_btn_next"]:
                buttons.append(("next", gap, bs - 6))
            for key, off, size in buttons:
                rc = QRectF(cx + off - size / 2, cy - size / 2, size, size)
                if a > 0.7:
                    self._hits[key] = rc
                hot = self._hit_key == key and en
                pr = 0.9 if self._pressed == key else 1.0
                qp.save()
                qp.translate(rc.center()); qp.scale(pr, pr); qp.translate(-rc.center().x(), -rc.center().y())
                if key == "play":
                    fillc = QColor(head) if not light else QColor("#15151a")
                    qp.setPen(Qt.NoPen)
                    qp.setBrush(fillc if hot else QColor(fillc).darker(108 if not light else 100))
                    qp.drawEllipse(rc.adjusted(-1, -1, 1, 1) if hot else rc)
                    dark = QColor(bgc.rgb()) if not light else QColor("#ffffff")
                    k = bs / 40.0
                    cc = rc.center()
                    if st.playing:
                        qp.setBrush(dark)
                        qp.drawRoundedRect(QRectF(cc.x() - 6.5 * k, cc.y() - 7 * k, 4.4 * k, 14 * k), 1.6, 1.6)
                        qp.drawRoundedRect(QRectF(cc.x() + 2.1 * k, cc.y() - 7 * k, 4.4 * k, 14 * k), 1.6, 1.6)
                    else:
                        tri = QPainterPath()
                        tri.moveTo(cc.x() - 4.5 * k, cc.y() - 8 * k); tri.lineTo(cc.x() + 8 * k, cc.y()); tri.lineTo(cc.x() - 4.5 * k, cc.y() + 8 * k)
                        tri.closeSubpath()
                        qp.setPen(QPen(dark, 2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)); qp.setBrush(dark); qp.drawPath(tri)
                else:
                    if hot:
                        qp.setPen(Qt.NoPen); qp.setBrush(QColor(255, 255, 255, 22) if not light else QColor(0, 0, 0, 24)); qp.drawEllipse(rc)
                    _skip(qp, rc.center(), QColor(head) if hot else QColor(head).darker(115), key == "next", size / 34.0)
                qp.restore()
            qp.restore()
            if a <= 0.7:
                self._hits = {}

    # --- мышь --------------------------------------------------------------------------------------------
    def _logical(self, pos):
        return QPointF(pos.x() / self._scale - PAD, pos.y() / self._scale - PAD)

    def _hit_at(self, pt):
        for k in ("prev", "play", "next", "src", "bar"):
            rc = self._hits.get(k)
            if rc is not None and rc.contains(pt):
                return k
        return None

    def _frac_at(self, x):
        r = self._pill_rect()
        t = 36 if self.o["isl_show_times"] else 0
        return clamp((x - (r.left() + 16 + t)) / ((r.right() - 16 - t) - (r.left() + 16 + t)))

    def enterEvent(self, e):
        self._leave.stop()
        self._hover = True

    def leaveEvent(self, e):
        self._hit_key = None
        self._leave.start()
        self.update()

    def _act(self, k):
        """Кнопки срабатывают при нажатии, интерфейс обновляется сразу — без ожидания ответа плеера."""
        st = self.state
        if not st.has_session:
            return
        self._pressed, self._pressed_t = k, time.perf_counter()
        if k == "play":
            st.playing = not st.playing
            self._opt_playing, self._opt_until = st.playing, time.perf_counter() + 0.9
            self._stamp = time.perf_counter()
            self.media.toggle()
        elif k == "next":
            self.media.next()
        elif k == "prev":
            self.media.prev()
        self.update()

    def mousePressEvent(self, e):
        if e.button() != Qt.LeftButton:
            return
        pt = self._logical(e.position())
        self._press_key = self._hit_at(pt)
        self._press_pos = e.globalPosition().toPoint()
        self._dragging = False
        if not self.embedded:
            self._drag_off = self._press_pos - self.frameGeometry().topLeft()
        k = self._press_key
        if k in ("prev", "play", "next"):
            self._act(k)
        elif k == "bar":
            self._seek_frac = self._frac_at(pt.x())
        self.update()

    def mouseMoveEvent(self, e):
        pt = self._logical(e.position())
        if self._press_pos is not None:
            if self._press_key == "bar":
                self._seek_frac = self._frac_at(pt.x())
                self.update()
                return
            if self._press_key is None and not self.embedded:
                if (e.globalPosition().toPoint() - self._press_pos).manhattanLength() > 4:
                    self._dragging = True
                if self._dragging:
                    self._drag_to(e.globalPosition().toPoint())
                    return
        k = self._hit_at(pt)
        if k != self._hit_key:
            self._hit_key = k
            self.setCursor(Qt.PointingHandCursor if k else Qt.ArrowCursor)
            self.update()

    def mouseReleaseEvent(self, e):
        if e.button() != Qt.LeftButton or self._press_pos is None:
            return
        pt, k = self._logical(e.position()), self._press_key
        if self._dragging:
            self.cfg.set_many({"island_x": self.x(), "island_y": self.y(), "island_dock": self._dock or ""})
        elif k == "bar":
            st = self.state
            if st.has_session and st.duration > 0 and self._seek_frac is not None:
                sec = self._seek_frac * st.duration
                st.position, self._stamp = sec, time.perf_counter()
                self.media.seek(sec)
        elif k == "src":
            if self._hit_at(pt) == "src":
                self.media.cycle_source()
        elif k is None and not self.embedded:
            self._pinned = not self._pinned
        self._press_key = self._press_pos = self._seek_frac = None
        self._dragging = False
        self.update()

    def contextMenuEvent(self, e):
        if self.embedded:
            return
        m = QMenu(self)
        m.addAction("Открыть Isle", self.open_requested.emit)
        if self.state.n_eligible > 1:
            m.addAction("Сменить источник", self.media.cycle_source)
        m.addAction("Скрыть островок", lambda: self.cfg.set("island_enabled", False))
        m.exec(e.globalPos())
