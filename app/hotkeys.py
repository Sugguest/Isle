"""Глобальные горячие клавиши Windows (RegisterHotKey) с настройкой из интерфейса."""
import ctypes
import logging
import sys

from PySide6.QtCore import QAbstractNativeEventFilter, QCoreApplication, Qt
from PySide6.QtGui import QKeySequence

log = logging.getLogger("isle.hotkeys")
ACTIONS = [("play", "Пауза / воспроизведение"), ("next", "Следующий трек"), ("prev", "Предыдущий трек"),
           ("island", "Показать / скрыть островок"), ("window", "Открыть окно Isle")]
_SPECIAL = {Qt.Key_Left: 0x25, Qt.Key_Up: 0x26, Qt.Key_Right: 0x27, Qt.Key_Down: 0x28, Qt.Key_Space: 0x20,
            Qt.Key_Home: 0x24, Qt.Key_End: 0x23, Qt.Key_PageUp: 0x21, Qt.Key_PageDown: 0x22, Qt.Key_Insert: 0x2D,
            Qt.Key_Delete: 0x2E, Qt.Key_Return: 0x0D, Qt.Key_Escape: 0x1B, Qt.Key_Tab: 0x09,
            Qt.Key_MediaTogglePlayPause: 0xB3, Qt.Key_MediaPlay: 0xB3, Qt.Key_MediaNext: 0xB0,
            Qt.Key_MediaPrevious: 0xB1, Qt.Key_MediaStop: 0xB2}


def parse(seq_text):
    """'Ctrl+Alt+P' → (модификаторы, виртуальный код) или None."""
    seq = QKeySequence(seq_text)
    if seq.isEmpty():
        return None
    comb = seq[0]
    key, mods = comb.key(), comb.keyboardModifiers()
    m = 0x4000   # MOD_NOREPEAT
    if mods & Qt.AltModifier: m |= 0x1
    if mods & Qt.ControlModifier: m |= 0x2
    if mods & Qt.ShiftModifier: m |= 0x4
    if mods & Qt.MetaModifier: m |= 0x8
    k = int(key)
    if key in _SPECIAL:
        vk = _SPECIAL[key]
    elif Qt.Key_F1 <= k <= Qt.Key_F24:
        vk = 0x70 + (k - int(Qt.Key_F1))
    elif Qt.Key_A <= k <= Qt.Key_Z or Qt.Key_0 <= k <= Qt.Key_9:
        vk = k
    else:
        return None
    return m, vk


class HotkeyManager(QAbstractNativeEventFilter):
    def __init__(self, cfg, handlers, on_fail):
        super().__init__()
        self.cfg, self.handlers, self.on_fail = cfg, handlers, on_fail
        self._ids = {}
        self._installed = False
        if sys.platform == "win32":
            QCoreApplication.instance().installNativeEventFilter(self)
            self._installed = True
        cfg.changed.connect(lambda k: self.reload() if k in ("hotkeys", "hotkeys_on") else None)
        self.reload()

    def reload(self):
        if sys.platform != "win32":
            return
        u = ctypes.windll.user32
        for hid in self._ids:
            u.UnregisterHotKey(None, hid)
        self._ids.clear()
        if not self.cfg.get("hotkeys_on"):
            return
        for n, (action, label) in enumerate(ACTIONS, start=1):
            text = self.cfg.get("hotkeys").get(action, "")
            if not text:
                continue
            pk = parse(text)
            if pk is None or not u.RegisterHotKey(None, 0x5100 + n, pk[0], pk[1]):
                self.on_fail(label, text)
                continue
            self._ids[0x5100 + n] = action

    def nativeEventFilter(self, event_type, message):
        if bytes(event_type) == b"windows_generic_MSG":
            try:
                from ctypes import wintypes
                msg = wintypes.MSG.from_address(int(message))
                if msg.message == 0x0312 and msg.wParam in self._ids:
                    fn = self.handlers.get(self._ids[msg.wParam])
                    if fn:
                        fn()
                    return True, 0
            except Exception:
                log.exception("hotkey")
        return False, 0
