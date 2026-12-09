"""Источники музыки: ВСЕ медиа-сессии Windows (SMTC) с фильтрами, списками и приоритетами + демо-режим."""
import asyncio
import logging
import re
import threading
import time
from dataclasses import dataclass
from typing import List, Optional

from PySide6.QtCore import QBuffer, QIODevice, QObject, QPointF, QTimer, Qt, Signal
from PySide6.QtGui import QColor, QImage, QLinearGradient, QPainter

log = logging.getLogger("isle.media")

# (подстрока в AppUserModelId, ключ, название)
KNOWN = [
    ("yandexmusic", "yandexmusic", "Яндекс Музыка"), ("spotify", "spotify", "Spotify"),
    ("applemusic", "applemusic", "Apple Music"), ("itunes", "itunes", "iTunes"), ("tidal", "tidal", "TIDAL"),
    ("deezer", "deezer", "Deezer"), ("amazonmusic", "amazonmusic", "Amazon Music"),
    ("foobar", "foobar", "foobar2000"), ("musicbee", "musicbee", "MusicBee"), ("aimp", "aimp", "AIMP"),
    ("winamp", "winamp", "Winamp"), ("vlc", "vlc", "VLC"), ("potplayer", "potplayer", "PotPlayer"),
    ("zunemusic", "wmp", "Медиаплеер Windows"), ("mediaplayer", "wmp", "Медиаплеер Windows"),
    ("groove", "wmp", "Медиаплеер Windows"), ("msedge", "msedge", "Microsoft Edge"),
    ("chrome", "chrome", "Google Chrome"), ("firefox", "firefox", "Firefox"), ("brave", "brave", "Brave"),
    ("opera", "opera", "Opera"), ("vivaldi", "vivaldi", "Vivaldi"), ("yandex", "yandex", "Яндекс Браузер"),
    ("telegram", "telegram", "Telegram"), ("whatsapp", "whatsapp", "WhatsApp"), ("viber", "viber", "Viber"),
    ("signal", "signal", "Signal"), ("discord", "discord", "Discord"), ("skype", "skype", "Skype"),
    ("teams", "teams", "Microsoft Teams"), ("zoom", "zoom", "Zoom"),
]
MESSENGERS = {"telegram", "whatsapp", "viber", "signal", "discord", "skype", "teams", "zoom"}
VOICE_RE = re.compile(r"(voice|audio)\s*(message|note)|голосов|аудиосообщ|\bptt\b|\bvoice\b", re.I)


def app_ident(aumid: str):
    """AppUserModelId → (ключ, красивое имя)."""
    low = (aumid or "").lower()
    for needle, key, name in KNOWN:
        if needle in low:
            return key, name
    base = (aumid or "?").split("!")[0].split("_")[0]
    if base.lower().endswith(".exe"):
        base = base[:-4]
    elif "." in base:
        base = base.split(".")[-1]
    base = base or "?"
    return base.lower(), base[:1].upper() + base[1:]


@dataclass
class SourceInfo:
    key: str
    name: str
    aumid: str = ""
    title: str = ""
    artist: str = ""
    playing: bool = False
    duration: float = 0.0
    verdict: str = "ok"          # ok | blocked | filtered
    reason: str = ""
    pos: float = 0.0


@dataclass
class MediaState:
    has_session: bool = False
    key: str = ""
    title: str = ""
    artist: str = ""
    playing: bool = False
    position: float = 0.0
    duration: float = 0.0
    cover: Optional[bytes] = None      # приходит один раз, когда обложка получена
    source: str = ""                   # красивое имя приложения
    source_key: str = ""
    n_active: int = 0                  # сколько разрешённых источников играет прямо сейчас
    n_eligible: int = 0


class SourceRules:
    """Решает, можно ли показывать источник: режим, белый/чёрный списки, умный фильтр коротких звуков."""

    def __init__(self, cfg):
        self.cfg = cfg

    def verdict(self, key, title, duration):
        c = self.cfg
        mode, allow, block = c.get("src_mode"), c.get("src_allow"), c.get("src_block")
        if key in block:
            return "blocked", "В чёрном списке"
        if mode == "whitelist":
            return ("ok", "В белом списке") if key in allow else ("blocked", "Нет в белом списке")
        if key in allow:
            return "ok", "В белом списке"
        if mode == "blacklist":
            return "ok", ""
        if key in MESSENGERS:
            return "filtered", "Мессенджер: голосовые и звонки скрыты"
        if c.get("src_title_filter") and VOICE_RE.search(title or ""):
            return "filtered", "Похоже на голосовое сообщение"
        md = c.get("src_min_dur")
        if md > 0 and 0 < duration < md:
            return "filtered", f"Короткий звук (меньше {md} с)"
        return "ok", ""


class Selector:
    """Выбор главного источника среди разрешённых (политика + приоритеты + ручной выбор)."""

    def __init__(self, cfg):
        self.cfg = cfg
        self.current = None
        self.manual = None
        self.started, self.was_playing, self.last_played = {}, {}, {}

    def pick(self, eligible: List[SourceInfo]) -> Optional[SourceInfo]:
        now = time.monotonic()
        for i in eligible:
            if i.playing and not self.was_playing.get(i.aumid):
                self.started[i.aumid] = now
            if i.playing:
                self.last_played[i.aumid] = now
            self.was_playing[i.aumid] = i.playing
        if not eligible:
            self.current = None
            return None
        by_id = {i.aumid: i for i in eligible}
        if self.manual in by_id:                 # ручной выбор держится, пока источник существует
            self.current = self.manual
            return by_id[self.manual]
        self.manual = None
        prio = self.cfg.get("src_priority")
        rank = lambda i: prio.index(i.key) if i.key in prio else len(prio)
        playing = [i for i in eligible if i.playing]
        policy = self.cfg.get("src_policy")
        if playing:
            cur = by_id.get(self.current)
            if policy == "stay" and cur is not None and cur.playing:
                return cur
            if policy == "latest":
                best = max(playing, key=lambda i: self.started.get(i.aumid, 0))
            else:
                best = min(playing, key=lambda i: (rank(i), -self.started.get(i.aumid, 0)))
            self.current = best.aumid
            return best
        cur = by_id.get(self.current)
        if cur is not None:
            return cur
        best = max(eligible, key=lambda i: self.last_played.get(i.aumid, 0))
        self.current = best.aumid
        return best

    def cycle(self, eligible: List[SourceInfo]):
        ids = [i.aumid for i in eligible]
        if len(ids) < 2:
            return
        if self.manual in ids:                   # дальше по кругу, после последнего — снова авто
            k = ids.index(self.manual) + 1
            self.manual = ids[k] if k < len(ids) else None
        else:
            cur = self.current if self.current in ids else ids[0]
            self.manual = ids[(ids.index(cur) + 1) % len(ids)]


class MediaProvider(QObject):
    """Читает ВСЕ системные медиа-сессии, фильтрует их и показывает выбранную."""
    state_changed = Signal(object)
    sources_changed = Signal(object)         # список SourceInfo — для страницы «Источники»
    source_event = Signal(str)               # «Telegram: звук скрыт ...»

    def __init__(self, cfg):
        super().__init__()
        self.cfg = cfg
        self.rules, self.sel = SourceRules(cfg), Selector(cfg)
        self._loop = self._manager = self._PS = self._lock = None
        self._stop = False
        self._props = {}          # aumid -> (title, artist, t, props)
        self._track_key = None
        self._cover_ok, self._cover_tries = False, 0
        self._sig = None
        self._eligible = []
        self._warned = set()

    def start(self):
        threading.Thread(target=self._run, daemon=True, name="media").start()

    def stop(self):
        self._stop = True

    def _run(self):
        loop = asyncio.new_event_loop()
        self._loop = loop
        asyncio.set_event_loop(loop)
        try:
            loop.run_until_complete(self._poll())
        except Exception:
            log.exception("медиа-поток остановился")
            self.state_changed.emit(MediaState())

    async def _poll(self):
        from winsdk.windows.media.control import (
            GlobalSystemMediaTransportControlsSessionManager as SessionManager,
            GlobalSystemMediaTransportControlsSessionPlaybackStatus as PlaybackStatus)
        self._PS = PlaybackStatus
        self._lock = asyncio.Lock()
        self._manager = await SessionManager.request_async()
        while not self._stop:
            try:
                await self._cycle()
            except Exception:
                log.exception("не удалось прочитать медиа-сессии")
                self.state_changed.emit(MediaState())
            await asyncio.sleep(0.25)

    async def _cycle(self):
        async with self._lock:
            now = time.monotonic()
            sess, infos = {}, []
            for s in list(self._manager.get_sessions()):
                aumid = s.source_app_user_model_id or ""
                key, name = app_ident(aumid)
                cached = self._props.get(aumid)
                fresh = self.sel.current == aumid
                if cached is None or now - cached[2] > (0 if fresh else 1.5):
                    try:
                        p = await s.try_get_media_properties_async()
                        cached = (p.title or "", p.artist or p.album_artist or "", now, p)
                        self._props[aumid] = cached
                    except Exception:
                        cached = cached or ("", "", now, None)
                pb, tl = s.get_playback_info(), s.get_timeline_properties()
                playing = pb.playback_status == self._PS.PLAYING
                try:
                    dur = (tl.end_time - tl.start_time).total_seconds()
                    pos = tl.position.total_seconds()
                except Exception:
                    dur = pos = 0.0
                if playing:
                    try:
                        from datetime import datetime, timezone
                        pos += (datetime.now(timezone.utc) - tl.last_updated_time).total_seconds()
                    except Exception:
                        pass
                v, why = self.rules.verdict(key, cached[0], dur)
                infos.append(SourceInfo(key, name, aumid, cached[0], cached[1], playing, max(dur, 0.0), v, why, pos))
                sess[aumid] = (s, cached[3])
            self._remember(infos)
            eligible = [i for i in infos if i.verdict == "ok" and (i.title or i.artist)]
            self._eligible = eligible
            sel = self.sel.pick(eligible)
            self._emit_sources(infos)
            if sel is None:
                self._track_key = None
                self.state_changed.emit(MediaState())
                return
            s, props = sess[sel.aumid]
            tkey = f"{sel.aumid}|{sel.title}|{sel.artist}"
            if tkey != self._track_key:
                self._track_key, self._cover_ok, self._cover_tries = tkey, False, 0
            cover = None
            if not self._cover_ok and self._cover_tries < 8 and props is not None:
                self._cover_tries += 1
                cover = await self._thumb(props)
                self._cover_ok = bool(cover)
            dur = sel.duration
            pos = max(0.0, min(sel.pos, dur)) if dur > 0 else 0.0
            self.state_changed.emit(MediaState(
                True, tkey, sel.title, sel.artist, sel.playing, pos, dur, cover, sel.name, sel.key,
                sum(1 for i in eligible if i.playing), len(eligible)))

    def _remember(self, infos):
        known = self.cfg.get("src_known")
        changed = False
        for i in infos:
            if i.key not in known:
                known[i.key] = i.name
                changed = True
            if i.verdict != "ok" and i.playing and (i.key, i.reason) not in self._warned:
                self._warned.add((i.key, i.reason))
                self.source_event.emit(f"{i.name}: звук скрыт ({i.reason.lower()})")
        if changed:
            self.cfg.set("src_known", known)

    def _emit_sources(self, infos):
        sig = tuple((i.aumid, i.title, i.playing, i.verdict) for i in infos)
        if sig != self._sig:
            self._sig = sig
            self.sources_changed.emit(infos)

    async def _thumb(self, props) -> Optional[bytes]:
        try:
            from winsdk.windows.storage.streams import Buffer, DataReader, InputStreamOptions
            ref = props.thumbnail
            if ref is None:
                return None
            stream = await ref.open_read_async()
            size = stream.size
            if not size:
                return None
            buf = Buffer(size)
            await stream.read_async(buf, size, InputStreamOptions.READ_AHEAD)
            data = bytearray(buf.length)
            DataReader.from_buffer(buf).read_bytes(data)
            return bytes(data)
        except Exception:
            log.exception("не удалось получить обложку")
            return None

    # --- управление: команды идут именно выбранному источнику ------------------------------
    async def _call(self, name, *args):
        aumid = self.sel.current
        for s in list(self._manager.get_sessions()):
            if (s.source_app_user_model_id or "") == aumid:
                try:
                    await getattr(s, name)(*args)
                except Exception:
                    log.exception("команда %s не выполнена", name)
                break
        for delay in (0.04, 0.15):          # быстрый повторный опрос, чтобы интерфейс догнал
            await asyncio.sleep(delay)
            await self._cycle()

    def _submit(self, factory):
        if self._loop and self._manager:
            asyncio.run_coroutine_threadsafe(factory(), self._loop)

    def toggle(self): self._submit(lambda: self._call("try_toggle_play_pause_async"))
    def next(self): self._submit(lambda: self._call("try_skip_next_async"))
    def prev(self): self._submit(lambda: self._call("try_skip_previous_async"))
    def seek(self, seconds): self._submit(lambda: self._call("try_change_playback_position_async", int(seconds * 10_000_000)))

    def cycle_source(self):
        self.sel.cycle(self._eligible)
        self._submit(self._cycle)


class DemoProvider(QObject):
    """Фейковые источники для предпросмотра без Windows (--demo): Spotify, Chrome и «голосовое» из Telegram."""
    state_changed = Signal(object)
    sources_changed = Signal(object)
    source_event = Signal(str)
    TRACKS = [("Midnight City", "Neon Harbor", "#ff5d8f", "#3c45a5"), ("Glass Hours", "Low Tide", "#23a55a", "#0b3d2e"),
              ("Paper Moons", "Aurora Static", "#f0b232", "#7a2e0e")]
    DURATION = 214.0

    def __init__(self, cfg):
        super().__init__()
        self.cfg = cfg
        self.rules, self.sel = SourceRules(cfg), Selector(cfg)
        self._i, self._pos, self._playing, self._new = 0, 41.0, True, True
        self._eligible, self._sig, self._warned = [], None, set()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)

    def start(self): self._timer.start(250); self._emit()
    def stop(self): self._timer.stop()

    def _cover(self) -> bytes:
        _, _, c1, c2 = self.TRACKS[self._i]
        img = QImage(300, 300, QImage.Format_RGB32)
        qp = QPainter(img)
        qp.setRenderHint(QPainter.Antialiasing)
        g = QLinearGradient(0, 0, 300, 300)
        g.setColorAt(0, QColor(c1)); g.setColorAt(1, QColor(c2))
        qp.fillRect(img.rect(), g)
        qp.setPen(Qt.NoPen)
        qp.setBrush(QColor(255, 255, 255, 40)); qp.drawEllipse(QPointF(210, 90), 110, 110)
        qp.setBrush(QColor(0, 0, 0, 50)); qp.drawEllipse(QPointF(80, 230), 90, 90)
        qp.end()
        buf = QBuffer(); buf.open(QIODevice.WriteOnly); img.save(buf, "PNG")
        return bytes(buf.data())

    def _infos(self):
        t = self.TRACKS[self._i]
        raw = [("Spotify.exe", t[0], t[1], self._playing, self.DURATION, self._pos),
               ("chrome.exe", "Lo-fi beats to relax", "YouTube", False, 3600.0, 120.0),
               ("Telegram.exe", "Голосовое сообщение", "", True, 12.0, 3.0)]
        out = []
        for aumid, title, artist, playing, dur, pos in raw:
            key, name = app_ident(aumid)
            v, why = self.rules.verdict(key, title, dur)
            out.append(SourceInfo(key, name, aumid, title, artist, playing, dur, v, why, pos))
        return out

    def _emit(self):
        infos = self._infos()
        known = self.cfg.get("src_known")
        for i in infos:
            if i.key not in known:
                known[i.key] = i.name
                self.cfg.set("src_known", known)
            if i.verdict != "ok" and i.playing and (i.key, i.reason) not in self._warned:
                self._warned.add((i.key, i.reason))
                self.source_event.emit(f"{i.name}: звук скрыт ({i.reason.lower()})")
        sig = tuple((i.aumid, i.title, i.playing, i.verdict) for i in infos)
        if sig != self._sig:
            self._sig = sig
            self.sources_changed.emit(infos)
        self._eligible = [i for i in infos if i.verdict == "ok"]
        sel = self.sel.pick(self._eligible)
        if sel is None:
            self.state_changed.emit(MediaState())
            return
        cover = None
        if sel.key == "spotify" and self._new:
            cover, self._new = self._cover(), False
        self.state_changed.emit(MediaState(True, f"{sel.aumid}|{sel.title}", sel.title, sel.artist, sel.playing,
                                           sel.pos, sel.duration, cover, sel.name, sel.key,
                                           sum(1 for i in self._eligible if i.playing), len(self._eligible)))

    def _tick(self):
        if self._playing:
            self._pos += 0.25
            if self._pos >= self.DURATION:
                self.next()
                return
        self._emit()

    def toggle(self): self._playing = not self._playing; self._emit()
    def next(self): self._i = (self._i + 1) % len(self.TRACKS); self._pos, self._new = 0.0, True; self._emit()
    def prev(self): self._i = (self._i - 1) % len(self.TRACKS); self._pos, self._new = 0.0, True; self._emit()
    def seek(self, seconds): self._pos = seconds; self._emit()
    def cycle_source(self): self.sel.cycle(self._eligible); self._emit()
