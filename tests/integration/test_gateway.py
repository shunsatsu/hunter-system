import sqlite3
import threading

import pytest

from hunter_system.bootstrap.paths import AppPaths
from hunter_system.persistence.gateway import THREAD_NAME, DatabaseGateway


def test_runs_on_dedicated_thread_and_reuses_connection(app_paths: AppPaths) -> None:
    gw = DatabaseGateway(app_paths.db)
    try:
        name = gw.submit(lambda c: threading.current_thread().name).result()
        assert name.startswith(THREAD_NAME)
        assert threading.current_thread().name != name
        first = gw.submit(lambda c: id(c)).result()
        second = gw.submit(lambda c: id(c)).result()
        assert first == second
    finally:
        gw.shutdown()


def test_exclusive_closes_connection(app_paths: AppPaths) -> None:
    gw = DatabaseGateway(app_paths.db)
    try:
        conns: list[sqlite3.Connection] = []
        gw.submit(lambda c: conns.append(c)).result()
        gw.submit_exclusive(lambda: None).result()
        with pytest.raises(sqlite3.ProgrammingError):
            conns[0].execute("SELECT 1")  # conexão antiga foi fechada
        assert gw.submit(lambda c: c.execute("SELECT 1").fetchone()[0]).result() == 1
    finally:
        gw.shutdown()


def test_open_transaction_left_behind_is_rolled_back(app_paths: AppPaths) -> None:
    gw = DatabaseGateway(app_paths.db)
    try:
        gw.submit(lambda c: c.execute("CREATE TABLE t (x)")).result()
        gw.submit(lambda c: (c.execute("BEGIN"), c.execute("INSERT INTO t VALUES (1)"))).result()
        assert gw.submit(lambda c: c.execute("SELECT COUNT(*) FROM t").fetchone()[0]).result() == 0
    finally:
        gw.shutdown()


def test_errors_propagate_and_shutdown_is_idempotent(app_paths: AppPaths) -> None:
    gw = DatabaseGateway(app_paths.db)

    def boom(_c: sqlite3.Connection) -> None:
        raise ValueError("x")

    with pytest.raises(ValueError):
        gw.submit(boom).result()
    gw.shutdown()
    gw.shutdown()
    with pytest.raises(RuntimeError):
        gw.submit(lambda c: None)
