"""Preferências do aplicativo, guardadas em <dados>\\settings\\settings.json.

Aqui ficam apenas preferências de interface e de manutenção, necessárias antes de o
banco abrir. Regras de progressão (valores de XP, curva de nível) ficarão no banco,
com histórico auditável, a partir da Fase 2.

Regras de segurança:
- arquivo ausente → valores padrão;
- arquivo corrompido → é renomeado para *.corrupt-<data>.json (nunca apagado) e
  usam-se os valores padrão;
- valor inválido em um campo → só aquele campo volta ao padrão;
- gravação atômica: escreve num arquivo temporário e substitui de uma vez.
"""

from __future__ import annotations

import json
import logging
import os
from dataclasses import asdict, dataclass, fields, replace
from pathlib import Path

from hunter_system.clock import utc_now

log = logging.getLogger(__name__)

SETTINGS_FORMAT = 1
RETENTION_MIN = 1
RETENTION_MAX = 100


@dataclass(frozen=True)
class Settings:
    animations_enabled: bool = True
    reduce_effects: bool = False
    auto_backup_daily: bool = True
    backup_retention: int = 10

    def validated(self) -> Settings:
        """Devolve uma cópia válida ou levanta ValueError explicando o problema."""
        if not RETENTION_MIN <= self.backup_retention <= RETENTION_MAX:
            raise ValueError(
                f"A retenção de backups deve ficar entre {RETENTION_MIN} e {RETENTION_MAX}."
            )
        return self


def _from_raw(raw: object) -> tuple[Settings, list[str]]:
    warnings: list[str] = []
    defaults = Settings()
    if not isinstance(raw, dict):
        return defaults, ["Configurações em formato inesperado; usando os valores padrão."]

    values: dict[str, object] = {}
    for f in fields(Settings):
        if f.name not in raw:
            continue
        value = raw[f.name]
        default = getattr(defaults, f.name)
        # `type(...) is` evita aceitar True como inteiro (bool é subclasse de int).
        if type(value) is not type(default):
            warnings.append(f"Configuração '{f.name}' inválida; usando o padrão.")
            continue
        values[f.name] = value

    settings = replace(defaults, **values)
    try:
        settings.validated()
    except ValueError as exc:
        warnings.append(f"{exc} Usando o padrão.")
        settings = replace(settings, backup_retention=defaults.backup_retention)
    return settings, warnings


def load_settings(path: Path) -> tuple[Settings, list[str]]:
    if not path.exists():
        return Settings(), []
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        quarantine = path.with_name(f"{path.stem}.corrupt-{utc_now():%Y%m%d-%H%M%S}.json")
        try:
            os.replace(path, quarantine)
            where = f" O arquivo original foi preservado em {quarantine.name}."
        except OSError:
            where = ""
        log.warning("Arquivo de configurações ilegível (%s)", exc)
        return Settings(), [f"Arquivo de configurações ilegível; usando os valores padrão.{where}"]

    if isinstance(raw, dict):
        raw.pop("format", None)
    settings, warnings = _from_raw(raw)
    for w in warnings:
        log.warning(w)
    return settings, warnings


def save_settings(path: Path, settings: Settings) -> None:
    settings.validated()
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {"format": SETTINGS_FORMAT, **asdict(settings)}
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)


class SettingsStore:
    """Guarda as configurações atuais em memória e as persiste ao salvar."""

    def __init__(self, path: Path) -> None:
        self._path = path
        self._current = Settings()

    @property
    def current(self) -> Settings:
        return self._current

    def load(self) -> list[str]:
        self._current, warnings = load_settings(self._path)
        return warnings

    def save(self, settings: Settings) -> None:
        save_settings(self._path, settings)
        self._current = settings
        log.info("Configurações salvas: %s", asdict(settings))
