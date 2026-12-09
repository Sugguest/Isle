"""Черновик оформления (предпросмотр до применения), пресеты, импорт/экспорт и расписание профилей."""
import copy
import json
from datetime import datetime

from PySide6.QtCore import QObject, QTimer, Signal

from .config import APPEAR_KEYS, ISLAND_KEYS
from .themes import THEMES


class Draft(QObject):
    """Копия ключей оформления: правится на страницах настроек, в приложение попадает по кнопке «Применить»."""
    changed = Signal(str)

    def __init__(self, cfg):
        super().__init__()
        self.cfg = cfg
        self.values = {k: cfg.get(k) for k in APPEAR_KEYS}

    def get(self, k):
        v = self.values[k]
        return copy.deepcopy(v) if isinstance(v, (list, dict)) else v

    def set(self, k, v):
        if self.values.get(k) != v:
            self.values[k] = v
            self.changed.emit(k)

    def set_many(self, d):
        for k, v in d.items():
            if k in self.values:
                self.set(k, v)

    def is_dirty(self):
        return any(self.values[k] != self.cfg.get(k) for k in APPEAR_KEYS)

    def revert(self):
        for k in APPEAR_KEYS:
            self.set(k, self.cfg.get(k))

    def commit(self):
        self.cfg.set_many({k: self.get(k) for k in APPEAR_KEYS})

    def select_theme(self, tid, keep_overrides=False):
        """Выбор темы: подтягивает её узоры, декор, эффекты и «характер» (скругления, свечение...)."""
        th = THEMES[tid]
        d = {"theme": tid, "patterns": copy.deepcopy(th["pats"]), "decor": copy.deepcopy(th["decor"]),
             "fall": th["fall"], "fall_amount": th["fall_amount"] or 40, "caps": th["caps"]}
        if not keep_overrides:
            d.update(c_accent="", c_text="", c_bg="")
        base = {"panel_alpha": 92, "radius": 8, "border": 1, "shadow": 30, "glow": 20, "mode": "standard"}
        base.update(th["opts"])
        d.update(base)
        self.set_many(d)


def snapshot(cfg, draft=None):
    """Весь внешний вид одним словарём (оформление + островок) — это и есть пресет."""
    out = {k: (draft.get(k) if draft else cfg.get(k)) for k in APPEAR_KEYS}
    out.update({k: cfg.get(k) for k in ISLAND_KEYS})
    return out


def save_preset(cfg, name, draft=None):
    p = cfg.get("presets")
    p[name] = snapshot(cfg, draft)
    cfg.set("presets", p)


def delete_preset(cfg, name):
    p = cfg.get("presets")
    p.pop(name, None)
    cfg.set("presets", p)
    if cfg.get("active_preset") == name:
        cfg.set("active_preset", "")


def export_preset(cfg, name, path):
    data = {"isle_preset": 1, "name": name, "values": cfg.get("presets")[name]}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def import_preset(cfg, path):
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if "isle_preset" not in data or "values" not in data:
        raise ValueError("Это не файл пресета Isle")
    vals = {k: v for k, v in data["values"].items() if k in APPEAR_KEYS or k in ISLAND_KEYS}
    name = str(data.get("name") or "Импортированный")[:40]
    p = cfg.get("presets")
    base, n = name, 2
    while name in p:
        name, n = f"{base} {n}", n + 1
    p[name] = vals
    cfg.set("presets", p)
    return name


class ProfileScheduler(QObject):
    """Раз в 30 секунд проверяет расписание. Пресет меняется только в момент смены профиля —
    ручные изменения между сменами не затираются."""
    switched = Signal(str, str)      # имя профиля, имя пресета

    def __init__(self, cfg):
        super().__init__()
        self.cfg, self._active = cfg, None
        self._t = QTimer(self)
        self._t.timeout.connect(self.check)
        self._t.start(30000)

    @staticmethod
    def match(profile, now: datetime):
        if not profile.get("enabled", True) or now.weekday() not in profile.get("days", range(7)):
            return False
        h1, m1 = map(int, profile.get("start", "00:00").split(":"))
        h2, m2 = map(int, profile.get("end", "23:59").split(":"))
        cur, a, b = now.hour * 60 + now.minute, h1 * 60 + m1, h2 * 60 + m2
        return a <= cur < b if a <= b else (cur >= a or cur < b)      # допускает ночной интервал

    def active(self, now=None):
        now = now or datetime.now()
        for pr in self.cfg.get("profiles"):
            if self.match(pr, now):
                return pr
        return None

    def check(self):
        if not self.cfg.get("profiles_on"):
            self._active = None
            return
        pr = self.active()
        name = pr["name"] if pr else None
        if name != self._active:
            self._active = name
            if pr and pr.get("preset") in self.cfg.get("presets"):
                self.switched.emit(pr["name"], pr["preset"])
