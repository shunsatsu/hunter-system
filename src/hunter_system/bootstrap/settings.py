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

SETTINGS_FORMAT = 2  # 2 = v0.6.0 (aparência A3; sons de interface passam a vir desligados)
RETENTION_MIN = 1
RETENTION_MAX = 100
NOTIFICATION_MODES = ("all", "important", "silent")
TOAST_MIN, TOAST_MAX = 2, 15
FONT_SCALE_MIN, FONT_SCALE_MAX = 70, 170  # v0.8.0: escala da interface (zoom)
VOLUME_MIN, VOLUME_MAX = 0, 100
# v0.6.0: aparência
BACKGROUNDS = ("veias", "descargas")
ACCENT_COLORS = ("verde", "vermelho", "azul", "roxo", "rosa", "custom")
BORDER_STYLES = ("giro", "respira", "corrente", "holo")
SOUNDS_FOLDER_MAX = 400


def is_hex_color(value: str) -> bool:
    if len(value) != 7 or not value.startswith("#"):
        return False
    try:
        int(value[1:], 16)
    except ValueError:
        return False
    return True


@dataclass(frozen=True)
class Settings:
    animations_enabled: bool = True
    reduce_effects: bool = False
    auto_backup_daily: bool = True
    backup_retention: int = 10
    # Fase 5: notificações e acessibilidade
    notifications_mode: str = "all"  # all | important | silent
    toast_seconds: int = 5
    font_scale: int = 100  # % do tamanho base
    # v0.3.0: tutoriais de uso
    tutorials_enabled: bool = True  # mostrar o tutorial na primeira visita a cada tela
    tutorials_seen: str = ""  # chaves das telas já apresentadas, separadas por vírgula
    # v0.5.0: efeitos sonoros originais
    sounds_enabled: bool = True
    sound_volume: int = 40  # %
    sound_interface: bool = False  # cliques e rolagem (desligados por padrão desde a v0.6.0)
    # v0.6.0: aparência A3 e sons aprovados
    background: str = "veias"  # fundo animado: veias | descargas
    accent_color: str = "azul"  # verde | vermelho | azul | roxo | rosa | custom
    custom_color: str = "#4cc3ff"  # usada quando accent_color == "custom"
    border_style: str = "giro"  # contorno das janelas: giro | respira | corrente | holo
    sound_typing: bool = False  # som a cada letra quando o Sistema escreve
    sounds_folder: str = ""  # pasta com sons personalizados (opcional; só neste computador)

    def seen_tutorials(self) -> frozenset[str]:
        return frozenset(k for k in self.tutorials_seen.split(",") if k)

    def with_tutorial_seen(self, key: str) -> Settings:
        return replace(self, tutorials_seen=",".join(sorted(self.seen_tutorials() | {key})))

    def problems(self) -> dict[str, str]:
        """Campo → mensagem, para cada valor fora do permitido."""
        found: dict[str, str] = {}
        if not RETENTION_MIN <= self.backup_retention <= RETENTION_MAX:
            found["backup_retention"] = f"A retenção de backups deve ficar entre {RETENTION_MIN} e {RETENTION_MAX}."
        if self.notifications_mode not in NOTIFICATION_MODES:
            found["notifications_mode"] = "Modo de notificação inválido."
        if not TOAST_MIN <= self.toast_seconds <= TOAST_MAX:
            found["toast_seconds"] = f"A duração dos avisos deve ficar entre {TOAST_MIN} e {TOAST_MAX} segundos."
        if not FONT_SCALE_MIN <= self.font_scale <= FONT_SCALE_MAX:
            found["font_scale"] = f"A escala da interface deve ficar entre {FONT_SCALE_MIN}% e {FONT_SCALE_MAX}%."
        if not VOLUME_MIN <= self.sound_volume <= VOLUME_MAX:
            found["sound_volume"] = f"O volume deve ficar entre {VOLUME_MIN}% e {VOLUME_MAX}%."
        if self.background not in BACKGROUNDS:
            found["background"] = "Fundo animado inválido."
        if self.accent_color not in ACCENT_COLORS:
            found["accent_color"] = "Cor inválida."
        if not is_hex_color(self.custom_color):
            found["custom_color"] = "A cor personalizada deve estar no formato #RRGGBB."
        if self.border_style not in BORDER_STYLES:
            found["border_style"] = "Contorno das janelas inválido."
        if len(self.sounds_folder) > SOUNDS_FOLDER_MAX or any(c in self.sounds_folder for c in "\r\n\0"):
            found["sounds_folder"] = "Pasta de sons inválida."
        if len(self.tutorials_seen) > 2000 or not all(k.replace("_", "").isalnum() for k in self.seen_tutorials()):
            found["tutorials_seen"] = "Lista de tutoriais vistos inválida."
        return found

    def validated(self) -> Settings:
        """Devolve uma cópia válida ou levanta ValueError explicando o problema."""
        found = self.problems()
        if found:
            raise ValueError(" ".join(found.values()))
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
    found = settings.problems()
    for name, message in found.items():
        warnings.append(f"{message} Usando o padrão.")
    if found:
        settings = replace(settings, **{name: getattr(defaults, name) for name in found})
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
        old_format = raw.pop("format", 1)
        if old_format == 1:
            # v0.6.0: os sons de clique/rolagem passam a começar desligados, inclusive para quem já usava.
            raw.pop("sound_interface", None)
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
