"""Portão único de acesso ao banco: uma thread de trabalho, uma conexão (ADR-0002).

Toda operação de banco é enviada para cá e roda fora da thread da interface.
Como existe só um worker, as escritas nunca concorrem entre si.
"""

from __future__ import annotations

import logging
import sqlite3
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path
from typing import TypeVar

from hunter_system.persistence.db import open_connection

T = TypeVar("T")
log = logging.getLogger(__name__)

THREAD_NAME = "hunter-db"


class DatabaseGateway:
    def __init__(
        self,
        db_path: Path,
        connect: Callable[[Path], sqlite3.Connection] = open_connection,
    ) -> None:
        self._db_path = db_path
        self._connect = connect
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix=THREAD_NAME)
        self._conn: sqlite3.Connection | None = None
        self._closed = False

    def submit(self, fn: Callable[[sqlite3.Connection], T]) -> Future[T]:
        """Executa `fn(conn)` na thread do banco (abre a conexão se necessário)."""
        self._ensure_open()
        return self._executor.submit(self._with_connection, fn)

    def submit_exclusive(self, fn: Callable[[], T]) -> Future[T]:
        """Fecha a conexão e executa `fn()` na thread do banco (ex.: restauração de backup)."""
        self._ensure_open()
        return self._executor.submit(self._without_connection, fn)

    def shutdown(self) -> None:
        if self._closed:
            return
        self._closed = True
        try:
            self._executor.submit(self._close_connection).result()
        finally:
            self._executor.shutdown(wait=True)

    # -- executados na thread do banco ------------------------------------
    def _with_connection(self, fn: Callable[[sqlite3.Connection], T]) -> T:
        if self._conn is None:
            self._conn = self._connect(self._db_path)
        try:
            return fn(self._conn)
        finally:
            if self._conn is not None and self._conn.in_transaction:
                log.error("Operação terminou com transação aberta; desfazendo.")
                self._conn.execute("ROLLBACK")

    def _without_connection(self, fn: Callable[[], T]) -> T:
        self._close_connection()
        return fn()

    def _close_connection(self) -> None:
        if self._conn is not None:
            try:
                self._conn.close()
            finally:
                self._conn = None

    def _ensure_open(self) -> None:
        if self._closed:
            raise RuntimeError("O acesso ao banco já foi encerrado.")
