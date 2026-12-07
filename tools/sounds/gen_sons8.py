"""Oitava rodada (só síntese).
- SUBIU DE NÍVEL: região média, um som só numa altura só, e agora CURTO (≈1–1,5 s contando o eco).
- DIGITAÇÃO: quatro opções NOVAS, todas por caractere, curtíssimas e na região média.
Uso: python -I gen_sons8.py <pasta_saida>
"""

import math
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for d in ("sons", "sons7"):
    sys.path.insert(0, str(ROOT / d))
from gen_sons import SR, add, bandpass, buf, env_ad, finish, lowpass, mul, noise, reverb, sine, write  # noqa: E402
from gen_sons7 import mid  # noqa: E402


def trim(x, sec):
    """Corta no tamanho máximo com um fade curto (garante que não passe do limite)."""
    n = int(sec * SR)
    x = x[:n]
    f = int(0.08 * SR)
    for i in range(min(f, len(x))):
        x[-1 - i] *= i / f
    return x


# ------------------------------------------------------------------- subiu de nível (curto)
def lv_expansao(rng):
    """A "Expansão" encurtada: nota média cheia (392 Hz) que cresce rápido, abre e some."""
    sec = 0.9
    p = buf(sec)
    for m, a in ((0.5, 0.45), (1, 1.0), (2, 0.25)):
        for det in (-0.8, 0.8):
            add(p, sine(sec, 392 * m + det, phase=rng.random() * 6.28), 0, a)
    n = len(p)
    p = lowpass(p, [450 + 1300 * min(1, i / (0.25 * SR)) for i in range(n)])
    out = mul(p, env_ad(n, 0.12, 0.2, 0.1))
    return trim(finish(reverb(mid(out), 0.9, 0.22, 0.6), -4), 1.4)


def lv_ressonancia(rng):
    """A "Ressonância" encurtada: tom de 330 Hz com batimento mais rápido (6 Hz) para caber no tempo."""
    sec = 0.9
    p = buf(sec)
    add(p, sine(sec, 330), 0, 1.0)
    add(p, sine(sec, 336, phase=1.0), 0, 0.8)
    add(p, sine(sec, 660.5), 0, 0.15)
    out = mul(p, env_ad(len(p), 0.08, 0.22, 0.1))
    return trim(finish(reverb(mid(out), 0.9, 0.22, 0.6), -5), 1.3)


def lv_pulso(rng):
    """O "Pulso médio" encurtado: 466 Hz que respira uma vez (molde do XP Mini)."""
    sec = 0.8
    p = buf(sec)
    add(p, sine(sec, 466.2), 0, 1.0)
    add(p, sine(sec, 233.1), 0, 0.35)
    add(p, sine(sec, 932.3), 0, 0.1)
    out = mul(p, env_ad(len(p), 0.06, 0.18, 0.08))
    return trim(finish(reverb(mid(out), 0.85, 0.22, 0.5), -5), 1.2)


def lv_lampejo(rng):
    """Lampejo: uma nota média (440 Hz) com ataque bem rápido e cauda curta — o mais curto (≈1 s)."""
    sec = 0.7
    p = buf(sec)
    for m, a in ((1, 1.0), (2, 0.2), (0.5, 0.3)):
        add(p, sine(sec, 440 * m, phase=rng.random() * 6.28), 0, a)
    out = mul(p, env_ad(len(p), 0.02, 0.14))
    return trim(finish(reverb(mid(out), 0.85, 0.25, 0.5), -5), 1.0)


# ------------------------------------------------------------------- digitação (por caractere)
def d_toque(rng):
    """Toque médio: senoide de 600 Hz, 25 ms, ataque de 2 ms (não estala)."""
    out = mul(sine(0.04, 600), env_ad(int(0.04 * SR), 0.002, 0.008))
    return trim(finish(reverb(out, 0.35, 0.06, 0.06), -18), 0.1)


def d_abafado(rng):
    """Clique abafado: um sopro de ruído filtrado em volta de 1,2 kHz, 10 ms — parece tecla macia."""
    n = noise(0.03, rng)
    s = bandpass(bandpass(n, 1200, 2.5), 1200, 2.5)
    out = mul(s, env_ad(len(s), 0.001, 0.004))
    return trim(finish(reverb(out, 0.35, 0.06, 0.06), -18), 0.08)


def d_bip(rng):
    """Bip suave: 520 Hz com um pouco da 3ª harmônica (som "digital" sem ser agudo), 30 ms."""
    sec = 0.045
    out = buf(sec)
    add(out, sine(sec, 520), 0, 1.0)
    add(out, sine(sec, 1560), 0, 0.12)
    out = mul(out, env_ad(len(out), 0.002, 0.01))
    return trim(finish(reverb(out, 0.35, 0.06, 0.06), -19), 0.1)


def d_pingo(rng):
    """Pingo: altura caindo rápido de 900 para 600 Hz em 20 ms (uma "gotinha" média)."""
    out = mul(sine(0.035, 900, 600, curve=0.5), env_ad(int(0.035 * SR), 0.0015, 0.007))
    return trim(finish(reverb(out, 0.35, 0.06, 0.06), -18), 0.09)


SOUNDS = {
    "nivel-A-expansao-curta": lv_expansao, "nivel-B-ressonancia-curta": lv_ressonancia,
    "nivel-C-pulso-curto": lv_pulso, "nivel-D-lampejo": lv_lampejo,
    "digitar-A-toque": d_toque, "digitar-B-abafado": d_abafado, "digitar-C-bip": d_bip, "digitar-D-pingo": d_pingo,
}

if __name__ == "__main__":
    dest = Path(sys.argv[1])
    dest.mkdir(parents=True, exist_ok=True)
    for name, fn in SOUNDS.items():
        x = fn(random.Random(name))
        write(dest / f"{name}.wav", x)
        print(f"{name}: {len(x) / SR:.2f}s", flush=True)
