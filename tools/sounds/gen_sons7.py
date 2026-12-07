"""Sétima rodada (só síntese): SUBIU DE NÍVEL na região MÉDIA — nem grave nem agudo.
Regras: um som único e monocromático (uma altura só, parada); sem grave (corte abaixo de ~170 Hz)
e sem agudo (corte acima de ~2 kHz). Nada de áudio de terceiros.
Uso: python -I gen_sons7.py <pasta_saida>
"""

import math
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for d in ("sons", "sons2", "sons3"):
    sys.path.insert(0, str(ROOT / d))
from gen_sons import SR, add, bandpass, buf, env_ad, finish, highpass, lowpass, mul, noise, reverb, sine, write  # noqa: E402


def mid(x, lo=170, hi=2000):
    """Mantém só a região média."""
    return lowpass(lowpass(highpass(highpass(x, lo), lo), hi), hi)


def swell(n, attack, tau, hold=0.0):
    return env_ad(n, attack, tau, hold)


def lv_expansao(rng):
    """Uma nota média (Sol, 392 Hz) cheia, que cresce devagar enquanto o filtro abre — e some."""
    sec = 3.2
    p = buf(sec)
    for m, a in ((0.5, 0.45), (1, 1.0), (2, 0.25)):
        for det in (-0.8, 0.8):
            add(p, sine(sec, 392 * m + det, phase=rng.random() * 6.28), 0, a)
    m_ = len(p)
    p = lowpass(p, [450 + 1300 * min(1, i / (0.9 * SR)) for i in range(m_)])
    out = mul(p, swell(m_, 0.45, 0.6, 0.35))
    return finish(reverb(mid(out), 1.1, 0.3, 1.4), -4)


def lv_ressonancia(rng):
    """Um tom médio (330 Hz) com batimento lento (duas cópias quase iguais) — "vibra" sem mudar de nota."""
    sec = 3.0
    p = buf(sec)
    add(p, sine(sec, 330, phase=0), 0, 1.0)
    add(p, sine(sec, 333.2, phase=1.0), 0, 0.8)   # 3,2 Hz de batimento
    add(p, sine(sec, 660.5), 0, 0.15)
    out = mul(p, swell(len(p), 0.3, 0.55, 0.3))
    return finish(reverb(mid(out), 1.05, 0.3, 1.3), -5)


def lv_ar_afinado(rng):
    """Ar soprado por um ressonador afinado em 440 Hz: uma "nota de vento", sem ataque de instrumento."""
    sec = 2.8
    n = noise(sec, rng)
    t = bandpass(bandpass(n, 440, 30), 440, 30)
    t2 = bandpass(n, 880, 25)
    p = [a + 0.25 * b for a, b in zip(t, t2)]
    out = mul(p, swell(len(p), 0.5, 0.5, 0.2))
    return finish(reverb(mid(out), 1.1, 0.32, 1.4), -5)


def lv_pulso_medio(rng):
    """O molde do XP "Mini" (aprovado) levado para o médio e alongado: tom de 466 Hz que respira."""
    sec = 2.6
    p = buf(sec)
    add(p, sine(sec, 466.2), 0, 1.0)
    add(p, sine(sec, 233.1), 0, 0.35)
    add(p, sine(sec, 932.3), 0, 0.12)
    trem = [1 - 0.12 * (0.5 - 0.5 * math.cos(2 * math.pi * 5 * i / SR)) for i in range(len(p))]
    out = mul(mul(p, trem), swell(len(p), 0.2, 0.5, 0.25))
    return finish(reverb(mid(out), 1.05, 0.28, 1.3), -5)


SOUNDS = {
    "nivel-A-expansao": lv_expansao, "nivel-B-ressonancia": lv_ressonancia,
    "nivel-C-ar-afinado": lv_ar_afinado, "nivel-D-pulso-medio": lv_pulso_medio,
}

if __name__ == "__main__":
    dest = Path(sys.argv[1])
    dest.mkdir(parents=True, exist_ok=True)
    for name, fn in SOUNDS.items():
        x = fn(random.Random(name))
        write(dest / f"{name}.wav", x)
        print(f"{name}: {len(x) / SR:.2f}s", flush=True)
