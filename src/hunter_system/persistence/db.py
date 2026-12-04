"""Abertura de conexões e controle de transações (ADR-0002).

- `autocommit=True`: o módulo sqlite3 não abre transações escondidas.
  Toda escrita acontece dentro de `transaction(conn)`, que usa BEGIN IMMEDIATE.
- PRAGMAs obrigatórios são aplicados e conferidos em toda conexão.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from hunter_system.errors import DatabaseCorruptError, DatabaseError

BUSY_TIMEOUT_MS = 5000


def open_connection(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path, autocommit=True, timeout=BUSY_TIMEOUT_MS / 1000)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute(f"PRAGMA busy_timeout = {BUSY_TIMEOUT_MS}")
        journal_mode = conn.execute("PRAGMA journal_mode = WAL").fetchone()[0]
        conn.execute("PRAGMA synchronous = NORMAL")
        foreign_keys = conn.execute("PRAGMA foreign_keys").fetchone()[0]
    except sqlite3.OperationalError as exc:
        conn.close()
        raise DatabaseError(f"Não foi possível abrir o banco de dados: {exc}") from exc
    except sqlite3.DatabaseError as exc:
        conn.close()
        raise DatabaseCorruptError(
            "O arquivo do banco de dados está danificado ou não é um banco do SYSTEM."
        ) from exc

    if foreign_keys != 1:
        conn.close()
        raise DatabaseError("O SQLite recusou ativar as chaves estrangeiras.")
    if str(journal_mode).lower() != "wal":
        conn.close()
        raise DatabaseError(f"O SQLite recusou o modo WAL (modo atual: {journal_mode}).")
    return conn


def quick_check(conn: sqlite3.Connection) -> list[str]:
    """Verificação rápida de integridade. Lista vazia = banco íntegro."""
    try:
        rows = [r[0] for r in conn.execute("PRAGMA quick_check")]
    except sqlite3.DatabaseError as exc:
        return [str(exc)]
    return [] if rows == ["ok"] else rows


@contextmanager
def transaction(conn: sqlite3.Connection) -> Iterator[sqlite3.Connection]:
    """Executa um bloco como uma única transação: tudo é gravado ou nada é."""
    if conn.in_transaction:
        raise RuntimeError("Transação aninhada não é permitida.")
    conn.execute("BEGIN IMMEDIATE")
    try:
        yield conn
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    else:
        conn.execute("COMMIT")
