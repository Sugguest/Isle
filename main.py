"""Isle — точка входа."""
import sys

from PySide6.QtGui import QFont
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication

from app import theme as T
from app.appearance import ProfileScheduler
from app.audio import AudioAnalyzer
from app.config import Config
from app.constants import APP_NAME, IS_WINDOWS, SINGLE_INSTANCE_KEY, setup_logging
from app.hotkeys import HotkeyManager
from app.icon import make_app_icon
from app.island import IslandWidget
from app.main_window import MainWindow
from app.media import DemoProvider, MediaProvider
from app.notify import Notifier
from app.tray import Tray
from app.updater import Updater


def main() -> int:
    log = setup_logging()
    demo = "--demo" in sys.argv or not IS_WINDOWS
    minimized = "--minimized" in sys.argv

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setQuitOnLastWindowClosed(False)

    # одна копия приложения: повторный запуск просто показывает окно первой
    sock = QLocalSocket()
    sock.connectToServer(SINGLE_INSTANCE_KEY)
    if sock.waitForConnected(200):
        sock.write(b"show"); sock.flush(); sock.waitForBytesWritten(500)
        return 0
    QLocalServer.removeServer(SINGLE_INSTANCE_KEY)
    server = QLocalServer()
    server.listen(SINGLE_INSTANCE_KEY)

    app.setFont(QFont(T.FONT, 10))
    app.setWindowIcon(make_app_icon())

    cfg = Config()
    media = DemoProvider(cfg) if demo else MediaProvider(cfg)
    audio = AudioAnalyzer()
    updater = Updater()
    notifier = Notifier(cfg)
    scheduler = ProfileScheduler(cfg)
    window = MainWindow(cfg, media, audio, updater, notifier, scheduler)
    island = IslandWidget(cfg, media, audio)
    island.open_requested.connect(window.show_window)
    window.island = island
    server.newConnection.connect(lambda: (server.nextPendingConnection(), window.show_window()))
    tray = Tray(window, cfg)

    hotkeys = HotkeyManager(
        cfg,
        {"play": media.toggle, "next": media.next, "prev": media.prev,
         "island": lambda: cfg.set("island_enabled", not cfg.get("island_enabled")), "window": window.show_window},
        lambda label, text: notifier.push("Не удалось назначить сочетание", f"«{text}» ({label}) занято другой программой", "warn"))

    media.start()
    if not demo:
        audio.start()
    window.season_check()
    scheduler.check()
    if cfg.get("check_updates") and not demo:
        window.check_updates(silent=True)
    if not minimized:
        window.show()

    def cleanup():
        media.stop(); audio.stop(); cfg.save()
    app.aboutToQuit.connect(cleanup)
    log.info("Isle запущен (demo=%s)", demo)
    code = app.exec()
    del tray, hotkeys
    return code


if __name__ == "__main__":
    sys.exit(main())
