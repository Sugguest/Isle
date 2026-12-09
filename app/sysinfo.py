"""Загрузка процессора и памяти без сторонних библиотек."""
import ctypes
import sys

_prev = None


def _ft(ft):
    return (ft.hi << 32) | ft.lo


def cpu_percent() -> float:
    global _prev
    try:
        if sys.platform == "win32":
            from ctypes import wintypes

            class FT(ctypes.Structure):
                _fields_ = [("lo", wintypes.DWORD), ("hi", wintypes.DWORD)]
            i, k, u = FT(), FT(), FT()
            ctypes.windll.kernel32.GetSystemTimes(ctypes.byref(i), ctypes.byref(k), ctypes.byref(u))
            idle, total = _ft(i), _ft(k) + _ft(u)
        else:
            parts = [int(x) for x in open("/proc/stat").readline().split()[1:]]
            idle, total = parts[3], sum(parts)
        if _prev is None:
            _prev = (idle, total)
            return 0.0
        di, dt = idle - _prev[0], total - _prev[1]
        _prev = (idle, total)
        return max(0.0, min(100.0, 100.0 * (1 - di / dt))) if dt > 0 else 0.0
    except Exception:
        return 0.0


def ram_percent() -> float:
    try:
        if sys.platform == "win32":
            from ctypes import wintypes

            class MS(ctypes.Structure):
                _fields_ = [("dwLength", wintypes.DWORD), ("dwMemoryLoad", wintypes.DWORD), ("a", ctypes.c_uint64),
                            ("b", ctypes.c_uint64), ("c", ctypes.c_uint64), ("d", ctypes.c_uint64),
                            ("e", ctypes.c_uint64), ("f", ctypes.c_uint64), ("g", ctypes.c_uint64)]
            m = MS()
            m.dwLength = ctypes.sizeof(MS)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
            return float(m.dwMemoryLoad)
        info = {l.split(":")[0]: int(l.split()[1]) for l in open("/proc/meminfo") if ":" in l}
        return 100.0 * (1 - info["MemAvailable"] / info["MemTotal"])
    except Exception:
        return 0.0
