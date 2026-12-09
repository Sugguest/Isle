"""Движок тем: палитра из пресета + пользовательских правок → живые константы и QSS."""
import ctypes
import sys

from PySide6.QtGui import QColor

from .themes import THEMES

FONT = "Segoe UI"

# «живые» значения: виджеты читают T.BRAND и т.п. в момент рисования, поэтому смена темы подхватывается сразу
BRAND, BRAND_H, BG1, BG2, BG3, BG4 = "#5865F2", "#4752C4", "#313338", "#2b2d31", "#1e1f22", "#111214"
TEXT, HEAD, MUTED, GREEN, ONACC = "#dbdee1", "#f2f3f5", "#949ba4", "#23a55a", "#ffffff"
HOVER, ACTIVE, DIVIDER = "#35373c", "#404249", "#3a3c41"
PANEL_ALPHA, RADIUS, BORDER, SHADOW, GLOW, SPEED, ADVANCED, DARK = 0.92, 8, 1, 0.3, 0.2, 1.0, False, True
GRAD = None
STYLE = {}


def mix(a, b, t):
    ca, cb = QColor(a), QColor(b)
    return QColor(round(ca.red() + (cb.red() - ca.red()) * t), round(ca.green() + (cb.green() - ca.green()) * t),
                  round(ca.blue() + (cb.blue() - ca.blue()) * t)).name()


def lum(c):
    q = QColor(c)
    return (0.299 * q.red() + 0.587 * q.green() + 0.114 * q.blue()) / 255


def rgba(c, a):
    q = QColor(c)
    return f"rgba({q.red()},{q.green()},{q.blue()},{max(0.0, min(1.0, a)):.3f})"


def palette(s: dict) -> dict:
    """Чистая функция: стиль → набор цветов и числовых параметров (для интерфейса и для мини-предпросмотра)."""
    th = THEMES.get(s.get("theme"), THEMES["discord"])
    dark = th["dark"]
    bg1, bg2, bg3, bg4 = th["bg1"], th["bg2"], th["bg3"], th["bg4"]
    if s.get("c_bg"):
        bg1 = s["c_bg"]
        dark = lum(bg1) < 0.5
        k = (0.12, 0.3, 0.5) if dark else (0.03, 0.08, 0.14)
        bg2, bg3, bg4 = (mix(bg1, "#000000", x) for x in k)
        if not dark:
            bg2 = mix(bg1, "#ffffff", 0.6)
    text, head, muted = th["text"], th["head"], th["muted"]
    if s.get("c_text"):
        head, text = s["c_text"], mix(s["c_text"], bg1, 0.12)
        muted = mix(s["c_text"], bg1, 0.45)
    accent = s.get("c_accent") or th["accent"]
    p = dict(dark=dark, bg1=bg1, bg2=bg2, bg3=bg3, bg4=bg4, text=text, head=head, muted=muted, accent=accent,
             accent_h=mix(accent, "#000000", 0.18), good=th["good"], grad=th["grad"],
             onacc="#ffffff" if lum(accent) < 0.62 else "#15151a")
    p["hover"], p["active"], p["divider"] = mix(bg2, text, 0.09), mix(bg2, text, 0.16), mix(bg2, text, 0.13)
    p.update(panel_alpha=s.get("panel_alpha", 92) / 100, radius=s.get("radius", 8), border=s.get("border", 1),
             shadow=s.get("shadow", 30) / 100, glow=s.get("glow", 20) / 100, speed=s.get("anim_speed", 100) / 100,
             advanced=s.get("mode") == "advanced", scale=s.get("ui_scale", 100) / 100,
             dens={"compact": 0.72, "normal": 1.0, "cozy": 1.3}.get(s.get("density"), 1.0))
    return p


_QSS = """
* { font-family: "Segoe UI", "Inter", sans-serif; font-size: @F@px; color: @TEXT@; outline: 0; }
QMainWindow { background: @BG1@; }
QWidget#Content, QWidget#Page, QScrollArea, QScrollArea > QWidget, QScrollArea > QWidget > QWidget, QStackedWidget { background: transparent; border: none; }
QWidget#Rail { background: @RAIL@; }
QWidget#Sidebar { background: @SIDE@; }
QWidget#SidebarHeader, QWidget#PageHeader { background: transparent; border-bottom: 1px solid @DIV@; }
QWidget#UserPanel { background: @USER@; }
QWidget#TopBar { background: @SIDE@; border-bottom: 1px solid @DIV@; }
QWidget#StatusBar { background: @SIDE@; border-top: 1px solid @DIV@; }
QWidget#DraftBar { background: @BG4@; border-top: 2px solid @ACC@; }
QLabel { background: transparent; }
QLabel#Title { font-size: @F3@px; font-weight: 600; color: @HEAD@; }
QLabel#Topic { font-size: @F2@px; color: @MUTED@; }
QLabel#Section { font-size: @F1@px; font-weight: 700; color: @MUTED@; }
QLabel#RowTitle { font-weight: 500; color: @HEAD@; }
QLabel#RowDesc { font-size: @F2@px; color: @MUTED@; }
QLabel#Status { font-size: @F2@px; color: @MUTED@; }
QLabel#Ok { font-size: @F2@px; color: @GOOD@; }
QLabel#Big { font-size: @F4@px; font-weight: 700; color: @HEAD@; }
QLabel#Chip { background: @ACT@; border-radius: 9px; padding: 2px 8px; font-size: @F1@px; color: @HEAD@; }
QLabel#Badge { background: @ACC@; border-radius: 8px; padding: 0px 5px; font-size: @F1@px; font-weight: 700; color: @ONACC@; }
QFrame#Divider { background: @DIV@; }
QFrame#Preview { border-radius: @R@px; background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 @ACC@, stop:1 @BG3@); }
QPushButton#NavItem { text-align: left; padding: @PV@px @PH@px; border: none; border-radius: @RB@px; background: transparent; color: @MUTED@; font-weight: 500; }
QPushButton#NavItem:hover { background: @HOV@; color: @TEXT@; }
QPushButton#NavItem:checked { background: @ACT@; color: @HEAD@; }
QPushButton#Btn, QPushButton#Primary, QPushButton#Danger { border: none; border-radius: @RB@px; padding: @PV@px @PH2@px; font-weight: 500; }
QPushButton#Btn { background: @BTN@; color: @HEAD@; }
QPushButton#Btn:hover { background: @BTNH@; }
QPushButton#Primary { background: @ACC@; color: @ONACC@; }
QPushButton#Primary:hover { background: @ACCH@; }
QPushButton#Danger { background: #da373c; color: #ffffff; }
QPushButton#Danger:hover { background: #a12828; }
QPushButton#Btn:disabled, QPushButton#Primary:disabled { background: @DIV@; color: @MUTED@; }
QPushButton#QuickChip { border: 1px solid @DIV@; border-radius: 12px; padding: 3px 10px; background: transparent; color: @MUTED@; font-size: @F2@px; }
QPushButton#QuickChip:hover { background: @HOV@; color: @TEXT@; }
QPushButton#QuickChip:checked { background: @ACC@; color: @ONACC@; border-color: @ACC@; }
QWidget#SegBox { background: @BG3@; border-radius: @RB@px; }
QPushButton#Seg { border: none; border-radius: @RB@px; padding: @PV@px @PH@px; background: transparent; color: @MUTED@; font-weight: 500; }
QPushButton#Seg:hover { color: @TEXT@; }
QPushButton#Seg:checked { background: @ACT@; color: @HEAD@; }
QProgressBar { background: @BG3@; border: none; border-radius: 4px; max-height: 8px; min-height: 8px; color: transparent; }
QProgressBar::chunk { background: @ACC@; border-radius: 4px; }
QSlider::groove:horizontal { height: 8px; background: @BTN@; border-radius: 4px; }
QSlider::sub-page:horizontal { background: @ACC@; border-radius: 4px; }
QSlider::handle:horizontal { width: 10px; margin: -8px 0; background: @HEAD@; border-radius: 3px; }
QScrollBar:vertical { background: transparent; width: 12px; margin: 0; }
QScrollBar::handle:vertical { background: @BG4@; border-radius: 4px; min-height: 40px; margin: 2px 2px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical, QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: none; height: 0; }
QToolTip { background: @BG4@; color: @HEAD@; border: 1px solid @DIV@; padding: 6px 10px; border-radius: @RB@px; }
QMenu { background: @BG4@; border: 1px solid @DIV@; padding: 6px; }
QMenu::item { padding: 7px 28px 7px 12px; border-radius: @RB@px; }
QMenu::item:selected { background: @ACC@; color: @ONACC@; }
QMenu::separator { height: 1px; background: @DIV@; margin: 4px 6px; }
QLineEdit, QPlainTextEdit, QSpinBox, QTimeEdit, QKeySequenceEdit, QComboBox { background: @BG3@; border: 1px solid @DIV@; border-radius: @RB@px; padding: 5px 8px; color: @HEAD@; selection-background-color: @ACC@; selection-color: @ONACC@; }
QLineEdit:focus, QPlainTextEdit:focus, QSpinBox:focus, QTimeEdit:focus, QKeySequenceEdit:focus, QComboBox:focus { border-color: @ACC@; }
QComboBox::drop-down { border: none; width: 22px; }
QComboBox QAbstractItemView { background: @BG4@; border: 1px solid @DIV@; selection-background-color: @ACC@; selection-color: @ONACC@; outline: 0; }
QCheckBox { spacing: 8px; background: transparent; }
QCheckBox::indicator { width: 16px; height: 16px; border-radius: 4px; border: 1px solid @MUTED@; background: transparent; }
QCheckBox::indicator:checked { background: @ACC@; border-color: @ACC@; }
QListWidget { background: transparent; border: none; outline: 0; }
QListWidget::item { padding: 6px 8px; border-radius: @RB@px; }
QListWidget::item:selected { background: @ACT@; color: @HEAD@; }
QListWidget::item:hover { background: @HOV@; }
"""


def build_qss(p: dict) -> str:
    s, d = p["scale"], p["dens"]
    a = p["panel_alpha"]
    rb = max(2, round(p["radius"] * 0.6))
    tok = {
        "F": round(14 * s), "F1": round(12 * s), "F2": round(13 * s), "F3": round(16 * s), "F4": round(22 * s),
        "R": p["radius"], "RB": rb, "PV": round(7 * d * s), "PH": round(10 * s), "PH2": round(16 * s),
        "TEXT": p["text"], "HEAD": p["head"], "MUTED": p["muted"], "GOOD": p["good"], "ONACC": p["onacc"],
        "ACC": p["accent"], "ACCH": p["accent_h"], "BG1": p["bg1"], "BG3": p["bg3"], "BG4": p["bg4"],
        "DIV": p["divider"], "HOV": p["hover"], "ACT": p["active"],
        "BTN": mix(p["bg2"], p["text"], 0.2), "BTNH": mix(p["bg2"], p["text"], 0.3),
        "RAIL": rgba(p["bg3"], a), "SIDE": rgba(p["bg2"], a), "USER": rgba(mix(p["bg3"], p["bg4"], .5), a),
    }
    out = _QSS
    for k in sorted(tok, key=len, reverse=True):
        out = out.replace(f"@{k}@", str(tok[k]))
    return out


def apply_style(style: dict) -> str:
    """Делает стиль текущим (обновляет живые константы) и возвращает QSS для app.setStyleSheet."""
    global BRAND, BRAND_H, BG1, BG2, BG3, BG4, TEXT, HEAD, MUTED, GREEN, ONACC, HOVER, ACTIVE, DIVIDER
    global PANEL_ALPHA, RADIUS, BORDER, SHADOW, GLOW, SPEED, ADVANCED, DARK, GRAD, STYLE
    p = palette(style)
    BRAND, BRAND_H, BG1, BG2, BG3, BG4 = p["accent"], p["accent_h"], p["bg1"], p["bg2"], p["bg3"], p["bg4"]
    TEXT, HEAD, MUTED, GREEN, ONACC = p["text"], p["head"], p["muted"], p["good"], p["onacc"]
    HOVER, ACTIVE, DIVIDER = p["hover"], p["active"], p["divider"]
    PANEL_ALPHA, RADIUS, BORDER, SHADOW, GLOW = p["panel_alpha"], p["radius"], p["border"], p["shadow"], p["glow"]
    SPEED, ADVANCED, DARK, GRAD = p["speed"], p["advanced"], p["dark"], p["grad"]
    STYLE = dict(style)
    return build_qss(p)


def apply_titlebar(widget) -> None:
    """Системная шапка окна под цвет темы (Windows 10 20H1+/11)."""
    if sys.platform != "win32":
        return
    try:
        c = QColor(BG3)
        ref = c.red() | (c.green() << 8) | (c.blue() << 16)
        t = QColor(HEAD)
        tref = t.red() | (t.green() << 8) | (t.blue() << 16)
        hwnd = int(widget.winId())
        dwm = ctypes.windll.dwmapi
        dwm.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(ctypes.c_int(1 if DARK else 0)), 4)
        dwm.DwmSetWindowAttribute(hwnd, 35, ctypes.byref(ctypes.c_int(ref)), 4)
        dwm.DwmSetWindowAttribute(hwnd, 36, ctypes.byref(ctypes.c_int(tref)), 4)
    except Exception:
        pass


apply_dark_titlebar = apply_titlebar   # старое имя
QSS = build_qss(palette({"theme": "discord"}))
