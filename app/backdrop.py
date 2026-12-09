"""Фон окна: градиент темы + до трёх слоёв бесшовных узоров (статичных или медленно плывущих)."""
import time

from PySide6.QtCore import QPoint, QRect, QTimer
from PySide6.QtGui import QColor, QLinearGradient, QPainter
from PySide6.QtWidgets import QWidget

from . import theme as T
from .decor import DRIFT, make_tile


def draw_backdrop(qp, rect, style, pal, tiles=None, t=0.0, scale=1.0):
    """Общая отрисовка для окна и для мини-предпросмотра. tiles — кэш плиток."""
    tiles = tiles if tiles is not None else {}
    grad = pal["grad"]
    if style.get("backdrop_grad", True) and grad:
        g = QLinearGradient(rect.left(), rect.top(), rect.right(), rect.bottom())
        for i, c in enumerate(grad):
            g.setColorAt(i / (len(grad) - 1), QColor(c))
        qp.fillRect(rect, g)
    else:
        qp.fillRect(rect, QColor(pal["bg1"]))
    for lay in style.get("patterns", [])[:3]:
        col = lay.get("color") or pal["accent"]
        key = (lay["id"], int(lay.get("scale", 100) * scale), col)
        tile = tiles.get(key)
        if tile is None:
            tile = tiles[key] = make_tile(lay["id"], max(20, int(lay.get("scale", 100) * scale)), col)
        ox, oy = lay.get("dx", 0), lay.get("dy", 0)
        if lay.get("anim"):
            vx, vy = DRIFT.get(lay["id"], (8, 6))
            sp = pal["speed"]
            ox += t * vx * sp * -1
            oy += t * vy * sp * -1
        qp.setOpacity(max(0.0, min(1.0, lay.get("opacity", 30) / 100 * 0.35)))
        qp.drawTiledPixmap(rect, tile, QPoint(int(ox) % tile.width(), int(oy) % tile.height()))
    qp.setOpacity(1.0)


class Backdrop(QWidget):
    """Корневой виджет окна: рисует фон, поверх него лежит интерфейс с полупрозрачными панелями."""

    def __init__(self, cfg):
        super().__init__()
        self.cfg = cfg
        self.style_, self.pal, self._tiles = {}, T.palette({}), {}
        self._t0 = time.perf_counter()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self.update)

    def set_style(self, style):
        self.style_, self.pal = dict(style), T.palette(style)
        self._tiles.clear()
        self.refresh_timer()
        self.update()

    def refresh_timer(self):
        animated = any(l.get("anim") for l in self.style_.get("patterns", [])[:3])
        win = self.window()
        active = (win is not None and win.isVisible() and not win.isMinimized() and
                  (win.isActiveWindow() or not self.cfg.get("perf_pause_inactive")))
        if animated and self.cfg.get("fx_backdrop_anim") and active:
            self._timer.start(int(1000 / max(5, min(30, self.cfg.get("fps_ui")))))
        else:
            self._timer.stop()

    def paintEvent(self, _e):
        qp = QPainter(self)
        draw_backdrop(qp, self.rect(), self.style_, self.pal, self._tiles, time.perf_counter() - self._t0)
