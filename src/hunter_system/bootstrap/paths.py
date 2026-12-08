"""Onde o SYSTEM guarda os dados do usuário (ADR-0006).

Padrão: %LOCALAPPDATA%\\HunterSystem\\
A variável de ambiente HUNTER_SYSTEM_HOME substitui esse caminho — os testes usam
isso para nunca tocar nos dados reais.
"""

from __future__ import annotations

import os
import sys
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


def resolve_paths(env: Mapping[str, str] | None = None, platform: str | None = None) -> AppPaths:
    """Pasta de dados por sistema operacional.

    - Windows: %LOCALAPPDATA%\\HunterSystem
    - macOS:   ~/Library/Application Support/HunterSystem
    - Linux:   $XDG_DATA_HOME/HunterSystem (padrão ~/.local/share/HunterSystem)
    """
    env = os.environ if env is None else env
    platform = sys.platform if platform is None else platform
    override = env.get(ENV_HOME)
    if override:
        return AppPaths(Path(override).expanduser().resolve())
    if platform == "win32":
        local = env.get("LOCALAPPDATA")
        if not local:
            raise RuntimeError(
                "A variável LOCALAPPDATA não está definida; não sei onde guardar os dados."
            )
        return AppPaths(Path(local) / APP_DIR_NAME)
    home = env.get("HOME")
    if not home:
        raise RuntimeError("A variável HOME não está definida; não sei onde guardar os dados.")
    if platform == "darwin":
        return AppPaths(Path(home) / "Library" / "Application Support" / APP_DIR_NAME)
    xdg = env.get("XDG_DATA_HOME")
    base = Path(xdg) if xdg and Path(xdg).is_absolute() else Path(home) / ".local" / "share"
    return AppPaths(base / APP_DIR_NAME)
