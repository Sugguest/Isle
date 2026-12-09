"""Главное окно: рейл → сайдбар → страницы; верхняя панель, строка состояния, предпросмотр до применения."""
import os
import time

import numpy as np
from PySide6.QtCore import QEasingCurve, QPoint, QPropertyAnimation, Qt, QTimer, Signal
from PySide6.QtGui import QCursor, QPainter, QColor
from PySide6.QtWidgets import (QApplication, QButtonGroup, QFrame, QGraphicsDropShadowEffect, QGraphicsOpacityEffect,
                               QHBoxLayout, QLabel, QMainWindow, QMessageBox, QProgressBar, QPushButton,
                               QStackedWidget, QSystemTrayIcon, QToolTip, QVBoxLayout, QWidget)

from . import pages, sysinfo, theme as T
from .appearance import Draft
from .audio import BANDS
from .backdrop import Backdrop
from .config import APPEAR_KEYS, DEFAULTS
from .constants import APP_NAME, GITHUB_REPO, data_dir
from .dash import Ctx, Dashboard
from .effects import FxOverlay
from .icon import make_pixmap
from .island import IslandWidget, preset_values
from .kit import Page
from .notify import ToastHost
from .themes import ORDER, SEASON, THEMES
from .updater import Updater
from .version import __version__
from .widgets import Button, Card, RailButton

SETTINGS = [("appearance", "01  Внешний вид", pages.p_appearance), ("themes", "02  Темы оформления", pages.p_themes),
            ("patterns", "03  Фоновые узоры", pages.p_patterns), ("colors", "04  Цвета и эффекты", pages.p_colors),
            ("anim", "05  Анимации", pages.p_anim), ("island", "06  Music Island", pages.p_island),
            ("sources", "07  Источники звука", pages.p_sources), ("widgets", "08  Виджеты", pages.p_widgets),
            ("panels", "09  Панели и управление", pages.p_panels), ("profiles", "10  Профили и пресеты", pages.p_profiles),
            ("perf", "11  Производительность", pages.p_perf), ("advanced", "12  Дополнительные", pages.p_advanced)]


class Meter(QWidget):
    """Мини-индикатор звука для строки состояния."""

    def __init__(self, audio):
        super().__init__()
        self.audio, self.lv = audio, np.zeros(10, np.float32)
        self.setFixedSize(54, 14)
        self._t = QTimer(self); self._t.timeout.connect(self.tick); self._t.start(66)

    def tick(self):
        if not self.isVisible():
            return
        a = self.audio
        fresh = a.ok and time.monotonic() - a.stamp < 0.3
        tgt = np.clip((a.db[:BANDS:3][:10] + 72) / 56, 0, 1) if fresh else np.zeros(10, np.float32)
        self.lv += (tgt - self.lv) * 0.4
        self.update()

    def paintEvent(self, _):
        qp = QPainter(self)
        qp.setPen(Qt.NoPen); qp.setBrush(QColor(T.BRAND))
        for i, v in enumerate(self.lv):
            h = max(2.0, float(v) * 14)
            qp.drawRoundedRect(i * 5.4, 14 - h, 3.4, h, 1.2, 1.2)


class MainWindow(QMainWindow):
    update_available = Signal(str)

    def __init__(self, cfg, media, audio, updater: Updater, notifier, scheduler):
        super().__init__()
        self.cfg, self.media, self.audio, self.updater = cfg, media, audio, updater
        self.notifier, self.scheduler = notifier, scheduler
        self.draft = Draft(cfg)
        self.island = None
        self.data_path = data_dir()
        self.quitting, self._info, self._silent, self._dark_done = False, None, False, False
        self._lock, self._nav, self._idx = False, {}, {}
        self.setWindowTitle(APP_NAME)
        self.resize(1120, 760)
        self.setMinimumSize(900, 600)
        self.preview = IslandWidget(cfg, media, audio, embedded=True)

        self.root = Backdrop(cfg)
        self.setCentralWidget(self.root)
        lay = QHBoxLayout(self.root)
        lay.setContentsMargins(0, 0, 0, 0); lay.setSpacing(0)
        lay.addWidget(self._build_rail())
        lay.addWidget(self._build_sidebar())
        right = QVBoxLayout(); right.setContentsMargins(0, 0, 0, 0); right.setSpacing(0)
        right.addWidget(self._build_topbar())
        self.pages = QStackedWidget(); self.pages.setObjectName("Content")
        right.addWidget(self.pages, 1)
        right.addWidget(self._build_draftbar())
        right.addWidget(self._build_statusbar())
        lay.addLayout(right, 1)

        ctx = Ctx(cfg, media, audio, notifier)
        home = Page("Главная", "Твои виджеты")
        self.dash = Dashboard(ctx)
        home.add(self.dash); home.finish()
        self._add_page("home", home)
        self._add_page("notify", pages.p_notifications(self))
        for key, _label, fn in SETTINGS:
            self._add_page(key, fn(self))

        self.fx = FxOverlay(self.root, cfg, self.pages)
        self.toasts = ToastHost(self.root, cfg)
        self.tray_msg = None
        cfg.changed.connect(self._on_cfg)
        updater.check_done.connect(self._on_checked)
        updater.progress.connect(lambda v: self.bar.setValue(v))
        updater.ready.connect(self._on_ready)
        updater.failed.connect(self._on_failed)
        notifier.posted.connect(self._on_notify)
        notifier.changed.connect(self._rebuild_quick)
        media.state_changed.connect(self._on_media)
        media.source_event.connect(lambda t: notifier.push("Источник звука скрыт", t, "info", "sources"))
        scheduler.switched.connect(self._on_profile)
        self.draft.changed.connect(lambda _k: self._draft_state())
        self._sys = QTimer(self); self._sys.timeout.connect(self._tick_sys); self._sys.start(1000)
        self._season_t = QTimer(self); self._season_t.timeout.connect(self.season_check); self._season_t.start(3600_000)
        self.apply_style()
        self.goto("home")

    # ---------------------------------------------------------------- каркас
    def _add_page(self, key, page):
        self._idx[key] = self.pages.addWidget(page)

    def _build_rail(self):
        rail = QWidget(); rail.setObjectName("Rail"); rail.setAttribute(Qt.WA_StyledBackground, True)
        rail.setFixedWidth(72)
        v = QVBoxLayout(rail); v.setContentsMargins(0, 12, 0, 12); v.setSpacing(8)
        self.rb_home = RailButton("logo", "Главная и компоненты"); self.rb_home.setChecked(True)
        self.rb_set = RailButton("gear", "Настройки")
        grp = QButtonGroup(self); grp.setExclusive(True); grp.addButton(self.rb_home); grp.addButton(self.rb_set)
        self.rb_home.clicked.connect(lambda: self.goto("home"))
        self.rb_set.clicked.connect(lambda: self.goto("appearance"))
        add = RailButton("plus", "Добавить виджет на главную", accent=T.GREEN, selectable=False)
        add.clicked.connect(lambda: (self.goto("home"), self.dash.add_menu()))
        sep = QFrame(); sep.setFixedSize(32, 2); sep.setObjectName("Divider")
        v.addWidget(self.rb_home); v.addWidget(sep, 0, Qt.AlignHCenter); v.addWidget(add); v.addStretch(1)
        v.addWidget(self.rb_set)
        return rail

    def _side_list(self, title, groups):
        w = QWidget()
        v = QVBoxLayout(w); v.setContentsMargins(0, 0, 0, 0); v.setSpacing(0)
        head = QWidget(); head.setObjectName("SidebarHeader"); head.setAttribute(Qt.WA_StyledBackground, True); head.setFixedHeight(48)
        hl = QHBoxLayout(head); hl.setContentsMargins(16, 0, 16, 0)
        t = QLabel(title); t.setObjectName("Title"); hl.addWidget(t)
        v.addWidget(head)
        body = QVBoxLayout(); body.setContentsMargins(8, 12, 8, 8); body.setSpacing(2)
        grp = QButtonGroup(w); grp.setExclusive(True)
        for gtitle, items in groups:
            s = QLabel(gtitle); s.setObjectName("Section"); s.setContentsMargins(8, 0, 0, 4); body.addWidget(s)
            for key, text in items:
                b = QPushButton(text); b.setObjectName("NavItem"); b.setCheckable(True); b.setCursor(Qt.PointingHandCursor)
                grp.addButton(b); self._nav[key] = b
                b.clicked.connect(lambda _=False, k=key: self.goto(k))
                body.addWidget(b)
        body.addStretch(1)
        v.addLayout(body, 1)
        return w

    def _build_sidebar(self):
        side = QWidget(); side.setObjectName("Sidebar"); side.setAttribute(Qt.WA_StyledBackground, True); side.setFixedWidth(250)
        v = QVBoxLayout(side); v.setContentsMargins(0, 0, 0, 0); v.setSpacing(0)
        self.side = QStackedWidget()
        self.side.addWidget(self._side_list("Isle", [("КОМПОНЕНТЫ", [("home", "Главная"), ("notify", "Центр уведомлений")])]))
        self.side.addWidget(self._side_list("Настройки", [("КАТЕГОРИИ", [(k, l) for k, l, _ in SETTINGS])]))
        v.addWidget(self.side, 1)
        panel = QWidget(); panel.setObjectName("UserPanel"); panel.setAttribute(Qt.WA_StyledBackground, True); panel.setFixedHeight(56)
        h = QHBoxLayout(panel); h.setContentsMargins(10, 0, 10, 0); h.setSpacing(10)
        av = QLabel(); av.setPixmap(make_pixmap(32)); av.setFixedSize(32, 32); h.addWidget(av)
        col = QVBoxLayout(); col.setSpacing(0)
        n = QLabel(APP_NAME); n.setObjectName("RowTitle"); col.addWidget(n)
        self.panel_status = QLabel(f"Версия {__version__}"); self.panel_status.setObjectName("Status"); col.addWidget(self.panel_status)
        h.addLayout(col, 1)
        v.addWidget(panel)
        return side

    def _build_topbar(self):
        bar = QWidget(); bar.setObjectName("TopBar"); bar.setAttribute(Qt.WA_StyledBackground, True); bar.setFixedHeight(40)
        self.topbar = bar
        h = QHBoxLayout(bar); h.setContentsMargins(16, 0, 12, 0); h.setSpacing(6)
        self.top_title = QLabel(""); self.top_title.setObjectName("Status")
        h.addWidget(self.top_title); h.addStretch(1)
        self.quick_box = QHBoxLayout(); self.quick_box.setSpacing(6)
        h.addLayout(self.quick_box)
        return bar

    def _build_draftbar(self):
        bar = QWidget(); bar.setObjectName("DraftBar"); bar.setAttribute(Qt.WA_StyledBackground, True); bar.setFixedHeight(52)
        h = QHBoxLayout(bar); h.setContentsMargins(20, 0, 16, 0); h.setSpacing(8)
        l = QLabel("Есть неприменённые изменения оформления — в предпросмотре они уже видны"); l.setObjectName("RowTitle")
        h.addWidget(l, 1)
        cancel, ok = Button("Отменить"), Button("Применить", True)
        cancel.clicked.connect(self.draft.revert); ok.clicked.connect(self.apply_draft)
        h.addWidget(cancel); h.addWidget(ok)
        self.draftbar = bar
        bar.hide()
        return bar

    def _build_statusbar(self):
        bar = QWidget(); bar.setObjectName("StatusBar"); bar.setAttribute(Qt.WA_StyledBackground, True); bar.setFixedHeight(28)
        self.statusbar = bar
        h = QHBoxLayout(bar); h.setContentsMargins(16, 0, 16, 0); h.setSpacing(14)
        self.sb_src = QLabel("Ничего не играет"); self.sb_src.setObjectName("Status")
        h.addWidget(self.sb_src); h.addWidget(Meter(self.audio)); h.addStretch(1)
        self.sb_sys = QLabel(""); self.sb_sys.setObjectName("Status")
        self.sb_theme = QLabel(""); self.sb_theme.setObjectName("Status")
        v = QLabel(f"v{__version__}"); v.setObjectName("Status")
        for w in (self.sb_sys, self.sb_theme, v):
            h.addWidget(w)
        return bar

    # ---------------------------------------------------------------- навигация
    def goto(self, key):
        if key not in self._idx:
            return
        settings = key in dict((k, 1) for k, _, _ in SETTINGS)
        self.side.setCurrentIndex(1 if settings else 0)
        (self.rb_set if settings else self.rb_home).setChecked(True)
        if key in self._nav:
            self._nav[key].setChecked(True)
        self._switch(self._idx[key])
        self.top_title.setText(self._nav[key].text().strip() if key in self._nav else "")
        self.fx.refresh_targets()

    def _switch(self, idx):
        if idx == self.pages.currentIndex():
            return
        mode = self.draft.values.get("page_anim", "fade")
        if mode != "none" and self.cfg.get("fx_transitions") and self.isVisible():
            from PySide6.QtWidgets import QLabel as L
            lab = L(self.pages)
            lab.setPixmap(self.pages.grab()); lab.setGeometry(self.pages.rect()); lab.show(); lab.raise_()
            eff = QGraphicsOpacityEffect(lab); lab.setGraphicsEffect(eff)
            ms = max(40, int(200 / max(T.SPEED, 0.1)))
            a = QPropertyAnimation(eff, b"opacity", lab); a.setDuration(ms); a.setStartValue(1.0); a.setEndValue(0.0)
            a.setEasingCurve(QEasingCurve.OutCubic)
            a.finished.connect(lab.deleteLater); a.start()
            if mode == "slide":
                b = QPropertyAnimation(lab, b"pos", lab); b.setDuration(ms); b.setStartValue(QPoint(0, 0)); b.setEndValue(QPoint(-36, 0))
                b.setEasingCurve(QEasingCurve.OutCubic); b.start()
        self.pages.setCurrentIndex(idx)

    # ---------------------------------------------------------------- стиль
    def apply_style(self):
        style = {k: self.cfg.get(k) for k in APPEAR_KEYS}
        QApplication.instance().setStyleSheet(T.apply_style(style))
        self.root.set_style(style)
        if hasattr(self, "fx"):
            self.fx.set_style(style)
        T.apply_titlebar(self)
        self._effects()
        self._rebuild_quick()
        self._statusbar_vis()
        self.sb_theme.setText(f"{THEMES.get(style['theme'], THEMES['discord'])['name']}"
                              + (f" · {self.cfg.get('active_preset')}" if self.cfg.get("active_preset") else ""))
        for w in (self.preview, self.island):
            if w is not None:
                w.update()
        self.update()

    def _effects(self):
        sh = T.SHADOW if self.cfg.get("fx_shadows") else 0
        gl = T.GLOW if self.cfg.get("fx_glow") else 0
        for w in self.findChildren(Card):
            if sh > 0:
                e = QGraphicsDropShadowEffect(w)
                e.setBlurRadius(10 + sh * 22); e.setOffset(0, 2 + sh * 4)
                c = QColor(0, 0, 0); c.setAlphaF(min(0.6, 0.15 + sh * 0.5)); e.setColor(c)
                w.setGraphicsEffect(e)
            else:
                w.setGraphicsEffect(None)
        for b in self.findChildren(QPushButton, "Primary"):
            if gl > 0:
                e = QGraphicsDropShadowEffect(b)
                e.setBlurRadius(8 + gl * 24); e.setOffset(0, 0)
                c = QColor(T.BRAND); c.setAlphaF(min(0.85, gl)); e.setColor(c)
                b.setGraphicsEffect(e)
            else:
                b.setGraphicsEffect(None)

    def apply_draft(self):
        self.draft.commit()
        self.cfg.set("active_preset", "")
        self.apply_style()
        self._draft_state()
        self.notifier.push("Оформление применено", THEMES.get(self.draft.values["theme"], THEMES["discord"])["name"], "ok")

    def _draft_state(self):
        self.draftbar.setVisible(self.draft.is_dirty())

    def apply_preset(self, name):
        vals = self.cfg.get("presets").get(name)
        if not vals:
            return
        self._lock = True
        self.cfg.set_many(vals)
        self._lock = False
        self.cfg.set("active_preset", name)
        self.draft.revert()
        self.apply_style()
        self.notifier.push("Пресет применён", name, "ok")

    def apply_island_preset(self, name):
        self._lock = True
        self.cfg.set_many(preset_values(name))
        self._lock = False

    def reset_appearance(self):
        self.draft.select_theme("discord")
        self.draft.set_many({"anim_speed": 100, "ui_scale": 100, "density": "normal", "backdrop_grad": True, "page_anim": "fade"})
        self.apply_draft()
        self.apply_island_preset("classic")

    def set_perf(self, mode):
        self._lock = True
        self.cfg.set_many({**pages.PERF[mode], "perf_mode": mode})
        self._lock = False
        self.fx.set_style(self.draft.values if False else {k: self.cfg.get(k) for k in APPEAR_KEYS})
        self.root.refresh_timer()
        self._effects()

    def reset_all(self):
        if QMessageBox.question(self, "Сбросить всё", "Вернуть ВСЕ настройки к состоянию после установки?\nПресеты и профили будут удалены.") != QMessageBox.Yes:
            return
        self.cfg.reset([k for k in DEFAULTS if k not in ("src_known",)])
        self.draft.revert()
        self.apply_style()
        self.notifier.push("Настройки сброшены", "", "info")

    def season_check(self):
        if not self.cfg.get("auto_season"):
            return
        tid = SEASON[time.localtime().tm_mon]
        if self.cfg.get("theme") != tid:
            self.draft.select_theme(tid)
            self.draft.commit()
            self.apply_style()
            self.notifier.push("Тема по времени года", THEMES[tid]["name"], "info")

    def set_mode(self, adv):
        self.draft.set("mode", "advanced" if adv else "standard")
        self.cfg.set("mode", "advanced" if adv else "standard")
        self.apply_style()

    # ---------------------------------------------------------------- реакции
    def _on_cfg(self, key):
        if not self._lock:
            if key in ("isl_bg", "isl_bg_alpha", "isl_border_mode", "isl_glow", "isl_radius", "isl_cover", "isl_wave",
                       "isl_show_cover", "isl_show_artist", "isl_show_source", "isl_show_progress", "isl_show_times",
                       "isl_show_title_collapsed", "isl_btn_prev", "isl_btn_next", "isl_btn_size", "wave_color") \
                    and self.cfg.get("isl_preset") != "custom":
                self.cfg.set("isl_preset", "custom")
            if key in pages.PERF["max"] and key != "perf_mode" and self.cfg.get("perf_mode") != "custom":
                self.cfg.set("perf_mode", "custom")
        if key in ("fx_shadows", "fx_glow"):
            self._effects()
        if key in ("fx_backdrop_anim", "fps_ui", "perf_pause_inactive"):
            self.root.refresh_timer()
            self.fx.set_style({k: self.cfg.get(k) for k in APPEAR_KEYS})
        if key in ("quick_actions", "topbar", "island_enabled", "fx_particles", "perf_mode", "mode", "theme"):
            self._rebuild_quick()
        if key == "statusbar":
            self._statusbar_vis()
        if key == "widgets":
            QTimer.singleShot(50, lambda: (self._effects(), self.fx.refresh_targets()))
        if key == "island_enabled" and self.island is not None and self.cfg.get(key) is False:
            pass

    def _on_notify(self, it):
        if self.isVisible() and not self.isMinimized():
            self.toasts.show_toast(it)
        elif self.tray_msg and self.cfg.get("notify_toasts"):
            self.tray_msg(it["title"], it.get("text", ""))

    def _on_profile(self, profile, preset):
        self.apply_preset(preset)
        self.notifier.push(f"Профиль «{profile}»", f"Применён пресет «{preset}»", "info", "profiles")

    def _on_media(self, st):
        if st.has_session:
            self.sb_src.setText(f"{'▶' if st.playing else '❚❚'}  {st.source} — {st.title}"[:70])
        else:
            self.sb_src.setText("Ничего не играет")

    def _tick_sys(self):
        if self.statusbar.isVisible():
            self.sb_sys.setText(f"CPU {sysinfo.cpu_percent():.0f}%   RAM {sysinfo.ram_percent():.0f}%")

    def _statusbar_vis(self):
        m = self.cfg.get("statusbar")
        self.statusbar.setVisible(m == "on" or (m == "auto" and T.ADVANCED))

    # ---------------------------------------------------------------- быстрые кнопки
    def _rebuild_quick(self):
        self.topbar.setVisible(bool(self.cfg.get("topbar")))
        while self.quick_box.count():
            w = self.quick_box.takeAt(0).widget()
            if w:
                w.deleteLater()
        cfg = self.cfg
        n = self.notifier.unread()
        defs = {
            "notify": (f"Уведомления{f' ({n})' if n else ''}", n > 0, lambda: self.goto("notify")),
            "mode": ("Advanced", cfg.get("mode") == "advanced", lambda: self.set_mode(cfg.get("mode") != "advanced")),
            "island": ("Островок", bool(cfg.get("island_enabled")), lambda: cfg.set("island_enabled", not cfg.get("island_enabled"))),
            "effects": ("Эффекты", bool(cfg.get("fx_particles")) and bool(cfg.get("fx_backdrop_anim")),
                        lambda: cfg.set_many({"fx_particles": not cfg.get("fx_particles"), "fx_backdrop_anim": not cfg.get("fx_backdrop_anim")}
                                             if cfg.get("fx_particles") == cfg.get("fx_backdrop_anim") else {"fx_particles": True, "fx_backdrop_anim": True})),
            "theme": (f"Тема: {THEMES.get(cfg.get('theme'), THEMES['discord'])['name']} ›", False, self._next_theme),
            "perf": ({"max": "Макс.", "balanced": "Баланс", "eco": "Эконом.", "min": "Мин.", "custom": "Своя"}.get(cfg.get("perf_mode"), "") + " · режим",
                     False, self._next_perf),
        }
        for key in cfg.get("quick_actions"):
            if key not in defs:
                continue
            text, checked, fn = defs[key]
            b = QPushButton(text); b.setObjectName("QuickChip"); b.setCheckable(True); b.setChecked(checked)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, f=fn: f())
            self.quick_box.addWidget(b)

    def _next_theme(self):
        cur = self.cfg.get("theme")
        nxt = ORDER[(ORDER.index(cur) + 1) % len(ORDER)] if cur in ORDER else ORDER[0]
        self.draft.select_theme(nxt)
        self.apply_draft()

    def _next_perf(self):
        order = ["max", "balanced", "eco", "min"]
        cur = self.cfg.get("perf_mode")
        self.set_perf(order[(order.index(cur) + 1) % 4] if cur in order else "balanced")

    # ---------------------------------------------------------------- обновления
    def build_update_card(self, card):
        card.add_row("Установленная версия", None, QLabel(__version__))
        from .kit import r_toggle
        r_toggle(card, self.cfg, "check_updates", "Проверять при запуске", "Тихо, без окон — только уведомление")
        box = QWidget(); v = QVBoxLayout(box); v.setContentsMargins(16, 14, 16, 14); v.setSpacing(10)
        self.lbl_status = QLabel("Ещё не проверялось"); self.lbl_status.setObjectName("RowTitle"); v.addWidget(self.lbl_status)
        self.lbl_notes = QLabel(""); self.lbl_notes.setObjectName("RowDesc"); self.lbl_notes.setWordWrap(True); self.lbl_notes.hide(); v.addWidget(self.lbl_notes)
        self.bar = QProgressBar(); self.bar.setRange(0, 100); self.bar.setTextVisible(False); self.bar.hide(); v.addWidget(self.bar)
        r = QHBoxLayout(); r.setSpacing(8)
        self.btn_check = Button("Проверить обновления"); self.btn_check.clicked.connect(lambda: self.check_updates())
        self.btn_install = Button("Скачать и установить", True); self.btn_install.hide(); self.btn_install.clicked.connect(self._install)
        r.addWidget(self.btn_check); r.addWidget(self.btn_install); r.addStretch(1)
        v.addLayout(r)
        card.add_widget(box)

    def check_updates(self, silent=False):
        self._silent = silent
        self.btn_check.setEnabled(False)
        self.lbl_status.setText("Проверяю…")
        self.updater.check(self.cfg.get("update_repo") or GITHUB_REPO)

    def _on_checked(self, info, err):
        self.btn_check.setEnabled(True)
        if err:
            self.lbl_status.setText(err)
            return
        if info is None:
            self.lbl_status.setText("У тебя последняя версия")
            self.btn_install.hide(); self.lbl_notes.hide()
            return
        self._info = info
        self.lbl_status.setText(f"Доступна версия {info.version}")
        self.panel_status.setObjectName("Ok"); self.panel_status.style().unpolish(self.panel_status); self.panel_status.style().polish(self.panel_status)
        self.panel_status.setText(f"Доступно обновление {info.version}")
        if info.notes:
            self.lbl_notes.setText(info.notes[:600]); self.lbl_notes.show()
        self.btn_install.show()
        self.notifier.push("Доступно обновление", f"Версия {info.version}. Настройки → Дополнительные", "ok", "updates")
        if self._silent:
            self.update_available.emit(info.version)

    def _install(self):
        if not self._info:
            return
        self.btn_install.setEnabled(False); self.btn_check.setEnabled(False)
        self.bar.setValue(0); self.bar.show()
        self.lbl_status.setText("Скачиваю обновление…")
        self.updater.download(self._info)

    def _on_ready(self, path):
        self.lbl_status.setText("Устанавливаю и перезапускаюсь…")
        self.quitting = True
        Updater.install(path)
        QApplication.quit()

    def _on_failed(self, msg):
        self.lbl_status.setText(msg)
        self.bar.hide(); self.btn_install.setEnabled(True); self.btn_check.setEnabled(True)

    def open_data(self):
        try:
            os.startfile(str(data_dir()))  # type: ignore[attr-defined]
        except Exception:
            pass

    # ---------------------------------------------------------------- окно
    def show_window(self):
        self.showNormal(); self.raise_(); self.activateWindow()

    def quit_app(self):
        self.quitting = True
        QApplication.quit()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        for w in (self.fx, self.toasts):
            w.setGeometry(self.root.rect()); w.raise_()

    def showEvent(self, e):
        if not self._dark_done:
            T.apply_titlebar(self)
            self._dark_done = True
        QTimer.singleShot(0, self.root.refresh_timer)
        super().showEvent(e)

    def changeEvent(self, e):
        super().changeEvent(e)
        if e.type() in (e.Type.ActivationChange, e.Type.WindowStateChange):
            self.root.refresh_timer()

    def hideEvent(self, e):
        self.root.refresh_timer()
        super().hideEvent(e)

    def closeEvent(self, e):
        if self.quitting or not self.cfg.get("close_to_tray") or not QSystemTrayIcon.isSystemTrayAvailable():
            self.quitting = True
            QApplication.quit()
            e.accept()
        else:
            e.ignore()
            self.hide()
