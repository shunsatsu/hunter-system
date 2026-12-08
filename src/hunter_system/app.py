"""Ponto de entrada do aplicativo: monta as peças e abre a janela principal."""

from __future__ import annotations

import logging
import sys
import threading

from PySide6.QtCore import QLockFile, QTimer
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QMessageBox

from hunter_system import APP_NAME, __version__
from hunter_system.bootstrap.logging_setup import LOG_FILE_NAME, configure_logging, install_excepthook
from hunter_system.bootstrap.paths import resolve_paths
from hunter_system.bootstrap.settings import SettingsStore
from hunter_system.i18n import t
from hunter_system.persistence.gateway import DatabaseGateway
from hunter_system.services.container import build_services
from hunter_system.ui.gc_guard import MainThreadGC
from hunter_system.ui.main_window import MainWindow
from hunter_system.ui.theme import ASSETS_DIR, build_qss

log = logging.getLogger("hunter_system")


APP_USER_MODEL_ID = "HunterSystem.SYSTEM"


def _set_windows_app_id() -> None:
    """No Windows, a barra de tarefas agrupa a janela pelo "AppUserModelID" do processo.

    Sem ele, rodando pelo Python (fora do .exe), a miniatura mostra o ícone do python.exe
    em vez do logo do SYSTEM. Em outros sistemas não faz nada.
    """
    if sys.platform != "win32":
        return
    try:
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_USER_MODEL_ID)
    except (AttributeError, OSError):  # pragma: no cover — Windows muito antigo
        log.debug("AppUserModelID indisponível")


def main(argv: list[str] | None = None) -> int:
    args = sys.argv if argv is None else argv
    if len(args) >= 3 and args[1] == "--self-test":
        from pathlib import Path

        from hunter_system.selftest import run_self_test

        return run_self_test(Path(args[2]))
    _set_windows_app_id()
    app = QApplication(args)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(__version__)
    app.setOrganizationName("HunterSystem")
    # Linux: liga a janela ao atalho hunter-system.desktop (ícone certo na barra/dock).
    app.setDesktopFileName("hunter-system")
    # Mesmo desenho do instalador e do .exe (packaging/make_icon.py): .ico no Windows, .png nos outros.
    app.setWindowIcon(QIcon(str(ASSETS_DIR / ("system.ico" if sys.platform == "win32" else "system.png"))))
    # Antes de qualquer thread de trabalho existir: o GC só roda na thread da interface.
    gc_guard = MainThreadGC(parent=app)

    try:
        paths = resolve_paths()
        paths.ensure()
    except (OSError, RuntimeError) as exc:
        QMessageBox.critical(None, t("app.title"), t("app.data_dir_error", detail=str(exc)))
        return 1

    configure_logging(paths)
    log_file = paths.logs / LOG_FILE_NAME

    def show_unexpected(_exc: BaseException) -> None:
        if threading.current_thread() is threading.main_thread():
            QMessageBox.critical(None, t("error.title"), t("error.unexpected", log=str(log_file)))

    install_excepthook(show_unexpected)
    log.info("Iniciando %s %s (dados em %s)", APP_NAME, __version__, paths.root)

    # Impede duas instâncias escrevendo no mesmo banco.
    lock = QLockFile(str(paths.lock_file))
    if not lock.tryLock(200):
        log.warning("Outra instância já está em execução")
        QMessageBox.warning(None, t("app.title"), t("app.already_running"))
        return 2

    store = SettingsStore(paths.settings_file)
    warnings = store.load()
    app.setStyleSheet(build_qss(store.current))

    gateway = DatabaseGateway(paths.db)
    services = build_services(paths, gateway, lambda: store.current)
    window = MainWindow(services, store, paths)
    window.showMaximized()  # v0.6.0: abre ocupando a tela toda
    for warning in warnings:
        window.statusBar().showMessage(t("app.settings_warning", detail=warning), 10000)
    QTimer.singleShot(0, window.start)

    try:
        code = app.exec()
    finally:
        services.ai.shutdown()
        gateway.shutdown()
        gc_guard.stop()
        lock.unlock()
        log.info("Encerrado")
    return code
