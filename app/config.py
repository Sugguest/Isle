"""Настройки приложения (JSON в %APPDATA%\\Isle\\config.json). Всё настраивается из интерфейса."""
import copy
import json
import os

from PySide6.QtCore import QObject, QTimer, Signal

from .constants import data_dir

# ключи оформления: редактируются в «черновике» с предпросмотром, применяются кнопкой
APPEAR_KEYS = ["theme", "c_accent", "c_text", "c_bg", "panel_alpha", "radius", "border", "shadow", "glow",
               "anim_speed", "mode", "ui_scale", "density", "backdrop_grad", "patterns", "decor", "fall",
               "fall_amount", "caps", "page_anim"]

# ключи островка, которые входят в пресеты оформления
ISLAND_KEYS = ["isl_preset", "isl_bg", "isl_bg_alpha", "isl_border_mode", "isl_glow", "isl_radius", "isl_cover",
               "isl_wave", "isl_show_cover", "isl_show_artist", "isl_show_source", "isl_show_progress",
               "isl_show_times", "isl_show_title_collapsed", "isl_btn_prev", "isl_btn_next", "isl_btn_size",
               "wave_color", "wave_custom", "wave_sensitivity"]

DEFAULTS = {
    # --- оформление (черновик) ---
    "theme": "discord", "c_accent": "", "c_text": "", "c_bg": "", "panel_alpha": 92, "radius": 8, "border": 1,
    "shadow": 30, "glow": 20, "anim_speed": 100, "mode": "standard", "ui_scale": 100, "density": "normal",
    "backdrop_grad": True, "patterns": [], "decor": [], "fall": "snow", "fall_amount": 50, "caps": True,
    "page_anim": "fade",
    # --- островок ---
    "island_enabled": True, "island_x": None, "island_y": None, "island_scale": 100,
    "expand_on_hover": True, "expand_on_track": True, "always_on_top": True,
    "dock_to_taskbar": True, "island_dock": "",
    "isl_preset": "classic", "isl_bg": "", "isl_bg_alpha": 97, "isl_border_mode": "subtle", "isl_glow": 0,
    "isl_radius": 28, "isl_cover": "rounded", "isl_wave": "bars",
    "isl_show_cover": True, "isl_show_artist": True, "isl_show_source": True, "isl_show_progress": True,
    "isl_show_times": True, "isl_show_title_collapsed": False, "isl_btn_prev": True, "isl_btn_next": True,
    "isl_btn_size": "m", "isl_layout": "auto", "isl_anim": "fade", "isl_anim_ms": 220, "isl_idle": "hide",
    "wave_color": "cover", "wave_custom": "#5865F2", "wave_sensitivity": 130,
    # --- источники воспроизведения ---
    "src_mode": "auto", "src_allow": [], "src_block": [], "src_priority": [], "src_known": {},
    "src_min_dur": 40, "src_title_filter": True, "src_policy": "stay", "src_badge": True,
    # --- производительность ---
    "perf_mode": "balanced", "fps_ui": 30, "fps_island": 60, "perf_pause_inactive": True,
    "fx_shadows": True, "fx_glow": True, "fx_particles": True, "fx_backdrop_anim": True, "fx_transitions": True,
    # --- панели, виджеты, горячие клавиши ---
    "topbar": True, "statusbar": "auto", "quick_actions": ["notify", "mode", "island", "effects", "theme"],
    "hotkeys_on": True, "hotkeys": {"play": "", "next": "", "prev": "", "island": "", "window": ""},
    "widgets": [{"type": "clock", "size": "s"}, {"type": "now", "size": "l"}, {"type": "spectrum", "size": "s"},
                {"type": "system", "size": "s"}],
    "w_clock_24": True, "w_clock_sec": False, "w_notes": "", "w_launch": [], "w_timer_min": 25,
    # --- профили и пресеты ---
    "presets": {}, "active_preset": "", "profiles": [], "profiles_on": False, "auto_season": False,
    # --- уведомления ---
    "notify_toasts": True, "notify_updates": True, "notify_sources": True, "notify_profiles": True,
    "notify_timer": True,
    # --- приложение ---
    "autostart": False, "close_to_tray": True, "check_updates": True, "update_repo": "",
}


class Config(QObject):
    changed = Signal(str)

    def __init__(self):
        super().__init__()
        self._path = data_dir() / "config.json"
        self._d = {}
        try:
            self._d = json.loads(self._path.read_text("utf-8"))
        except Exception:
            pass
        self._migrate()
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(300)
        self._timer.timeout.connect(self.save)

    def _migrate(self):
        d = self._d
        if "snow_fall" in d and "fall" not in d:
            d["fall"] = "snow" if d.pop("snow_fall") else "none"
        if "snow_caps" in d and "caps" not in d:
            d["caps"] = bool(d.pop("snow_caps"))
        if "snow_amount" in d and "fall_amount" not in d:
            d["fall_amount"] = d.pop("snow_amount")
        if "wave_style" in d and "isl_wave" not in d:
            d["isl_wave"] = d.pop("wave_style")
        if d.get("hide_when_idle") is False and "isl_idle" not in d:
            d["isl_idle"] = "placeholder"
        if d.get("wave_color") == "brand":
            d["wave_color"] = "theme"

    def get(self, key):
        v = self._d.get(key, DEFAULTS[key])
        return copy.deepcopy(v) if isinstance(v, (list, dict)) else v

    def set(self, key, value):
        if key in self._d and self._d[key] == value:
            return
        self._d[key] = value
        self.changed.emit(key)
        self._timer.start()

    def set_many(self, values: dict):
        for k, v in values.items():
            self.set(k, v)

    def reset(self, keys):
        for k in keys:
            self._d.pop(k, None)
            self.changed.emit(k)
        self._timer.start()

    def save(self):
        try:
            tmp = self._path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self._d, ensure_ascii=False, indent=2), "utf-8")
            os.replace(tmp, self._path)
        except Exception:
            pass
