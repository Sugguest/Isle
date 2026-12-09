"""Центр уведомлений: журнал событий + всплывающие «тосты» в углу окна."""
import json
import time

from PySide6.QtCore import QObject, QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPainterPath
from PySide6.QtWidgets import QWidget

from . import theme as T
from .constants import data_dir

KIND_COLOR = {"info": None, "ok": "good", "warn": "#f0b232"}


class Notifier(QObject):
    posted = Signal(dict)
    changed = Signal()

    def __init__(self, cfg):
        super().__init__()
        self.cfg, self.items = cfg, []
        self._path = data_dir() / "notifications.json"
        try:
            self.items = json.loads(self._path.read_text("utf-8"))[:100]
        except Exception:
            pass

    def push(self, title, text="", kind="info", topic=""):
        if topic and not self.cfg.get("notify_" + topic):
            return
        it = {"t": time.time(), "title": title, "text": text, "kind": kind, "read": False}
        self.items.insert(0, it)
        del self.items[100:]
        self._save()
        self.posted.emit(it)
        self.changed.emit()

    def unread(self):
        return sum(1 for i in self.items if not i.get("read"))

    def mark_read(self):
        for i in self.items:
            i["read"] = True
        self._save()
        self.changed.emit()

    def clear(self):
        self.items.clear()
        self._save()
        self.changed.emit()

    def _save(self):
        try:
            self._path.write_text(json.dumps(self.items, ensure_ascii=False), "utf-8")
        except Exception:
            pass


class ToastHost(QWidget):
    """Прозрачный слой: рисует до 4 тостов в правом нижнем углу, плавно показывает и гасит."""
    TW, TH, LIFE = 320, 66, 4.2

    def __init__(self, host, cfg):
        super().__init__(host)
        self.cfg = cfg
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self._toasts = []
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)

    def show_toast(self, it):
        if not self.cfg.get("notify_toasts"):
            return
        self._toasts.append([it, time.perf_counter()])
        del self._toasts[:-4]
        if not self._timer.isActive():
            self._timer.start(16)

    def _tick(self):
        now = time.perf_counter()
        self._toasts = [t for t in self._toasts if now - t[1] < self.LIFE]
        if not self._toasts:
            self._timer.stop()
        self.update()

    def paintEvent(self, _e):
        if not self._toasts:
            return
        qp = QPainter(self)
        qp.setRenderHint(QPainter.Antialiasing)
        now = time.perf_counter()
        y = self.height() - 16
        for it, born in reversed(self._toasts):
            age = now - born
            k_in = min(1.0, age / 0.22)
            k_out = min(1.0, max(0.0, (self.LIFE - age) / 0.35))
            a = k_in * k_out
            x = self.width() - self.TW - 16 + (1 - k_in) ** 2 * 40
            y -= self.TH + 8
            r = QRectF(x, y, self.TW, self.TH)
            qp.setOpacity(a)
            path = QPainterPath(); path.addRoundedRect(r, max(4.0, T.RADIUS), max(4.0, T.RADIUS))
            qp.fillPath(path, QColor(T.BG4))
            qp.setPen(QColor(T.DIVIDER)); qp.drawPath(path)
            kc = it.get("kind", "info")
            col = QColor(T.BRAND if kc == "info" else (T.GREEN if kc == "ok" else "#f0b232"))
            qp.setPen(Qt.NoPen); qp.setBrush(col)
            qp.drawRoundedRect(QRectF(r.left(), r.top() + 8, 4, r.height() - 16), 2, 2)
            f = QFont(T.FONT); f.setPixelSize(13); f.setWeight(QFont.DemiBold); qp.setFont(f); qp.setPen(QColor(T.HEAD))
            qp.drawText(QPointF(r.left() + 16, r.top() + 25), QFontMetrics(f).elidedText(it["title"], Qt.ElideRight, self.TW - 30))
            f2 = QFont(T.FONT); f2.setPixelSize(12); qp.setFont(f2); qp.setPen(QColor(T.MUTED))
            qp.drawText(QPointF(r.left() + 16, r.top() + 46), QFontMetrics(f2).elidedText(it.get("text", ""), Qt.ElideRight, self.TW - 30))
