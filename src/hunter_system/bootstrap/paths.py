"""Onde o SYSTEM guarda os dados do usuário (ADR-0006).

Padrão: %LOCALAPPDATA%\\HunterSystem\\
A variável de ambiente HUNTER_SYSTEM_HOME substitui esse caminho — os testes usam
isso para nunca tocar nos dados reais.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

APP_DIR_NAME = "HunterSystem"
ENV_HOME = "HUNTER_SYSTEM_HOME"


@dataclass(frozen=True)
class AppPaths:
    root: Path

    @property
    def data(self) -> Path:
        return self.root / "data"

    @property
    def db(self) -> Path:
        return self.data / "system.db"

    @property
    def backups(self) -> Path:
        return self.data / "backups"

    @property
    def exports(self) -> Path:
        return self.data / "exports"

    @property
    def attachments(self) -> Path:
        return self.data / "attachments"

    @property
    def logs(self) -> Path:
        return self.root / "logs"

    @property
    def cache(self) -> Path:
        return self.root / "cache"

    @property
    def settings_dir(self) -> Path:
        return self.root / "settings"

    @property
    def settings_file(self) -> Path:
        return self.settings_dir / "settings.json"

    @property
    def lock_file(self) -> Path:
        return self.root / "system.lock"

    def ensure(self) -> None:
        """Cria as pastas que faltarem. Nunca apaga nada."""
        for folder in (
            self.data,
            self.backups,
            self.exports,
            self.attachments,
            self.logs,
            self.cache,
            self.settings_dir,
        ):
            folder.mkdir(parents=True, exist_ok=True)


def resolve_paths(env: Mapping[str, str] | None = None) -> AppPaths:
    env = os.environ if env is None else env
    override = env.get(ENV_HOME)
    if override:
        return AppPaths(Path(override).expanduser().resolve())
    local = env.get("LOCALAPPDATA")
    if not local:
        raise RuntimeError(
            "A variável LOCALAPPDATA não está definida; não sei onde guardar os dados."
        )
    return AppPaths(Path(local) / APP_DIR_NAME)
