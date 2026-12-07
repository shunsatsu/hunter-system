"""Nona rodada (só síntese).
- DIGITAÇÃO: por caractere, curtíssima, e agora SINISTRA (escura, inquietante), sem ser grave pesado nem agudo.
- SUBIU DE NÍVEL: curto (≈1–1,3 s), um som só, e MAIS NO MEIO: as notas desceram para 220–300 Hz e o
  brilho de cima foi cortado (nada acima de ~1,2 kHz), mantendo fora o grave (< ~150 Hz).
Uso: python -I gen_sons9.py <pasta_saida>
"""

import math
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for d in ("sons", "sons7", "sons8"):
    sys.path.insert(0, str(ROOT / d))
from gen_sons import SR, add, bandpass, buf, env_ad, finish, lowpass, mul, noise, reverb, sine, write  # noqa: E402
from gen_sons7 import mid  # noqa: E402
from gen_sons8 import trim  # noqa: E402


def center(x):
    return mid(x, 150, 1200)


# ------------------------------------------------------------------- subiu de nível (meio)
def lv_expansao(rng):
    """Nota de 262 Hz cheia (pares desafinados), cresce rápido e some."""
    sec = 0.9
    p = buf(sec)
    for m, a in ((1, 1.0), (2, 0.2)):
        for det in (-0.7, 0.7):
            add(p, sine(sec, 261.6 * m + det, phase=rng.random() * 6.28), 0, a)
    out = mul(p, env_ad(len(p), 0.12, 0.2, 0.1))
    return trim(finish(reverb(center(out), 0.9, 0.22, 0.6), -4), 1.3)


def lv_ressonancia(rng):
    """Tom de 247 Hz que vibra (batimento de 5 Hz)."""
    sec = 0.9
    p = buf(sec)
    add(p, sine(sec, 246.9), 0, 1.0)
    add(p, sine(sec, 251.9, phase=1.0), 0, 0.8)
    out = mul(p, env_ad(len(p), 0.08, 0.22, 0.1))
    return trim(finish(reverb(center(out), 0.9, 0.22, 0.6), -5), 1.3)


def lv_pulso(rng):
    """Molde do XP Mini no meio: 294 Hz que respira uma vez."""
    sec = 0.8
    p = buf(sec)
    add(p, sine(sec, 293.7), 0, 1.0)
    add(p, sine(sec, 587.3), 0, 0.12)
    out = mul(p, env_ad(len(p), 0.06, 0.18, 0.08))
    return trim(finish(reverb(center(out), 0.85, 0.22, 0.5), -5), 1.2)


def lv_sopro(rng):
    """Uma nota de 277 Hz feita de ar (ruído num ressonador) — macia, sem ataque de instrumento."""
    sec = 0.9
    n = noise(sec, rng)
    t = bandpass(bandpass(n, 277.2, 35), 277.2, 35)
    p = [a + 0.3 * b for a, b in zip(t, sine(sec, 277.2))]
    out = mul(p, env_ad(len(p), 0.1, 0.2, 0.1))
    return trim(finish(reverb(center(out), 0.9, 0.24, 0.6), -5), 1.3)


# ------------------------------------------------------------------- digitação sinistra
def d_dissonante(rng):
    """Duas notas coladas (segunda menor, 311 + 330 Hz): o choque entre elas dá a inquietação."""
    sec = 0.06
    out = buf(sec)
    add(out, sine(sec, 311.1), 0, 1.0)
    add(out, sine(sec, 329.6), 0, 0.9)
    out = mul(out, env_ad(len(out), 0.003, 0.014))
    return trim(finish(reverb(out, 0.5, 0.14, 0.15), -18), 0.16)


def d_sussurro(rng):
    """Sussurro: um sopro curto de ar escuro (ruído em volta de 700 Hz), ataque lento de 5 ms."""
    n = noise(0.07, rng)
    s = bandpass(bandpass(n, 700, 4), 700, 4)
    out = mul(s, env_ad(len(s), 0.005, 0.015))
    return trim(finish(reverb(out, 0.55, 0.2, 0.2), -18), 0.18)


def d_glitch(rng):
    """Glitch escuro: um tom quadrado abafado caindo de 220 para 150 Hz — "falha" digital."""
    sec = 0.05
    s = sine(sec, 220, 150, curve=0.6)
    s = [math.copysign(min(1, abs(v) * 3), v) for v in s]
    s = lowpass(lowpass(s, 900), 900)
    out = mul(s, env_ad(len(s), 0.002, 0.012))
    return trim(finish(reverb(out, 0.5, 0.12, 0.15), -19), 0.14)


def d_metal_frio(rng):
    """Metal frio: parciais inarmônicas (não formam acorde) bem curtas e abafadas."""
    sec = 0.06
    out = buf(sec)
    for m, a in ((1, 1.0), (1.414, 0.6), (2.31, 0.3)):
        add(out, sine(sec, 330 * m, phase=rng.random() * 6.28), 0, a)
    out = lowpass(mul(out, env_ad(len(out), 0.002, 0.012)), 1400)
    return trim(finish(reverb(out, 0.5, 0.14, 0.15), -19), 0.16)


def d_eco_escuro(rng):
    """Eco escuro: toque médio-grave (250 Hz) com uma cauda de salão maior — soa "num lugar vazio"."""
    out = mul(sine(0.04, 250), env_ad(int(0.04 * SR), 0.003, 0.009))
    return trim(finish(reverb(lowpass(out, 800), 0.9, 0.35, 0.3), -18), 0.3)


SOUNDS = {
    "nivel-A-expansao": lv_expansao, "nivel-B-ressonancia": lv_ressonancia,
    "nivel-C-pulso": lv_pulso, "nivel-D-sopro": lv_sopro,
    "digitar-A-dissonante": d_dissonante, "digitar-B-sussurro": d_sussurro, "digitar-C-glitch": d_glitch,
    "digitar-D-metal-frio": d_metal_frio, "digitar-E-eco-escuro": d_eco_escuro,
}

if __name__ == "__main__":
    dest = Path(sys.argv[1])
    dest.mkdir(parents=True, exist_ok=True)
    for name, fn in SOUNDS.items():
        x = fn(random.Random(name))
        write(dest / f"{name}.wav", x)
        print(f"{name}: {len(x) / SR:.2f}s", flush=True)
