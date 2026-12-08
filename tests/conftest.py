"""Fixtures compartilhadas.

Segurança: `_isolate_home` roda em TODOS os testes e aponta HUNTER_SYSTEM_HOME para
uma pasta temporária, garantindo que nenhum teste toque nos dados reais.
"""

from __future__ import annotations

import gc
import sqlite3
from collections.abc import Iterator
from pathlib import Path

import pytest

from hunter_system.bootstrap.paths import ENV_HOME, AppPaths
from hunter_system.persistence.db import open_connection
from hunter_system.persistence.migrations.runner import migrate

from fake_ai import fake  # noqa: F401 — fixture do servidor de IA falso


def pytest_configure(config: pytest.Config) -> None:
    """Mesma regra do app (ui/gc_guard.py): o GC nunca roda sozinho numa thread de trabalho.

    Sem isso, a coleta podia cair na thread do banco e destruir objetos do Qt → falha de
    segmentação (visto no Linux). Aqui a coleta acontece entre os testes, na thread principal.
    """
    gc.disable()


@pytest.hookimpl(trylast=True)
def pytest_runtest_teardown(item: pytest.Item, nextitem: pytest.Item | None) -> None:
    gc.collect()


@pytest.fixture(autouse=True)
def _isolate_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    home = tmp_path / "home"
    monkeypatch.setenv(ENV_HOME, str(home))
    return home


@pytest.fixture
def app_paths(_isolate_home: Path) -> AppPaths:
    paths = AppPaths(_isolate_home)
    paths.ensure()
    return paths


@pytest.fixture
def conn(app_paths: AppPaths) -> Iterator[sqlite3.Connection]:
    c = open_connection(app_paths.db)
    yield c
    c.close()


@pytest.fixture
def migrated_conn(conn: sqlite3.Connection) -> sqlite3.Connection:
    migrate(conn)
    return conn


@pytest.fixture(autouse=True)
def _memory_credentials(monkeypatch: pytest.MonkeyPatch) -> None:
    """Nenhum teste toca no Gerenciador de Credenciais real do Windows."""
    from hunter_system.bootstrap.credentials import MemoryCredentialStore

    monkeypatch.setattr("hunter_system.services.container.default_store", MemoryCredentialStore)
