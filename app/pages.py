"""Страницы настроек (12 категорий) + центр уведомлений."""
import time
from datetime import datetime

from PySide6.QtCore import QObject, QTime, Qt, Signal
from PySide6.QtWidgets import (QCheckBox, QFileDialog, QFrame, QGridLayout, QHBoxLayout, QInputDialog, QKeySequenceEdit,
                               QLabel, QListWidget, QMessageBox, QTimeEdit, QVBoxLayout, QWidget)

from . import appearance, theme as T
from .config import APPEAR_KEYS, DEFAULTS, ISLAND_KEYS
from .decor import CORNERS, DECOR, PATTERNS
from .dock import _taskbar_info  # noqa: F401  (проверка доступности)
from .effects import FX
from .hotkeys import ACTIONS, parse
from .island import PRESETS
from .kit import (Page, StylePreview, ThemeCard, combo, r_button, r_color, r_combo, r_seg, r_slider, r_toggle)
from .themes import ORDER, THEMES, PL, DC
from .widgets import Button, Card, Segmented, Toggle

PERF = {
    "max": dict(fps_ui=60, fps_island=60, fx_shadows=True, fx_glow=True, fx_particles=True, fx_backdrop_anim=True, fx_transitions=True),
    "balanced": dict(fps_ui=30, fps_island=60, fx_shadows=True, fx_glow=True, fx_particles=True, fx_backdrop_anim=True, fx_transitions=True),
    "eco": dict(fps_ui=20, fps_island=30, fx_shadows=False, fx_glow=False, fx_particles=True, fx_backdrop_anim=False, fx_transitions=True),
    "min": dict(fps_ui=15, fps_island=30, fx_shadows=False, fx_glow=False, fx_particles=False, fx_backdrop_anim=False, fx_transitions=False),
}
QUICK = [("notify", "Уведомления"), ("mode", "Режим Standard / Advanced"), ("island", "Островок вкл / выкл"),
         ("effects", "Эффекты вкл / выкл"), ("theme", "Следующая тема"), ("perf", "Режим производительности")]


class ItemStore(QObject):
    """Поле одного элемента списка (слой узора, декор, профиль) как обычное хранилище для строк настроек."""
    changed = Signal(str)

    def __init__(self, store, key, idx):
        super().__init__()
        self.store, self.key, self.idx = store, key, idx

    def get(self, k): return self.store.get(self.key)[self.idx].get(k, "")

    def set(self, k, v):
        lst = self.store.get(self.key)
        if 0 <= self.idx < len(lst) and lst[self.idx].get(k) != v:
            lst[self.idx][k] = v
            self.store.set(self.key, lst)
            self.changed.emit(k)


class MemberStore(QObject):
    """Флажок «значение входит в список» как хранилище bool."""
    changed = Signal(str)

    def __init__(self, cfg, key, value, order):
        super().__init__()
        self.cfg, self.key, self.value, self.order = cfg, key, value, order

    def get(self, _k): return self.value in self.cfg.get(self.key)

    def set(self, _k, on):
        cur = set(self.cfg.get(self.key))
        (cur.add if on else cur.discard)(self.value)
        self.cfg.set(self.key, [x for x in self.order if x in cur])


def _clear(layout):
    while layout.count():
        it = layout.takeAt(0)
        w = it.widget()
        if w is not None:
            w.deleteLater()
        elif it.layout() is not None:
            _clear(it.layout())


def _eff(draft, key):
    return lambda: T.palette(draft.values)[key]


# ============================================================================ 1. Внешний вид
def p_appearance(win):
    cfg, d = win.cfg, win.draft
    pg = Page("Внешний вид", "Общий характер интерфейса")
    pg.section("Предпросмотр")
    pg.add(StylePreview(d))
    pg.section("Режим интерфейса")
    c = pg.card()
    r_seg(c, d, "mode", [("standard", "Standard"), ("advanced", "Advanced")], "Режим",
          "Standard — чисто и спокойно. Advanced — «технические» уголки на карточках, нумерация разделов, "
          "строка состояния внизу и дополнительные индикаторы.")
    pg.section("Размеры")
    c = pg.card()
    r_slider(c, d, "ui_scale", 80, 140, "Размер элементов", "Масштабирует шрифты и отступы всего интерфейса")
    r_seg(c, d, "density", [("compact", "Компактная"), ("normal", "Обычная"), ("cozy", "Свободная")], "Плотность",
          "Расстояние между элементами и высота кнопок")
    pg.section("Фон")
    c = pg.card()
    r_toggle(c, d, "backdrop_grad", "Градиент темы на фоне", "Если выключить, фон станет однотонным")
    pg.finish()
    return pg


# ============================================================================ 2. Темы
def p_themes(win):
    cfg, d = win.cfg, win.draft
    pg = Page("Темы оформления", "Выбери атмосферу — потом можно подкрутить любую мелочь")
    pg.section("Предпросмотр")
    pg.add(StylePreview(d))
    pg.section("Галерея тем")
    grid = QGridLayout(); grid.setSpacing(10)
    box = QWidget(); box.setLayout(grid)
    for i, tid in enumerate(ORDER):
        grid.addWidget(ThemeCard(tid, d), i // 2, i % 2)
    pg.add(box)
    pg.section("Автоматически")
    c = pg.card()
    r_toggle(c, cfg, "auto_season", "Тема по времени года",
             "Зимой — Winter, весной — Spring, летом — Summer, осенью — Autumn, в октябре — Halloween. Применяется при запуске.")
    note = QLabel("Выбор темы подтягивает её узоры, декор и эффекты. Всё это можно изменить на следующих страницах. "
                  "Изменения вступят в силу после нажатия «Применить» внизу окна.")
    note.setObjectName("RowDesc"); note.setWordWrap(True)
    pg.add(note)
    pg.finish()
    return pg


# ============================================================================ 3. Узоры и декор
def _list_editor(pg, d, key, title, add_text, max_n, make_new, build_rows):
    pg.section(title)
    box = QWidget(); v = QVBoxLayout(box); v.setContentsMargins(0, 0, 0, 0); v.setSpacing(8)
    pg.add(box)
    add = Button(add_text, True)
    pg.add(add)

    def rebuild():
        _clear(v)
        items = d.get(key)
        for i in range(len(items)):
            card = Card()
            build_rows(card, ItemStore(d, key, i), i, remove=lambda _=False, idx=i: remove(idx))
            v.addWidget(card)
        add.setEnabled(len(items) < max_n)
        add.setText(add_text if len(items) < max_n else f"Максимум: {max_n}")

    def remove(idx):
        items = d.get(key); items.pop(idx); d.set(key, items); rebuild()

    def add_new():
        items = d.get(key)
        if len(items) < max_n:
            items.append(make_new()); d.set(key, items); rebuild()
    add.clicked.connect(add_new)
    d.changed.connect(lambda k: rebuild() if k == key and not getattr(pg, "_busy", False) else None)
    rebuild()


def p_patterns(win):
    d = win.draft
    pg = Page("Фоновые узоры", "Слои узоров и декоративные элементы")
    pg.section("Предпросмотр")
    pg.add(StylePreview(d))
    pat_opts = [(k, v) for k, v in PATTERNS.items()]

    def rows_pat(card, st, i, remove):
        r_combo(card, st, "id", pat_opts, f"Слой {i + 1}: узор", "Слои накладываются друг на друга — так узоры комбинируются")
        r_slider(card, st, "opacity", 0, 100, "Интенсивность", "Насколько заметен узор. Он всегда остаётся приглушённым, чтобы не мешать тексту")
        r_slider(card, st, "scale", 40, 250, "Масштаб")
        r_color(card, st, "color", "Цвет узора", "Независимо от цвета темы", _eff(d, "accent"))
        r_toggle(card, st, "anim", "Анимация", "Узор медленно дрейфует. Отключается в «Производительности»")
        r_slider(card, st, "dx", -200, 200, "Сдвиг по горизонтали", "", " px")
        r_slider(card, st, "dy", -200, 200, "Сдвиг по вертикали", "", " px")
        r_button(card, "Убрать этот слой", "", "Удалить", remove, "Danger")

    _list_editor(pg, d, "patterns", "Узоры (до 3 слоёв)", "Добавить слой узора", 3, lambda: PL("grid", 30), rows_pat)
    dec_opts = [(k, v[0]) for k, v in DECOR.items()]

    def rows_dec(card, st, i, remove):
        r_combo(card, st, "id", dec_opts, f"Элемент {i + 1}", "Декор рисуется поверх интерфейса в выбранном углу")
        r_combo(card, st, "corner", CORNERS, "Расположение")
        r_slider(card, st, "scale", 40, 300, "Размер")
        r_slider(card, st, "opacity", 10, 100, "Прозрачность")
        r_color(card, st, "color", "Одноцветная заливка", "Пусто — натуральные цвета элемента", lambda: "#ffffff", "Натуральный")
        r_button(card, "Убрать этот элемент", "", "Удалить", remove, "Danger")

    _list_editor(pg, d, "decor", "Библиотека декора (до 8 элементов)", "Добавить декоративный элемент", 8, lambda: DC("cobweb", "tl"), rows_dec)
    pg.finish()
    return pg


# ============================================================================ 4. Цвета и эффекты
def p_colors(win):
    d = win.draft
    pg = Page("Цвета и эффекты", "Палитра, прозрачность, скругления, свечение, падающие частицы")
    pg.section("Предпросмотр")
    pg.add(StylePreview(d))
    pg.section("Палитра")
    c = pg.card()
    r_color(c, d, "c_accent", "Цвет акцентов", "Кнопки, переключатели, выделение. Пусто — как в теме", _eff(d, "accent"))
    r_color(c, d, "c_text", "Цвет текста", "Основной цвет надписей", _eff(d, "head"))
    r_color(c, d, "c_bg", "Цвет фона", "Остальные оттенки подбираются автоматически", _eff(d, "bg1"))
    pg.section("Форма и материал")
    c = pg.card()
    r_slider(c, d, "panel_alpha", 30, 100, "Прозрачность панелей", "Чем ниже, тем сильнее сквозь панели виден фон и узоры")
    r_slider(c, d, "radius", 0, 20, "Скругление углов", "", " px")
    r_slider(c, d, "border", 0, 3, "Толщина границ", "", " px")
    r_slider(c, d, "shadow", 0, 100, "Тени карточек")
    r_slider(c, d, "glow", 0, 100, "Свечение акцента", "Подсветка верхней кромки карточек, рамок и кнопок")
    pg.section("Падающие частицы")
    c = pg.card()
    r_combo(c, d, "fall", list(FX.items()), "Эффект", "Лёгкие частицы поверх окна. Отлетают от курсора при движении мыши")
    r_slider(c, d, "fall_amount", 10, 100, "Количество")
    r_toggle(c, d, "caps", "Сугробы на кнопках", "Снег лежит на кнопках, карточках и островке")
    pg.finish()
    return pg


# ============================================================================ 5. Анимации
def p_anim(win):
    cfg, d = win.cfg, win.draft
    pg = Page("Анимации", "Скорость и стиль переходов")
    c = pg.card()
    r_slider(c, d, "anim_speed", 25, 200, "Скорость анимаций", "Переключатели, кнопки слева, переходы между страницами и частицы")
    r_seg(c, d, "page_anim", [("none", "Нет"), ("fade", "Плавно"), ("slide", "Сдвиг")], "Переход между страницами")
    r_toggle(c, cfg, "fx_transitions", "Анимировать переходы", "Выключи, если страницы открываются с задержкой")
    n = QLabel("Анимация появления островка и его раскрытия настраивается в разделе «Music Island».")
    n.setObjectName("RowDesc"); n.setWordWrap(True)
    pg.add(n)
    pg.finish()
    return pg


# ============================================================================ 6. Music Island
def p_island(win):
    cfg = win.cfg
    pg = Page("Music Island", "Внешний вид и поведение островка. Изменения видны сразу")
    pg.section("Предпросмотр")
    frame = QFrame(); frame.setObjectName("Preview")
    fl = QHBoxLayout(frame); fl.addStretch(); fl.addWidget(win.preview); fl.addStretch()
    pg.add(frame)
    def fit(*_):
        frame.setFixedHeight(win.preview.height() + 30)
    fit(); cfg.changed.connect(lambda k: fit() if k.startswith("isl_") else None)
    pg.section("Пресеты внешнего вида")
    seg = Segmented([(k, v[0]) for k, v in PRESETS.items()], cfg.get("isl_preset"))
    seg.changed.connect(win.apply_island_preset)
    cfg.changed.connect(lambda k: seg.set_value(cfg.get("isl_preset")) if k == "isl_preset" else None)
    pg.add(seg)
    custom = QLabel("Параметры изменены вручную. Выбери пресет, чтобы вернуться к готовому оформлению.")
    custom.setObjectName("RowDesc"); custom.setWordWrap(True)
    custom.setVisible(cfg.get("isl_preset") == "custom")
    cfg.changed.connect(lambda k: custom.setVisible(cfg.get("isl_preset") == "custom") if k == "isl_preset" else None)
    pg.add(custom)
    pg.section("Вид")
    c = pg.card()
    r_color(c, cfg, "isl_bg", "Цвет фона островка", "Пусто — тёмный по умолчанию", lambda: "#111214", "По умолчанию")
    r_slider(c, cfg, "isl_bg_alpha", 10, 100, "Прозрачность фона")
    r_seg(c, cfg, "isl_border_mode", [("none", "Нет"), ("subtle", "Тонкая"), ("soft", "Светлая"), ("accent", "Акцент")], "Рамка")
    r_slider(c, cfg, "isl_glow", 0, 100, "Свечение вокруг")
    r_slider(c, cfg, "isl_radius", 8, 34, "Скругление (раскрытый)", "", " px")
    r_seg(c, cfg, "isl_cover", [("rounded", "Скруглённая"), ("circle", "Круг"), ("square", "Квадрат"), ("vinyl", "Винил")], "Форма обложки",
          "«Винил» — вращающаяся пластинка, пока играет музыка")
    r_seg(c, cfg, "isl_wave", [("bars", "Столбики"), ("wave", "Волна"), ("dots", "Точки"), ("line", "Линия"), ("none", "Нет")], "Визуализация звука")
    r_seg(c, cfg, "wave_color", [("cover", "Из обложки"), ("theme", "Из темы"), ("custom", "Свой")], "Цвет визуализации")
    r_color(c, cfg, "wave_custom", "Свой цвет визуализации", "Работает при выборе «Свой»", lambda: cfg.get("wave_custom"))
    r_slider(c, cfg, "wave_sensitivity", 50, 250, "Чувствительность волны", "Выше — волна сильнее реагирует на звук")
    pg.section("Что показывать")
    c = pg.card()
    r_toggle(c, cfg, "isl_show_cover", "Обложка")
    r_toggle(c, cfg, "isl_show_artist", "Исполнитель")
    r_toggle(c, cfg, "isl_show_source", "Источник (приложение)", "Название плеера. Если источников несколько — по клику можно переключаться")
    r_toggle(c, cfg, "isl_show_progress", "Полоса прогресса")
    r_toggle(c, cfg, "isl_show_times", "Время трека", "Слева и справа от полосы прогресса")
    r_toggle(c, cfg, "isl_show_title_collapsed", "Название в свёрнутом виде", "Островок станет шире, но название будет видно всегда")
    pg.section("Кнопки управления")
    c = pg.card()
    r_toggle(c, cfg, "isl_btn_prev", "Кнопка «Назад»")
    r_toggle(c, cfg, "isl_btn_next", "Кнопка «Вперёд»")
    r_seg(c, cfg, "isl_btn_size", [("s", "Малые"), ("m", "Средние"), ("l", "Крупные")], "Размер кнопок", "Кнопка паузы показывается всегда")
    pg.section("Поведение")
    c = pg.card()
    r_seg(c, cfg, "isl_layout", [("auto", "Авто"), ("compact", "Компактный"), ("expanded", "Расширенный")], "Режим отображения",
          "Авто — раскрывается при наведении. Компактный — всегда свёрнут. Расширенный — всегда раскрыт")
    r_toggle(c, cfg, "expand_on_hover", "Раскрывать при наведении", "Если выключено — раскрытие по клику")
    r_toggle(c, cfg, "expand_on_track", "Раскрывать при смене трека")
    r_combo(c, cfg, "isl_idle", [("hide", "Скрывать островок"), ("placeholder", "Показывать «Ничего не играет»"), ("last", "Оставлять последний трек")],
            "Когда ничего не играет")
    r_toggle(c, cfg, "island_enabled", "Показывать островок", "Плавающая панель на рабочем столе")
    r_toggle(c, cfg, "always_on_top", "Поверх всех окон")
    r_toggle(c, cfg, "dock_to_taskbar", "Прилипать к панели задач", "Перетащи островок на панель — он встанет в неё и будет раскрываться вверх. Работает и с автоскрытием")
    pg.section("Анимация появления")
    c = pg.card()
    r_seg(c, cfg, "isl_anim", [("none", "Нет"), ("fade", "Плавно"), ("slide", "Сдвиг"), ("pop", "Всплытие")], "Эффект")
    r_slider(c, cfg, "isl_anim_ms", 80, 800, "Длительность", "", " мс")
    pg.section("Размер и положение")
    c = pg.card()
    r_slider(c, cfg, "island_scale", 80, 140, "Размер островка")
    row = QWidget(); hl = QHBoxLayout(row); hl.setContentsMargins(0, 0, 0, 0); hl.setSpacing(6)
    for code, text in (("tl", "↖"), ("tc", "↑"), ("tr", "↗"), ("bl", "↙"), ("bc", "↓"), ("br", "↘")):
        b = Button(text); b.setFixedWidth(40); b.setToolTip({"t": "Сверху", "b": "Снизу"}[code[0]] + " " + {"l": "слева", "c": "по центру", "r": "справа"}[code[1]])
        b.clicked.connect(lambda _=False, a=code: win.island.place_anchor(a))
        hl.addWidget(b)
    c.add_row("Быстрое положение", "Углы и края экрана. Можно и просто перетащить островок мышью", row)
    r_button(c, "Положение по умолчанию", "Вернуть наверх по центру и отстыковать от панели задач", "Сбросить", lambda: win.island.reset_position())
    pg.finish()
    return pg


# ============================================================================ 7. Источники воспроизведения
def p_sources(win):
    cfg, media = win.cfg, win.media
    pg = Page("Источники воспроизведения", "Какие приложения могут появляться на островке")
    pg.section("Режим фильтрации")
    c = pg.card()
    r_seg(c, cfg, "src_mode", [("auto", "Умный"), ("whitelist", "Только разрешённые"), ("blacklist", "Только чёрный список")], "Режим",
          "Умный: скрывает мессенджеры, голосовые сообщения и короткие звуки. Только разрешённые: белый список. "
          "Только чёрный список: показывать всё, кроме скрытых приложений.")
    r_toggle(c, cfg, "src_title_filter", "Скрывать «голосовые сообщения» по названию", "Распознаёт «Voice message», «Голосовое сообщение» и похожие")
    r_slider(c, cfg, "src_min_dur", 0, 180, "Звуки короче этого не считаются музыкой", "0 — не фильтровать по длительности. Так отсеиваются уведомления и короткие записи", " с")
    pg.section("Обнаруженные приложения")
    box = QWidget(); bv = QVBoxLayout(box); bv.setContentsMargins(0, 0, 0, 0); bv.setSpacing(8)
    pg.add(box)
    hint = QLabel("Список запоминается: приложение остаётся здесь, даже когда оно не запущено. "
                  "«Авто» — решает режим выше, «Разрешить» — всегда показывать, «Скрыть» — никогда.")
    hint.setObjectName("RowDesc"); hint.setWordWrap(True); pg.add(hint)
    state = {"infos": {}}

    def rule(key):
        return "block" if key in cfg.get("src_block") else ("allow" if key in cfg.get("src_allow") else "auto")

    def setrule(key, r):
        a, b = [x for x in cfg.get("src_allow") if x != key], [x for x in cfg.get("src_block") if x != key]
        (a if r == "allow" else b if r == "block" else []).append(key) if r != "auto" else None
        cfg.set_many({"src_allow": a, "src_block": b})

    def rebuild(*_):
        _clear(bv)
        known = cfg.get("src_known")
        if not known:
            l = QLabel("Пока ничего не обнаружено. Запусти музыку или видео — приложение появится здесь.")
            l.setObjectName("RowDesc"); l.setWordWrap(True); bv.addWidget(l)
        card = Card()
        for key, name in sorted(known.items(), key=lambda kv: kv[1].lower()):
            info = state["infos"].get(key)
            if info is None:
                desc = "Сейчас не запущено"
            else:
                s = ("играет" if info.playing else "пауза") + (f" · {info.title}" if info.title else "")
                tag = {"ok": "", "blocked": f"  —  скрыт: {info.reason.lower()}", "filtered": f"  —  скрыт: {info.reason.lower()}"}[info.verdict]
                desc = s + tag
            seg = Segmented([("auto", "Авто"), ("allow", "Разрешить"), ("block", "Скрыть")], rule(key))
            seg.changed.connect(lambda r, k=key: setrule(k, r))
            card.add_row(name, desc, seg)
        if known:
            bv.addWidget(card)

    def on_sources(infos):
        state["infos"] = {i.key: i for i in infos}
        rebuild()
    media.sources_changed.connect(on_sources)
    cfg.changed.connect(lambda k: rebuild() if k == "src_known" else None)
    rebuild()
    pg.section("Если играют несколько источников")
    c = pg.card()
    r_seg(c, cfg, "src_policy", [("stay", "Не перебивать"), ("latest", "Последний"), ("priority", "По приоритету")], "Какой источник показывать",
          "Не перебивать — пока играет текущий, остаёмся на нём. Последний — переключаться на только что запущенный. "
          "По приоритету — выше в списке ниже.")
    r_toggle(c, cfg, "src_badge", "Счётчик источников на островке", "Кружок с числом на обложке. Клик по названию приложения на островке переключает источник вручную")
    pg.section("Приоритет приложений")
    pbox = QFrame(); pbox.setObjectName("Card")
    c = Card()
    lst = QListWidget(); lst.setMinimumHeight(130); lst.setMaximumHeight(190)
    btns = QWidget(); bl = QHBoxLayout(btns); bl.setContentsMargins(16, 4, 16, 12)
    up, down = Button("Выше"), Button("Ниже")
    bl.addWidget(up); bl.addWidget(down); bl.addStretch(1)
    wrap = QWidget(); wl = QVBoxLayout(wrap); wl.setContentsMargins(10, 10, 10, 0); wl.addWidget(lst)
    c.add_widget(wrap); c.add_widget(btns)
    pg.add(c)

    def order():
        known, prio = cfg.get("src_known"), cfg.get("src_priority")
        keys = [k for k in prio if k in known] + [k for k in sorted(known, key=lambda k: known[k].lower()) if k not in prio]
        return keys

    def fill(sel=None):
        lst.clear()
        known = cfg.get("src_known")
        for k in order():
            from PySide6.QtWidgets import QListWidgetItem
            it = QListWidgetItem(known[k]); it.setData(Qt.UserRole, k); lst.addItem(it)
        if sel is not None:
            lst.setCurrentRow(sel)

    def move(d):
        r = lst.currentRow()
        keys = order()
        if 0 <= r < len(keys) and 0 <= r + d < len(keys):
            keys.insert(r + d, keys.pop(r))
            cfg.set("src_priority", keys)
            fill(r + d)
    up.clicked.connect(lambda: move(-1)); down.clicked.connect(lambda: move(1))
    cfg.changed.connect(lambda k: fill(lst.currentRow()) if k == "src_known" else None)
    fill()
    n = QLabel("Ограничение: Windows не отличает голосовое сообщение в браузере (например, Telegram Web) от обычного видео — "
               "такое можно скрыть только фильтром по названию и длительности или правилом «Скрыть» для всего браузера.")
    n.setObjectName("RowDesc"); n.setWordWrap(True); pg.add(n)
    pg.finish()
    return pg


# ============================================================================ 8. Виджеты
def p_widgets(win):
    from .dash import WIDGETS
    cfg = win.cfg
    pg = Page("Виджеты", "Что показывать на главной странице")
    pg.section("Библиотека")
    c = pg.card()

    class Has(QObject):
        changed = Signal(str)
        def __init__(s, tid): super().__init__(); s.tid = tid
        def get(s, _k): return any(w["type"] == s.tid for w in cfg.get("widgets"))
        def set(s, _k, on):
            ws = [w for w in cfg.get("widgets") if w["type"] != s.tid]
            if on:
                ws.append({"type": s.tid, "size": "l" if s.tid in ("now", "notes") else "s"})
            cfg.set("widgets", ws)
    for tid, (name, _cls) in WIDGETS.items():
        st = Has(tid)
        t = r_toggle(c, st, "x", name)
        cfg.changed.connect(lambda k, t=t, s=st: (t.blockSignals(True), t.setChecked(s.get("x")), t.blockSignals(False), t._on_toggled(t.isChecked())) if k == "widgets" and t.isChecked() != s.get("x") else None)
    pg.section("Параметры")
    c = pg.card()
    r_toggle(c, cfg, "w_clock_24", "Часы: 24-часовой формат")
    r_toggle(c, cfg, "w_clock_sec", "Часы: показывать секунды")
    r_slider(c, cfg, "w_timer_min", 1, 240, "Таймер: длительность по умолчанию", "", " мин")
    pg.section("Расположение")
    c = pg.card()
    r_button(c, "Порядок и размер виджетов", "Стрелки, размер S/L и удаление — на главной странице, кнопка «Изменить расположение»", "Открыть главную", lambda: win.goto("home"))
    r_button(c, "Вернуть набор по умолчанию", "", "Сбросить", lambda: cfg.set("widgets", DEFAULTS["widgets"]))
    pg.finish()
    return pg


# ============================================================================ 9. Панели и управление
def p_panels(win):
    cfg = win.cfg
    pg = Page("Панели и элементы управления", "Быстрый доступ и горячие клавиши")
    pg.section("Панели")
    c = pg.card()
    r_toggle(c, cfg, "topbar", "Верхняя панель быстрого доступа", "Полоса с кнопками-переключателями над страницей")
    r_seg(c, cfg, "statusbar", [("auto", "Авто"), ("on", "Всегда"), ("off", "Нет")], "Нижняя строка состояния",
          "Источник, уровень звука, нагрузка системы, пресет. «Авто» — только в режиме Advanced")
    pg.section("Кнопки быстрого доступа")
    c = pg.card()
    order = [k for k, _ in QUICK]
    for key, label in QUICK:
        r_toggle(c, MemberStore(cfg, "quick_actions", key, order), "x", label)
    pg.section("Горячие клавиши (работают во всей системе)")
    c = pg.card()
    r_toggle(c, cfg, "hotkeys_on", "Включить горячие клавиши")
    for action, label in ACTIONS:
        ed = QKeySequenceEdit()
        ed.setMaximumSequenceLength(1)
        ed.setKeySequence(cfg.get("hotkeys").get(action, ""))
        clear = Button("Очистить")
        box = QWidget(); hl = QHBoxLayout(box); hl.setContentsMargins(0, 0, 0, 0); hl.addWidget(ed); hl.addWidget(clear)

        def changed(seq, a=action, e=ed, lab=label):
            text = seq.toString()
            if text and parse(text) is None:
                win.notifier.push("Сочетание не поддерживается", f"«{text}» нельзя назначить: «{lab}»", "warn")
                e.clear(); text = ""
            hk = cfg.get("hotkeys"); hk[a] = text; cfg.set("hotkeys", hk)
        ed.keySequenceChanged.connect(changed)
        clear.clicked.connect(ed.clear)
        c.add_row(label, "Нажми сочетание клавиш в поле" if action == "play" else "", box)
    n = QLabel("Нужна хотя бы одна клавиша-модификатор (Ctrl, Alt, Shift или Win) либо отдельная клавиша F1–F24 или мультимедийная.")
    n.setObjectName("RowDesc"); n.setWordWrap(True); pg.add(n)
    pg.finish()
    return pg


# ============================================================================ 10. Профили и пресеты
def p_profiles(win):
    cfg, d = win.cfg, win.draft
    pg = Page("Профили и пресеты", "Сохраняй оформление и переключай его автоматически")
    pg.section("Мои пресеты")
    c = pg.card()
    names = lambda: [(n, n) for n in sorted(cfg.get("presets"))]
    holder = {"combo": None}
    box = QWidget(); bl = QHBoxLayout(box); bl.setContentsMargins(0, 0, 0, 0)
    cb = combo(names() or [("", "— нет пресетов —")], "", lambda v: None)
    holder["combo"] = cb; bl.addWidget(cb)
    c.add_row("Выбранный пресет", "Пресет — это тема, узоры, цвета, эффекты и вид островка целиком", box)

    def refresh():
        cb.blockSignals(True); cb.clear()
        items = names() or [("", "— нет пресетов —")]
        for v, l in items:
            cb.addItem(l, v)
        cb.blockSignals(False)
    cfg.changed.connect(lambda k: refresh() if k == "presets" else None)

    def save():
        name, ok = QInputDialog.getText(win, "Новый пресет", "Название:")
        if ok and name.strip():
            appearance.save_preset(cfg, name.strip()[:40], d)
            cfg.set("active_preset", name.strip()[:40]); refresh(); cb.setCurrentIndex(cb.findData(name.strip()[:40]))
            win.notifier.push("Пресет сохранён", name.strip(), "ok")

    def apply():
        n = cb.currentData()
        if n:
            win.apply_preset(n)

    def delete():
        n = cb.currentData()
        if n and QMessageBox.question(win, "Удалить пресет", f"Удалить «{n}»?") == QMessageBox.Yes:
            appearance.delete_preset(cfg, n)

    def export():
        n = cb.currentData()
        if not n:
            return
        p, _ = QFileDialog.getSaveFileName(win, "Экспорт пресета", f"{n}.isle-preset.json", "Пресет Isle (*.json)")
        if p:
            appearance.export_preset(cfg, n, p); win.notifier.push("Пресет экспортирован", p, "ok")

    def imp():
        p, _ = QFileDialog.getOpenFileName(win, "Импорт пресета", "", "Пресет Isle (*.json)")
        if p:
            try:
                n = appearance.import_preset(cfg, p)
                win.notifier.push("Пресет импортирован", n, "ok"); refresh(); cb.setCurrentIndex(cb.findData(n))
            except Exception as e:
                win.notifier.push("Не удалось импортировать", str(e), "warn")
    r_button(c, "Сохранить текущее оформление", "Берёт то, что сейчас в предпросмотре (даже если не применено)", "Сохранить как…", save, "Primary")
    r_button(c, "Применить выбранный пресет", "", "Применить", apply)
    r_button(c, "Удалить выбранный пресет", "", "Удалить", delete, "Danger")
    pg.section("Обмен")
    c = pg.card()
    r_button(c, "Экспорт в файл", "Отправь пресет другу", "Экспорт…", export)
    r_button(c, "Импорт из файла", "", "Импорт…", imp)
    pg.section("Сброс")
    c = pg.card()
    r_button(c, "Вернуть стандартное оформление", "Тема Discord, остальные параметры по умолчанию. Пресеты не удаляются", "Сбросить оформление", win.reset_appearance, "Danger")

    pg.section("Профили по расписанию")
    c = pg.card()
    r_toggle(c, cfg, "profiles_on", "Переключать пресеты по расписанию",
             "Например, спокойная тема днём и тёмная вечером. Пресет меняется в момент начала интервала — ручные правки не затираются")
    pbox = QWidget(); pv = QVBoxLayout(pbox); pv.setContentsMargins(0, 0, 0, 0); pv.setSpacing(8)
    pg.add(pbox)
    addp = Button("Добавить профиль", True)
    pg.add(addp)

    def rebuild():
        _clear(pv)
        for i, pr in enumerate(cfg.get("profiles")):
            card = Card(); st = ItemStore(cfg, "profiles", i)
            from PySide6.QtWidgets import QLineEdit
            ne = QLineEdit(pr.get("name", "")); ne.setMaximumWidth(220)
            ne.editingFinished.connect(lambda s=st, e=ne: s.set("name", e.text().strip() or "Профиль"))
            card.add_row(f"Профиль {i + 1}", "Название", ne)
            r_combo(card, st, "preset", [(n, n) for n in sorted(cfg.get("presets"))] or [("", "— нет пресетов —")], "Пресет")
            tbox = QWidget(); th = QHBoxLayout(tbox); th.setContentsMargins(0, 0, 0, 0)
            t1, t2 = QTimeEdit(QTime.fromString(pr.get("start", "00:00"), "HH:mm")), QTimeEdit(QTime.fromString(pr.get("end", "23:59"), "HH:mm"))
            for t in (t1, t2):
                t.setDisplayFormat("HH:mm")
            t1.timeChanged.connect(lambda t, s=st: s.set("start", t.toString("HH:mm")))
            t2.timeChanged.connect(lambda t, s=st: s.set("end", t.toString("HH:mm")))
            th.addWidget(t1); th.addWidget(QLabel("—")); th.addWidget(t2)
            card.add_row("Время", "Интервал может переходить через полночь", tbox)
            dbox = QWidget(); dh = QHBoxLayout(dbox); dh.setContentsMargins(0, 0, 0, 0); dh.setSpacing(4)
            for n, lab in enumerate(("Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс")):
                cbx = QCheckBox(lab); cbx.setChecked(n in pr.get("days", range(7)))
                def tog(on, n=n, s=st):
                    days = set(s.get("days") or range(7)); (days.add if on else days.discard)(n); s.set("days", sorted(days))
                cbx.toggled.connect(tog); dh.addWidget(cbx)
            card.add_row("Дни недели", "", dbox)
            r_toggle(card, st, "enabled", "Профиль включён")
            r_button(card, "Удалить профиль", "", "Удалить", lambda _=False, idx=i: remove(idx), "Danger")
            pv.addWidget(card)

    def remove(idx):
        ps = cfg.get("profiles"); ps.pop(idx); cfg.set("profiles", ps); rebuild()

    def add():
        ps = cfg.get("profiles")
        presets = sorted(cfg.get("presets"))
        ps.append({"name": f"Профиль {len(ps) + 1}", "preset": presets[0] if presets else "", "start": "20:00", "end": "07:00",
                   "days": list(range(7)), "enabled": True})
        cfg.set("profiles", ps); rebuild()
    addp.clicked.connect(add)
    cfg.changed.connect(lambda k: rebuild() if k == "presets" else None)
    rebuild()
    pg.finish()
    return pg


# ============================================================================ 11. Производительность
def p_perf(win):
    cfg = win.cfg
    pg = Page("Производительность", "Отключай тяжёлые эффекты, если нужно")
    c = pg.card()
    s = r_seg(c, cfg, "perf_mode", [("max", "Максимум"), ("balanced", "Баланс"), ("eco", "Экономия"), ("min", "Минимум")], "Режим",
              "Быстрый выбор набора эффектов. Ниже можно настроить каждый пункт отдельно")
    s.changed.disconnect()
    s.changed.connect(win.set_perf)
    pg.section("Эффекты по отдельности")
    c = pg.card()
    r_toggle(c, cfg, "fx_shadows", "Тени карточек")
    r_toggle(c, cfg, "fx_glow", "Свечение кнопок")
    r_toggle(c, cfg, "fx_particles", "Падающие частицы")
    r_toggle(c, cfg, "fx_backdrop_anim", "Анимированные узоры фона")
    r_toggle(c, cfg, "fx_transitions", "Анимация переходов между страницами")
    r_toggle(c, cfg, "perf_pause_inactive", "Останавливать эффекты, когда окно неактивно", "Экономит процессор: частицы и узоры замирают в фоне")
    pg.section("Частота обновления")
    c = pg.card()
    r_slider(c, cfg, "fps_ui", 10, 60, "Эффекты в окне", "Кадров в секунду для частиц и узоров", " к/с")
    r_slider(c, cfg, "fps_island", 15, 144, "Островок", "Кадров в секунду для волны и анимаций", " к/с")
    pg.finish()
    return pg


# ============================================================================ 12. Дополнительные
def p_advanced(win):
    cfg = win.cfg
    from . import autostart
    pg = Page("Дополнительные настройки", "Запуск, обновления, уведомления, данные")
    pg.section("Запуск")
    c = pg.card()
    t = Toggle(autostart.is_enabled())
    t.toggled.connect(lambda v: (autostart.set_enabled(v), cfg.set("autostart", v)))
    c.add_row("Запускать вместе с Windows", "Isle стартует свёрнутым в трей", t)
    r_toggle(c, cfg, "close_to_tray", "Закрытие окна сворачивает в трей", "Островок продолжит работать в фоне")
    pg.section("Обновления")
    win.build_update_card(pg.card())
    pg.section("Уведомления")
    c = pg.card()
    r_toggle(c, cfg, "notify_toasts", "Всплывающие уведомления", "Карточки в углу окна. Журнал в «Центре уведомлений» ведётся всегда")
    r_toggle(c, cfg, "notify_updates", "Обновления")
    r_toggle(c, cfg, "notify_sources", "Скрытые источники звука", "Например: «Telegram: звук скрыт»")
    r_toggle(c, cfg, "notify_profiles", "Смена профиля по расписанию")
    r_toggle(c, cfg, "notify_timer", "Таймер")
    pg.section("Данные")
    c = pg.card()
    r_button(c, "Папка с настройками и логом", str(win.data_path), "Открыть папку", win.open_data)
    r_button(c, "Сбросить ВСЕ настройки", "Вернёт программу к состоянию после установки. Пресеты и профили тоже будут удалены", "Сбросить всё",
             win.reset_all, "Danger")
    pg.finish()
    return pg


# ============================================================================ Центр уведомлений
def p_notifications(win):
    nf = win.notifier
    pg = Page("Центр уведомлений", "События приложения")
    bar = QHBoxLayout()
    a, b = Button("Отметить прочитанным"), Button("Очистить журнал", kind="Danger")
    a.clicked.connect(nf.mark_read); b.clicked.connect(nf.clear)
    bar.addWidget(a); bar.addWidget(b); bar.addStretch(1)
    pg.col.addLayout(bar)
    box = QWidget(); v = QVBoxLayout(box); v.setContentsMargins(0, 0, 0, 0); v.setSpacing(8)
    pg.add(box)

    def rebuild():
        _clear(v)
        if not nf.items:
            l = QLabel("Пока тихо. Здесь появятся обновления, смена профилей, скрытые источники звука и сигналы таймера.")
            l.setObjectName("RowDesc"); l.setWordWrap(True); v.addWidget(l); return
        card = Card()
        for it in nf.items[:60]:
            when = datetime.fromtimestamp(it["t"]).strftime("%d.%m %H:%M")
            mark = "● " if not it.get("read") else ""
            lab = QLabel(when); lab.setObjectName("Status")
            card.add_row(mark + it["title"], it.get("text", ""), lab)
        v.addWidget(card)
    nf.changed.connect(rebuild)
    rebuild()
    pg.finish()
    return pg
