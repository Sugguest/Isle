"""Определение панели задач Windows (обычной и с автоскрытием) для стыковки островка."""
import ctypes
import logging

from PySide6.QtCore import QRect
from PySide6.QtGui import QGuiApplication

from .constants import IS_WINDOWS

log = logging.getLogger("isle.dock")


_WINAPI = None


def _winapi():
    """Лениво готовим вызовы WinAPI (один раз)."""
    global _WINAPI
    if _WINAPI is None:
        from ctypes import wintypes

        class APPBARDATA(ctypes.Structure):
            _fields_ = [("cbSize", wintypes.DWORD), ("hWnd", wintypes.HWND),
                        ("uCallbackMessage", wintypes.UINT), ("uEdge", wintypes.UINT),
                        ("rc", wintypes.RECT), ("lParam", wintypes.LPARAM)]

        sh, u = ctypes.windll.shell32, ctypes.windll.user32
        sh.SHAppBarMessage.argtypes = [wintypes.DWORD, ctypes.POINTER(APPBARDATA)]
        sh.SHAppBarMessage.restype = ctypes.c_size_t
        u.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
        u.FindWindowW.restype = wintypes.HWND
        u.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
        _WINAPI = (APPBARDATA, wintypes, sh, u)
    return _WINAPI


def _taskbar_info(scr):
    """Панель задач основного экрана через WinAPI: (kind, полоса QRect, автоскрытие, видимость 0..1) или None.
    Работает и с обычной панелью, и с автоскрываемой. Слева/справа не поддерживается."""
    if not IS_WINDOWS or scr != QGuiApplication.primaryScreen():
        return None
    try:
        APPBARDATA, wintypes, sh, u = _winapi()
        abd = APPBARDATA()
        abd.cbSize = ctypes.sizeof(APPBARDATA)
        autohide = bool(sh.SHAppBarMessage(4, ctypes.byref(abd)) & 1)       # ABM_GETSTATE
        if not sh.SHAppBarMessage(5, ctypes.byref(abd)):                    # ABM_GETTASKBARPOS
            return None
        edge, rc = abd.uEdge, abd.rc                                        # 0 слева, 1 сверху, 2 справа, 3 снизу
        win = wintypes.RECT()
        hwnd = u.FindWindowW("Shell_TrayWnd", None)
        have_win = bool(hwnd) and bool(u.GetWindowRect(hwnd, ctypes.byref(win)))
    except Exception:
        log.exception("не удалось опросить панель задач")
        return None
    if edge not in (1, 3):
        return None
    g, d = scr.geometry(), scr.devicePixelRatio()
    thick_px = rc.bottom - rc.top
    if not 20 <= thick_px <= 240 and have_win:
        thick_px = win.bottom - win.top
    if not 20 <= thick_px <= 240:
        thick_px = 48
    thick = thick_px / d
    frac = 1.0
    if edge == 3:
        band = QRect(g.left(), int(g.bottom() + 1 - thick), g.width(), int(thick))
        if autohide and have_win:
            frac = (g.bottom() + 1 - (g.top() + (win.top - g.top()) / d)) / thick
    else:
        band = QRect(g.left(), g.top(), g.width(), int(thick))
        if autohide and have_win:
            frac = ((g.top() + (win.bottom - g.top()) / d) - g.top()) / thick
    return ("bottom" if edge == 3 else "top"), band, autohide, max(0.0, min(1.0, frac))
