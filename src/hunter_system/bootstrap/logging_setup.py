"""Configuração de logs: arquivo rotativo em <dados>\\logs\\system.log.

Os logs servem para diagnóstico. Não registre neles senhas, chaves de API ou o
conteúdo de evidências pessoais.
"""

from __future__ import annotations

import logging
import sys
import threading
from collections.abc import Callable
from logging.handlers import RotatingFileHandler
from types import TracebackType

from hunter_system.bootstrap.paths import AppPaths

LOG_FILE_NAME = "system.log"
_FORMAT = "%(asctime)s %(levelname)-8s [%(threadName)s] %(name)s: %(message)s"
_HANDLER_TAG = "_hunter_system_handler"

log = logging.getLogger("hunter_system")


def configure_logging(paths: AppPaths, level: int = logging.INFO) -> None:
    """Adiciona os handlers do app ao logger raiz (idempotente)."""
    root = logging.getLogger()
    root.setLevel(level)
    if any(getattr(h, _HANDLER_TAG, False) for h in root.handlers):
        return

    formatter = logging.Formatter(_FORMAT)
    file_handler = RotatingFileHandler(
        paths.logs / LOG_FILE_NAME, maxBytes=1_000_000, backupCount=5, encoding="utf-8"
    )
    file_handler.setFormatter(formatter)
    setattr(file_handler, _HANDLER_TAG, True)
    root.addHandler(file_handler)

    # No executável sem console (--windowed) não existe stderr.
    if sys.stderr is not None:
        stream = logging.StreamHandler()
        stream.setFormatter(formatter)
        setattr(stream, _HANDLER_TAG, True)
        root.addHandler(stream)


def install_excepthook(on_main_thread_error: Callable[[BaseException], None] | None = None) -> None:
    """Registra no log qualquer exceção não tratada (thread principal e threads de trabalho)."""

    def hook(
        exc_type: type[BaseException],
        exc: BaseException,
        tb: TracebackType | None,
    ) -> None:
        if issubclass(exc_type, KeyboardInterrupt):
            sys.__excepthook__(exc_type, exc, tb)
            return
        log.critical("Erro não tratado", exc_info=(exc_type, exc, tb))
        if on_main_thread_error is not None:
            try:
                on_main_thread_error(exc)
            except Exception:  # noqa: BLE001 - o próprio aviso não pode derrubar o app
                log.exception("Falha ao exibir o aviso de erro")

    def thread_hook(args: threading.ExceptHookArgs) -> None:
        log.critical(
            "Erro não tratado na thread %s",
            getattr(args.thread, "name", "?"),
            exc_info=(args.exc_type, args.exc_value, args.exc_traceback),  # type: ignore[arg-type]
        )

    sys.excepthook = hook
    threading.excepthook = thread_hook
