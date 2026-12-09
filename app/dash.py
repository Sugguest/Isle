"""Главная: настраиваемые виджеты (добавление, удаление, порядок, размер)."""
import os
from datetime import datetime

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (QFileDialog, QGridLayout, QHBoxLayout, QInputDialog, QLabel, QMenu, QPlainTextEdit,
                               QProgressBar, QPushButton, QSpinBox, QVBoxLayout, QWidget)

from . import sysinfo, theme as T
from .audio import BANDS
from .widgets import Button, Card

DAYS = ["понедельник", "вторник", "среда", "четверг", "пятница", "суббота", "воскресенье"]
MONTHS = ["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября", "ноября", "декабря"]


class Ctx:
    def __init__(self, cfg, media, audio, notifier):
        self.cfg, self.media, self.audio, self.notifier = cfg, media, audio, notifier


class Tile(Card):
    def __init__(self, title):
        super().__init__()
        self.setMinimumHeight(120)
        box = QWidget()
        self.v = QVBoxLayout(box)
        self.v.setContentsMargins(16, 12, 16, 14)
        self.v.setSpacing(6)
        t = QLabel(title.upper()); t.setObjectName("Section")
        self.v.addWidget(t)
        self._lay.addWidget(box)


class ClockTile(Tile):
    def __init__(self, ctx):
        super().__init__("Время")
        self.cfg = ctx.cfg
        self.t, self.d = QLabel(), QLabel()
        self.t.setObjectName("Big"); self.d.setObjectName("RowDesc")
        self.v.addWidget(self.t); self.v.addWidget(self.d); self.v.addStretch(1)
        self._tm = QTimer(self); self._tm.timeout.connect(self.tick); self._tm.start(1000)
        self.tick()

    def tick(self):
        if not self.isVisible() and self.t.text():
            return
        n = datetime.now()
        fmt = ("%H:%M:%S" if self.cfg.get("w_clock_sec") else "%H:%M") if self.cfg.get("w_clock_24") else \
              ("%I:%M:%S %p" if self.cfg.get("w_clock_sec") else "%I:%M %p")
        self.t.setText(n.strftime(fmt))
        self.d.setText(f"{DAYS[n.weekday()].capitalize()}, {n.day} {MONTHS[n.month - 1]}")


class IconBtn(QPushButton):
    def __init__(self, kind):
        super().__init__()
        self.kind, self.playing = kind, False
        self.setFixedSize(34, 34)
        self.setCursor(Qt.PointingHandCursor)

    def paintEvent(self, _):
        qp = QPainter(self)
        qp.setRenderHint(QPainter.Antialiasing)
        c = QColor(T.HEAD)
        cx, cy = self.width() / 2, self.height() / 2
        if self.kind == "play":
            qp.setPen(Qt.NoPen); qp.setBrush(QColor(T.BRAND)); qp.drawEllipse(QPointF(cx, cy), 16, 16)
            qp.setBrush(QColor(T.ONACC))
            if self.playing:
                qp.drawRoundedRect(QRectF(cx - 5, cy - 6, 3.6, 12), 1.2, 1.2); qp.drawRoundedRect(QRectF(cx + 1.4, cy - 6, 3.6, 12), 1.2, 1.2)
            else:
                p = QPainterPath(); p.moveTo(cx - 3.5, cy - 7); p.lineTo(cx + 7, cy); p.lineTo(cx - 3.5, cy + 7); p.closeSubpath(); qp.drawPath(p)
        else:
            d = 1 if self.kind == "next" else -1
            qp.setPen(QPen(c, 2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)); qp.setBrush(c)
            p = QPainterPath(); p.moveTo(cx - d * 5, cy - 6); p.lineTo(cx + d * 3, cy); p.lineTo(cx - d * 5, cy + 6); p.closeSubpath()
            qp.drawPath(p); qp.drawLine(QPointF(cx + d * 6, cy - 6), QPointF(cx + d * 6, cy + 6))


class NowTile(Tile):
    def __init__(self, ctx):
        super().__init__("Сейчас играет")
        self.media = ctx.media
        row = QHBoxLayout(); row.setSpacing(14)
        self.cover = QLabel(); self.cover.setFixedSize(72, 72)
        row.addWidget(self.cover)
        col = QVBoxLayout(); col.setSpacing(2)
        self.title, self.artist, self.src = QLabel("Ничего не играет"), QLabel(""), QLabel("")
        self.title.setObjectName("RowTitle"); self.artist.setObjectName("RowDesc"); self.src.setObjectName("Status")
        for w in (self.title, self.artist, self.src):
            col.addWidget(w)
        ctl = QHBoxLayout(); ctl.setSpacing(6)
        self.b_prev, self.b_play, self.b_next = IconBtn("prev"), IconBtn("play"), IconBtn("next")
        for b in (self.b_prev, self.b_play, self.b_next):
            ctl.addWidget(b)
        ctl.addStretch(1)
        col.addStretch(1); col.addLayout(ctl)
        row.addLayout(col, 1)
        self.v.addLayout(row)
        self.b_prev.clicked.connect(self.media.prev); self.b_next.clicked.connect(self.media.next)
        self.b_play.clicked.connect(self._play)
        self._playing = False
        self._cover_pm = None
        ctx.media.state_changed.connect(self.on_state)

    def _play(self):
        self._playing = not self._playing
        self.b_play.playing = self._playing; self.b_play.update()
        self.media.toggle()

    def on_state(self, st):
        self.title.setText(st.title or "Ничего не играет")
        self.artist.setText(st.artist)
        self.src.setText(st.source)
        self._playing = st.playing
        self.b_play.playing = st.playing; self.b_play.update()
        if st.cover:
            pm = QPixmap(); pm.loadFromData(st.cover)
            out = QPixmap(72, 72); out.fill(Qt.transparent)
            qp = QPainter(out); qp.setRenderHint(QPainter.Antialiasing)
            p = QPainterPath(); p.addRoundedRect(QRectF(0, 0, 72, 72), 10, 10); qp.setClipPath(p)
            side = min(pm.width(), pm.height())
            qp.drawPixmap(QRectF(0, 0, 72, 72), pm, QRectF((pm.width() - side) / 2, (pm.height() - side) / 2, side, side))
            qp.end()
            self._cover_pm = out
            self.cover.setPixmap(out)
        elif not st.has_session:
            self.cover.clear()


class SpecView(QWidget):
    def __init__(self, ctx):
        super().__init__()
        self.ctx, self.playing = ctx, False
        self.lv = np.zeros(BANDS, np.float32)
        self.setMinimumHeight(60)
        ctx.media.state_changed.connect(lambda st: setattr(self, "playing", st.playing))
        self._tm = QTimer(self); self._tm.timeout.connect(self.tick); self._tm.start(33)

    def tick(self):
        if not self.isVisible():
            return
        a = self.ctx.audio
        if not self.playing:
            tgt = np.zeros(BANDS, np.float32)
        elif a.ok:
            import time
            g = (self.ctx.cfg.get("wave_sensitivity") - 100) * 0.2
            tgt = np.clip((a.db + 72 + g) / 56 + a.tilt, 0, 1) if time.monotonic() - a.stamp < 0.3 else np.zeros(BANDS, np.float32)
        else:
            import math, time
            t = time.perf_counter(); i = np.arange(BANDS)
            tgt = np.clip((0.5 + 0.5 * np.sin(t * 5 + i * .9)) * (0.5 + 0.5 * np.sin(t * 2.3 - i * .37)) * (.9 * np.exp(-i / 22) + .1), 0, 1).astype(np.float32)
        self.lv += (tgt - self.lv) * np.where(tgt > self.lv, 0.5, 0.15)
        self.update()

    def paintEvent(self, _):
        qp = QPainter(self)
        qp.setRenderHint(QPainter.Antialiasing)
        n = 32
        pitch = self.width() / n
        bw = max(2.0, pitch * .6)
        qp.setPen(Qt.NoPen)
        for i in range(n):
            v = float(self.lv[min(BANDS - 1, int(i * BANDS * .85 / n))])
            h = max(bw, v * self.height())
            c = QColor(T.BRAND); c.setAlphaF(0.4 + 0.6 * v)
            qp.setBrush(c)
            qp.drawRoundedRect(QRectF(i * pitch + (pitch - bw) / 2, self.height() - h, bw, h), bw / 2, bw / 2)


class SpectrumTile(Tile):
    def __init__(self, ctx):
        super().__init__("Спектр звука")
        self.v.addWidget(SpecView(ctx), 1)


class SystemTile(Tile):
    def __init__(self, ctx):
        super().__init__("Система")
        self.bars = {}
        for key, name in (("cpu", "Процессор"), ("ram", "Память")):
            row = QHBoxLayout()
            l = QLabel(name); l.setObjectName("RowDesc"); l.setFixedWidth(80)
            b = QProgressBar(); b.setRange(0, 100); b.setTextVisible(False)
            val = QLabel("0%"); val.setFixedWidth(40); val.setAlignment(Qt.AlignRight)
            row.addWidget(l); row.addWidget(b, 1); row.addWidget(val)
            self.v.addLayout(row); self.bars[key] = (b, val)
        self.v.addStretch(1)
        self._tm = QTimer(self); self._tm.timeout.connect(self.tick); self._tm.start(1000); self.tick()

    def tick(self):
        if not self.isVisible() and self.bars["cpu"][1].text() != "0%":
            return
        for k, v in (("cpu", sysinfo.cpu_percent()), ("ram", sysinfo.ram_percent())):
            self.bars[k][0].setValue(int(v)); self.bars[k][1].setText(f"{int(v)}%")


class NotesTile(Tile):
    def __init__(self, ctx):
        super().__init__("Заметки")
        self.ed = QPlainTextEdit(ctx.cfg.get("w_notes"))
        self.ed.setPlaceholderText("Быстрые заметки… сохраняются сами")
        self.ed.textChanged.connect(lambda: ctx.cfg.set("w_notes", self.ed.toPlainText()))
        self.setMinimumHeight(170)
        self.v.addWidget(self.ed, 1)


class TimerTile(Tile):
    def __init__(self, ctx):
        super().__init__("Таймер")
        self.ctx, self.left, self.run = ctx, 0, False
        self.lbl = QLabel("25:00"); self.lbl.setObjectName("Big")
        self.v.addWidget(self.lbl)
        row = QHBoxLayout(); row.setSpacing(8)
        self.spin = QSpinBox(); self.spin.setRange(1, 240); self.spin.setSuffix(" мин"); self.spin.setValue(ctx.cfg.get("w_timer_min"))
        self.spin.valueChanged.connect(self._minutes)
        self.go = Button("Старт", True); self.go.clicked.connect(self.toggle)
        rs = Button("Сброс"); rs.clicked.connect(self.reset)
        for w in (self.spin, self.go, rs):
            row.addWidget(w)
        row.addStretch(1)
        self.v.addLayout(row); self.v.addStretch(1)
        self._tm = QTimer(self); self._tm.timeout.connect(self.tick)
        self.reset()

    def _minutes(self, m):
        self.ctx.cfg.set("w_timer_min", m)
        if not self.run:
            self.reset()

    def _show(self): self.lbl.setText(f"{self.left // 60:02d}:{self.left % 60:02d}")

    def reset(self):
        self.run = False; self._tm.stop(); self.left = self.spin.value() * 60
        self.go.setText("Старт"); self._show()

    def toggle(self):
        self.run = not self.run
        if self.run:
            self._tm.start(1000)
        else:
            self._tm.stop()
        self.go.setText("Пауза" if self.run else "Старт")

    def tick(self):
        self.left -= 1
        self._show()
        if self.left <= 0:
            self.reset()
            self.ctx.notifier.push("Таймер завершён", f"Прошло {self.spin.value()} мин", "ok", "timer")


class LaunchTile(Tile):
    def __init__(self, ctx):
        super().__init__("Быстрый запуск")
        self.cfg = ctx.cfg
        self.grid = QGridLayout(); self.grid.setSpacing(6)
        self.v.addLayout(self.grid)
        add = Button("Добавить…"); add.clicked.connect(self._add_menu)
        self.v.addWidget(add, 0, Qt.AlignLeft); self.v.addStretch(1)
        self.rebuild()

    def rebuild(self):
        while self.grid.count():
            w = self.grid.takeAt(0).widget()
            if w:
                w.deleteLater()
        for i, it in enumerate(self.cfg.get("w_launch")):
            b = Button(it["name"][:22])
            b.setToolTip(it["target"])
            b.clicked.connect(lambda _=False, t=it["target"]: self.launch(t))
            b.setContextMenuPolicy(Qt.CustomContextMenu)
            b.customContextMenuRequested.connect(lambda pos, idx=i, btn=b: self._ctx(idx, btn.mapToGlobal(pos)))
            self.grid.addWidget(b, i // 2, i % 2)

    def launch(self, target):
        if os.path.exists(target) and hasattr(os, "startfile"):
            os.startfile(target)
        else:
            QDesktopServices.openUrl(QUrl(target) if "://" in target else QUrl.fromLocalFile(target))

    def _add_menu(self):
        m = QMenu(self)
        m.addAction("Файл или программа…", self._add_file)
        m.addAction("Ссылка…", self._add_url)
        m.exec(self.cursor().pos())

    def _push(self, name, target):
        items = self.cfg.get("w_launch")
        items.append({"name": name, "target": target})
        self.cfg.set("w_launch", items)
        self.rebuild()

    def _add_file(self):
        p, _ = QFileDialog.getOpenFileName(self.window(), "Что запускать?")
        if p:
            self._push(os.path.splitext(os.path.basename(p))[0], p)

    def _add_url(self):
        t, ok = QInputDialog.getText(self.window(), "Ссылка", "Адрес (https://…):")
        if ok and t.strip():
            self._push(t.strip().split("//")[-1].split("/")[0], t.strip())

    def _ctx(self, idx, pos):
        m = QMenu(self)
        m.addAction("Удалить", lambda: self._remove(idx))
        m.exec(pos)

    def _remove(self, idx):
        items = self.cfg.get("w_launch")
        if 0 <= idx < len(items):
            items.pop(idx)
            self.cfg.set("w_launch", items)
            self.rebuild()


WIDGETS = {"clock": ("Часы и дата", ClockTile), "now": ("Сейчас играет", NowTile), "spectrum": ("Спектр звука", SpectrumTile),
           "system": ("Нагрузка системы", SystemTile), "notes": ("Заметки", NotesTile), "timer": ("Таймер", TimerTile),
           "launch": ("Быстрый запуск", LaunchTile)}


class Dashboard(QWidget):
    def __init__(self, ctx):
        super().__init__()
        self.ctx, self.cfg = ctx, ctx.cfg
        self.edit, self._cols = False, 0
        self._cache = {}
        v = QVBoxLayout(self); v.setContentsMargins(0, 0, 0, 0); v.setSpacing(10)
        bar = QHBoxLayout()
        self.btn_edit = Button("Изменить расположение"); self.btn_edit.clicked.connect(self.toggle_edit)
        self.btn_add = Button("Добавить виджет", True); self.btn_add.clicked.connect(self.add_menu)
        bar.addWidget(self.btn_edit); bar.addWidget(self.btn_add); bar.addStretch(1)
        v.addLayout(bar)
        self.grid = QGridLayout(); self.grid.setSpacing(10)
        v.addLayout(self.grid); v.addStretch(1)
        self.cfg.changed.connect(lambda k: self.rebuild() if k == "widgets" else None)
        self.rebuild()

    def widgets(self): return self.cfg.get("widgets")

    def toggle_edit(self):
        self.edit = not self.edit
        self.btn_edit.setText("Готово" if self.edit else "Изменить расположение")
        self.rebuild()

    def add_menu(self, pos=None):
        have = {w["type"] for w in self.widgets()}
        m = QMenu(self)
        for tid, (name, _) in WIDGETS.items():
            a = m.addAction(name)
            a.setEnabled(tid not in have)
            a.triggered.connect(lambda _=False, t=tid: self.add(t))
        if not m.actions() or all(not a.isEnabled() for a in m.actions()):
            m.addAction("Все виджеты уже добавлены").setEnabled(False)
        m.exec(self.btn_add.mapToGlobal(self.btn_add.rect().bottomLeft()))

    def add(self, tid):
        w = self.widgets(); w.append({"type": tid, "size": "l" if tid in ("now", "notes") else "s"})
        self.cfg.set("widgets", w)

    def _mod(self, idx, fn):
        w = self.widgets()
        fn(w, idx)
        self.cfg.set("widgets", w)

    def _tile(self, tid):
        t = self._cache.get(tid)
        if t is None:
            t = self._cache[tid] = WIDGETS[tid][1](self.ctx)
        return t

    def _wrap(self, idx, it):
        tile = self._tile(it["type"])
        if not self.edit:
            return tile
        box = QWidget()
        v = QVBoxLayout(box); v.setContentsMargins(0, 0, 0, 0); v.setSpacing(4)
        bar = QHBoxLayout(); bar.setSpacing(4)
        lbl = QLabel(WIDGETS[it["type"]][0]); lbl.setObjectName("Chip")
        bar.addWidget(lbl); bar.addStretch(1)
        def mv(d): return lambda w, i: w.insert(i + d, w.pop(i)) if 0 <= i + d < len(w) else None
        for text, fn in (("◀", mv(-1)), ("▶", mv(1)),
                         ("S/L", lambda w, i: w[i].update(size="s" if w[i]["size"] == "l" else "l")),
                         ("✕", lambda w, i: w.pop(i))):
            b = Button(text); b.setFixedWidth(40 if len(text) > 1 else 32)
            if text == "✕":
                b.setObjectName("Danger")
            b.clicked.connect(lambda _=False, f=fn, i=idx: self._mod(i, f))
            bar.addWidget(b)
        v.addLayout(bar); v.addWidget(tile)
        return box

    def rebuild(self):
        for i in reversed(range(self.grid.count())):
            w = self.grid.takeAt(i).widget()
            if w is not None:
                w.setParent(None)
        self._cols = 2 if self.width() >= 640 or self.width() == 0 else 1
        r = c = 0
        for idx, it in enumerate(self.widgets()):
            if it["type"] not in WIDGETS:
                continue
            span = 2 if (it["size"] == "l" and self._cols == 2) else 1
            if c + span > self._cols:
                r, c = r + 1, 0
            w = self._wrap(idx, it)
            self.grid.addWidget(w, r, c, 1, span)
            w.show()
            c += span
            if c >= self._cols:
                r, c = r + 1, 0
        self.grid.setColumnStretch(0, 1); self.grid.setColumnStretch(1, 1)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        cols = 2 if self.width() >= 640 else 1
        if cols != self._cols:
            QTimer.singleShot(0, self.rebuild)
