"""Efeitos sonoros ORIGINAIS do SYSTEM, sintetizados por código (estilo "interface holográfica").

Nenhum som é copiado de obra alguma: cada efeito é gerado aqui com senos, harmônicos e envelopes,
gravado como WAV em <dados>\\cache\\sounds (com o volume já aplicado) e tocado de forma assíncrona
pelo `winsound` do Windows. Fora do Windows, ou sem permissão de escrita, tudo vira silêncio — som
nunca derruba a interface.
"""

from __future__ import annotations

import io
import logging
import math
import struct
import sys
import threading
import time
import wave
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

log = logging.getLogger(__name__)

RATE = 22_050
SOUND_VERSION = 1  # muda o nome dos arquivos quando a síntese mudar

# nome → (prioridade, intervalo mínimo entre repetições em segundos)
SOUNDS: dict[str, tuple[int, float]] = {
    "scroll": (0, 0.09),
    "click": (1, 0.04),
    "notify": (2, 0.25),
    "success": (3, 0.3),
    "alert": (3, 0.3),
    "error": (3, 0.3),
    "level_up": (4, 0.5),
}
INTERFACE_SOUNDS = ("scroll", "click")


# ---------------------------------------------------------------------------- síntese
@dataclass(frozen=True)
class Tone:
    start: float  # s
    length: float  # s
    freq: float  # Hz
    end_freq: float | None = None  # glissando
    amp: float = 1.0
    harmonics: tuple[float, ...] = (1.0,)  # amplitude do 1º, 2º, 3º… harmônico
    attack: float = 0.004
    decay: float = 6.0  # quanto maior, mais rápido some
    vibrato: float = 0.0  # profundidade em Hz (≈ 6 Hz de taxa)


def _render(tones: list[Tone], total: float) -> list[float]:
    n = int(total * RATE)
    buf = [0.0] * n
    for tone in tones:
        first = int(tone.start * RATE)
        count = min(int(tone.length * RATE), n - first)
        phase = 0.0
        for i in range(count):
            x = i / RATE
            f = tone.freq if tone.end_freq is None else tone.freq + (tone.end_freq - tone.freq) * (x / tone.length)
            if tone.vibrato:
                f += tone.vibrato * math.sin(2 * math.pi * 6.0 * x)
            phase += 2 * math.pi * f / RATE
            env = min(1.0, x / tone.attack) * math.exp(-tone.decay * x)
            # cauda curta para não estalar no fim
            tail = min(1.0, (count - i) / (0.006 * RATE))
            s = sum(h * math.sin(phase * (k + 1)) for k, h in enumerate(tone.harmonics))
            buf[first + i] += tone.amp * env * tail * s
    return buf


def _recipe(name: str) -> tuple[list[Tone], float]:
    glass = (1.0, 0.0, 0.25, 0.0, 0.08)  # timbre "vidro" (ímpares suaves)
    if name == "click":
        return [Tone(0, 0.03, 2400, 1900, 0.55, glass, 0.001, 90),
                Tone(0, 0.02, 4800, None, 0.15, (1.0,), 0.001, 140)], 0.04
    if name == "scroll":
        return [Tone(0, 0.018, 3200, 2900, 0.25, (1.0,), 0.001, 160)], 0.025
    if name == "notify":
        return [Tone(0, 0.32, 1046.5, None, 0.5, (1.0, 0.3, 0.12), 0.006, 9),
                Tone(0.06, 0.3, 1568, None, 0.25, (1.0, 0.2), 0.006, 10)], 0.4
    if name == "success":
        return [Tone(0, 0.14, 784, None, 0.5, glass, 0.004, 12),
                Tone(0.09, 0.38, 1174.7, None, 0.5, glass, 0.004, 7, 2.0)], 0.5
    if name == "alert":
        tones = []
        for k in range(2):
            t0 = k * 0.2
            tones += [Tone(t0, 0.09, 880, None, 0.45, (1.0, 0.0, 0.33), 0.003, 8),
                      Tone(t0 + 0.09, 0.1, 1318.5, None, 0.45, (1.0, 0.0, 0.33), 0.003, 8)]
        return tones, 0.42
    if name == "error":
        return [Tone(0, 0.16, 466.2, 440, 0.5, (1.0, 0.45, 0.2), 0.004, 8),
                Tone(0.15, 0.3, 349.2, 311.1, 0.5, (1.0, 0.45, 0.2), 0.004, 7)], 0.48
    if name == "level_up":
        notes = (523.25, 659.25, 783.99, 1046.5)
        tones = [Tone(i * 0.075, 0.2, f, None, 0.4, glass, 0.003, 10) for i, f in enumerate(notes)]
        chord_start = 0.3
        tones += [Tone(chord_start, 0.9, f, None, 0.28, (1.0, 0.25, 0.1), 0.02, 3.2, 3.0)
                  for f in (1046.5, 1318.5, 1568.0, 2093.0)]
        tones.append(Tone(chord_start, 0.7, 1046.5 * 1.004, None, 0.15, (1.0,), 0.03, 3.5))  # brilho (desafinado)
        return tones, 1.25
    raise KeyError(name)


def synthesize(name: str, volume: int) -> bytes:
    """WAV 16 bits mono com o volume (0–100) já aplicado."""
    tones, total = _recipe(name)
    buf = _render(tones, total)
    peak = max((abs(v) for v in buf), default=1.0) or 1.0
    gain = 0.9 / peak * (max(0, min(100, volume)) / 100) ** 1.5  # curva perceptiva
    frames = b"".join(struct.pack("<h", int(max(-1.0, min(1.0, v * gain)) * 32767)) for v in buf)
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(frames)
    return out.getvalue()


def duration(name: str) -> float:
    return _recipe(name)[1]


# ---------------------------------------------------------------------------- reprodução
def _winsound_play(path: Path) -> None:
    import winsound

    winsound.PlaySound(str(path), winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)


class SoundPlayer:
    """Toca os efeitos respeitando as preferências, prioridade e limite de repetição."""

    def __init__(self, folder: Path, backend: Callable[[Path], None] | None = None) -> None:
        self.folder = folder
        self.backend = backend if backend is not None else (_winsound_play if sys.platform == "win32" else None)
        self.enabled = True
        self.volume = 40
        self.interface = True
        self._last: dict[str, float] = {}
        self._busy_until = 0.0
        self._busy_priority = -1
        self._broken = False

    def configure(self, *, enabled: bool, volume: int, interface: bool) -> None:
        self.enabled, self.volume, self.interface = enabled, volume, interface

    def warm_up(self) -> None:
        """Prepara os arquivos em segundo plano (o de subir de nível leva ~0,2 s para sintetizar)."""
        if self.backend is None or not self.enabled:
            return
        threading.Thread(target=lambda: [self.path_for(n) for n in SOUNDS], name="sound-warmup", daemon=True).start()

    def path_for(self, name: str) -> Path | None:
        path = self.folder / f"{name}-v{SOUND_VERSION}-{self.volume}.wav"
        if path.exists():
            return path
        try:
            self.folder.mkdir(parents=True, exist_ok=True)
            tmp = path.with_name(f"{path.stem}-{threading.get_ident()}.tmp")
            tmp.write_bytes(synthesize(name, self.volume))
            tmp.replace(path)
            return path
        except OSError as exc:
            log.warning("Não foi possível preparar o som %s: %s", name, exc)
            return None

    def play(self, name: str, *, force: bool = False) -> bool:
        """Devolve True se o som foi enviado para tocar."""
        if name not in SOUNDS or self.backend is None or self._broken:
            return False
        if not force and (not self.enabled or self.volume <= 0 or (name in INTERFACE_SOUNDS and not self.interface)):
            return False
        priority, gap = SOUNDS[name]
        now = time.monotonic()
        if not force:
            if now - self._last.get(name, -1e9) < gap:
                return False
            # um som mais importante tocando não é cortado por um menos importante (o winsound toca um por vez)
            if now < self._busy_until and priority < self._busy_priority:
                return False
        path = self.path_for(name)
        if path is None:
            return False
        try:
            self.backend(path)
        except Exception as exc:  # noqa: BLE001 — sem som, mas o app segue
            log.warning("Falha ao tocar som (%s); sons desativados nesta sessão.", exc)
            self._broken = True
            return False
        self._last[name] = now
        self._busy_until = now + duration(name)
        self._busy_priority = priority
        return True


def sound_for_kind(kind: str, priority: str) -> str | None:
    """Som de cada tipo de notificação do Sistema."""
    if kind in ("level_up", "rank_up", "skill_mastered", "boss_cleared", "awakening_completed"):
        return "level_up"
    if kind in ("skill_lost", "boss_failed"):
        return "error"
    if kind in ("mission_completed", "dungeon_cleared", "project_completed", "event_completed", "skill_unlocked",
                "achievement_unlocked", "title_obtained"):
        return "success"
    if priority == "important":
        return "alert"
    if priority == "normal":
        return "notify"
    return None
