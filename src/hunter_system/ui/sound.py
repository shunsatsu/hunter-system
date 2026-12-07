"""Efeitos sonoros ORIGINAIS do SYSTEM.

- Os sons de eventos (v0.6.0) são arquivos WAV criados por síntese própria — o código que os gera
  está em tools/sounds/ e recria cada arquivo byte a byte. Nenhum som é copiado de obra alguma.
- Clique e rolagem continuam sintetizados aqui mesmo (e vêm desligados por padrão).
- Pasta personalizada (opcional): um arquivo com o nome do evento (ex.: "nivel.wav") substitui o
  som padrão. Os arquivos do usuário ficam só neste computador.

Cada som é gravado em <dados>\\cache\\sounds com o volume já aplicado e tocado de forma assíncrona pelo
`winsound` do Windows (um som por vez). Fora do Windows, ou sem permissão de escrita, tudo vira
silêncio — som nunca derruba a interface.
"""

from __future__ import annotations

import array
import hashlib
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

RATE = 22_050  # dos sons sintetizados (clique e rolagem)
SOUND_VERSION = 2  # muda o nome dos arquivos de cache quando os sons mudarem
SOUNDS_DIR = Path(__file__).resolve().parent / "sounds"
BUSY_MAX = 1.5  # s: depois disso um som menos importante já pode interromper a cauda do anterior
TYPING_GAIN = 0.5

# nome → (prioridade, intervalo mínimo entre repetições em segundos)
SOUNDS: dict[str, tuple[int, float]] = {
    "scroll": (0, 0.09),
    "click": (1, 0.04),
    "xp": (2, 0.25),
    "new_mission": (2, 0.3),
    "notice": (3, 0.4),
    "badge": (3, 0.4),
    "completed": (3, 0.4),
    "error": (3, 0.3),
    "rank_up": (4, 0.5),
    "level_up": (4, 0.5),
}
INTERFACE_SOUNDS = ("scroll", "click")
# nome do arquivo na pasta personalizada (sem ".wav"), em português
CUSTOM_NAMES: dict[str, str] = {
    "notice": "aviso", "error": "falhou", "new_mission": "nova_missao", "badge": "insignia",
    "completed": "concluida", "xp": "xp", "rank_up": "rank", "level_up": "nivel", "typing": "digitar",
    "click": "clique", "scroll": "rolagem",
}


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
    raise KeyError(name)


def synthesize(name: str, volume: int) -> bytes:
    """WAV 16 bits mono com o volume (0–100) já aplicado (só clique e rolagem são sintetizados aqui)."""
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


# ---------------------------------------------------------------------------- arquivos WAV
@dataclass(frozen=True)
class Clip:
    channels: int
    rate: int
    samples: array.array  # 16 bits com sinal, intercalado por canal

    @property
    def seconds(self) -> float:
        return len(self.samples) / (self.channels * self.rate) if self.rate else 0.0


def read_clip(data: bytes) -> Clip:
    """Lê um WAV PCM de 16 bits (mono ou estéreo). Outros formatos → ValueError."""
    with wave.open(io.BytesIO(data), "rb") as w:
        if w.getsampwidth() != 2 or w.getcomptype() != "NONE" or w.getnchannels() not in (1, 2):
            raise ValueError("use WAV PCM de 16 bits, mono ou estéreo")
        samples = array.array("h")
        samples.frombytes(w.readframes(w.getnframes()))
        if sys.byteorder == "big":
            samples.byteswap()
        return Clip(w.getnchannels(), w.getframerate(), samples)


def write_clip(clip: Clip) -> bytes:
    samples = array.array("h", clip.samples)
    if sys.byteorder == "big":
        samples.byteswap()
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setnchannels(clip.channels)
        w.setsampwidth(2)
        w.setframerate(clip.rate)
        w.writeframes(samples.tobytes())
    return out.getvalue()


def volume_gain(volume: int) -> float:
    return (max(0, min(100, volume)) / 100) ** 1.5  # curva perceptiva


def scaled(clip: Clip, gain: float) -> Clip:
    return Clip(clip.channels, clip.rate, array.array("h", (max(-32767, min(32767, int(v * gain))) for v in clip.samples)))


def mix_typing(base: Clip, tick: Clip, ticks: list[float], skip: float = 0.0) -> Clip:
    """Soma o som da digitação em cada instante de `ticks` (s) ao som base; `skip` corta o começo."""
    if base.channels != 1 or tick.channels != 1 or base.rate != tick.rate:
        return base
    rate = base.rate
    length = max(len(base.samples), int((max(ticks, default=0) * rate)) + len(tick.samples))
    acc = [0.0] * length
    for i, v in enumerate(base.samples):
        acc[i] = v
    t_samples = [v * TYPING_GAIN for v in tick.samples]
    for when in ticks:
        start = int(when * rate)
        for j, v in enumerate(t_samples):
            acc[start + j] += v
    first = min(length, int(skip * rate))
    out = array.array("h")
    for v in acc[first:]:
        if abs(v) > 29000:  # limita com suavidade em vez de estourar
            v = math.copysign(29000 + 3767 * math.tanh((abs(v) - 29000) / 3767), v)
        out.append(int(v))
    return Clip(1, rate, out)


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
        self.interface = False
        self.typing = False
        self.custom_folder: Path | None = None
        self._last: dict[str, float] = {}
        self._busy_until = 0.0
        self._busy_priority = -1
        self._broken = False
        self._lock = threading.Lock()
        self._play_token = 0

    def configure(self, *, enabled: bool, volume: int, interface: bool, typing: bool = False,
                  custom_folder: str = "") -> None:
        self.enabled, self.volume, self.interface, self.typing = enabled, volume, interface, typing
        self.custom_folder = Path(custom_folder) if custom_folder else None

    def warm_up(self) -> None:
        """Prepara os arquivos (com o volume aplicado) em segundo plano."""
        if self.backend is None or not self.enabled:
            return
        threading.Thread(target=lambda: [self.path_for(n) for n in SOUNDS], name="sound-warmup", daemon=True).start()

    # ------------------------------------------------------------ origem de cada som
    def custom_file(self, name: str) -> Path | None:
        if self.custom_folder is None:
            return None
        path = self.custom_folder / f"{CUSTOM_NAMES.get(name, name)}.wav"
        try:
            return path if path.is_file() else None
        except OSError:
            return None

    def source(self, name: str) -> tuple[str, Callable[[], Clip]]:
        """(assinatura, leitor) do som: arquivo personalizado, arquivo do app ou síntese."""
        custom = self.custom_file(name)
        if custom is not None:
            try:
                st = custom.stat()
                sig = hashlib.sha1(f"{custom}|{st.st_size}|{st.st_mtime_ns}".encode()).hexdigest()[:10]
                return f"c{sig}", lambda: read_clip(custom.read_bytes())
            except OSError:
                pass
        bundled = SOUNDS_DIR / f"{name}.wav"
        if bundled.exists():
            return "d", lambda: read_clip(bundled.read_bytes())
        return "s", lambda: read_clip(synthesize(name, 100))

    def clip(self, name: str) -> Clip | None:
        sig, load = self.source(name)
        try:
            return load()
        except (OSError, ValueError, EOFError, wave.Error) as exc:
            if sig.startswith("c"):
                log.warning("Som personalizado '%s' ignorado (%s); usando o padrão.", name, exc)
                bundled = SOUNDS_DIR / f"{name}.wav"
                try:
                    return read_clip(bundled.read_bytes()) if bundled.exists() else read_clip(synthesize(name, 100))
                except (OSError, ValueError, KeyError):
                    return None
            log.warning("Som '%s' indisponível: %s", name, exc)
            return None

    def path_for(self, name: str) -> Path | None:
        sig, _load = self.source(name)
        path = self.folder / f"{name}-v{SOUND_VERSION}-{sig}-{self.volume}.wav"
        if path.exists():
            return path
        clip = self.clip(name)
        if clip is None:
            return None
        return self._write(path, scaled(clip, volume_gain(self.volume)))

    def _write(self, path: Path, clip: Clip) -> Path | None:
        try:
            self.folder.mkdir(parents=True, exist_ok=True)
            tmp = path.with_name(f"{path.stem}-{threading.get_ident()}.tmp")
            tmp.write_bytes(write_clip(clip))
            tmp.replace(path)
            return path
        except OSError as exc:
            log.warning("Não foi possível preparar o som %s: %s", path.name, exc)
            return None

    # ------------------------------------------------------------ tocar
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
        if not self._send(path):
            return False
        self._play_token += 1
        self._last[name] = now
        self._busy_until = now + min(BUSY_MAX, self._seconds(path))
        self._busy_priority = priority
        return True

    def _send(self, path: Path) -> bool:
        try:
            with self._lock:
                self.backend(path)  # type: ignore[misc]
            return True
        except Exception as exc:  # noqa: BLE001 — sem som, mas o app segue
            log.warning("Falha ao tocar som (%s); sons desativados nesta sessão.", exc)
            self._broken = True
            return False

    @staticmethod
    def _seconds(path: Path) -> float:
        try:
            with wave.open(str(path), "rb") as w:
                return w.getnframes() / w.getframerate()
        except (OSError, EOFError, wave.Error):
            return 1.0

    def add_typing(self, name: str, ticks: list[float], started: float) -> bool:
        """Mistura o som da digitação (uma batida por letra) ao som `name` que começou em `started`
        (time.monotonic) e troca o som tocando pela mistura, já no ponto certo — o winsound toca um
        som por vez, então a mistura é montada numa linha de fundo e entra sem recomeçar."""
        if not (self.typing and self.enabled and ticks) or self.backend is None or self._broken:
            return False
        token = self._play_token
        volume = self.volume

        def work() -> None:
            base, tick = self.clip(name), self.clip("typing")
            if base is None or tick is None:
                return
            skip = time.monotonic() - started
            mixed = scaled(mix_typing(base, tick, ticks, skip), volume_gain(volume))
            # dois nomes alternados: o arquivo que está tocando nunca é sobrescrito
            path = self._write(self.folder / f"typing-mix-{token % 2}.wav", mixed)
            if path is not None and token == self._play_token:  # outro som não começou nesse meio-tempo
                self._send(path)

        threading.Thread(target=work, name="sound-typing", daemon=True).start()
        return True


def sound_for_kind(kind: str, priority: str) -> str | None:
    """Som de cada tipo de notificação do Sistema (v0.6.0)."""
    if kind in ("level_up", "awakening_completed"):
        return "level_up"
    if kind == "rank_up":
        return "rank_up"
    if kind in ("mission_completed", "dungeon_cleared", "boss_cleared", "project_completed", "event_completed"):
        return "completed"
    if kind in ("skill_unlocked", "skill_mastered", "achievement_unlocked", "trophy_unlocked", "title_obtained", "hidden_discovered"):
        return "badge"
    if kind in ("mission_unlocked", "event_available", "skill_available"):
        return "new_mission"
    if kind in ("skill_lost", "boss_failed"):
        return "error"
    if kind == "result":
        return "xp"
    if priority == "important":
        return "notice"
    return None
