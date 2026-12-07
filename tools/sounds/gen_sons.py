"""Sons-candidatos ORIGINAIS para o v0.6.0 (só síntese: ruído, senos, filtros e eco).

Nada de áudio de terceiros entra aqui. As medidas dos vídeos de referência serviram só como
descrição grosseira de "caráter" (ritmo, grave/agudo, ataque, cauda).
Uso: python -I gen_sons.py <pasta_saida>
"""

import math
import random
import struct
import sys
import wave
from pathlib import Path

SR = 44_100
TAU = 2 * math.pi


def buf(sec):
    return [0.0] * int(sec * SR)


def add(dst, src, at=0.0, gain=1.0):
    o = int(at * SR)
    for i, v in enumerate(src):
        if 0 <= o + i < len(dst):
            dst[o + i] += v * gain


def env_ad(n, attack, decay_tau, hold=0.0):
    a, h = max(1, int(attack * SR)), int(hold * SR)
    out = []
    for i in range(n):
        if i < a:
            out.append(0.5 - 0.5 * math.cos(math.pi * i / a))
        elif i < a + h:
            out.append(1.0)
        else:
            out.append(math.exp(-(i - a - h) / (decay_tau * SR)))
    return out


def sine(sec, f0, f1=None, phase=0.0, curve=1.0):
    n, f1 = int(sec * SR), f0 if f1 is None else f1
    ph, out = phase, []
    for i in range(n):
        x = (i / n) ** curve
        ph += TAU * (f0 + (f1 - f0) * x) / SR
        out.append(math.sin(ph))
    return out


def noise(sec, rng):
    return [rng.uniform(-1, 1) for _ in range(int(sec * SR))]


def lowpass(x, fc):
    """1 polo; fc pode ser número ou lista (varredura)."""
    y, out = 0.0, []
    for i, v in enumerate(x):
        f = fc[i] if isinstance(fc, list) else fc
        a = 1 - math.exp(-TAU * f / SR)
        y += a * (v - y)
        out.append(y)
    return out


def highpass(x, fc):
    lp = lowpass(x, fc)
    return [a - b for a, b in zip(x, lp)]


def bandpass(x, f, q=8.0):
    """Ressonador de 2 polos (biquad BPF)."""
    w = TAU * f / SR
    al = math.sin(w) / (2 * q)
    b0, b2, a0, a1, a2 = al, -al, 1 + al, -2 * math.cos(w), 1 - al
    x1 = x2 = y1 = y2 = 0.0
    out = []
    for v in x:
        y = (b0 * v + b2 * x2 - a1 * y1 - a2 * y2) / a0
        x2, x1, y2, y1 = x1, v, y1, y
        out.append(y)
    return out


def mul(x, e):
    return [a * b for a, b in zip(x, e)]


def reverb(x, size=1.0, mix=0.3, tail=2.0):
    """Schroeder simples (4 combs + 2 allpass): o "salão escuro"."""
    x = x + [0.0] * int(tail * SR)
    combs = [int(d * size) for d in (1557, 1617, 1491, 1422)]
    fb = 0.84
    wet = [0.0] * len(x)
    for d in combs:
        line, idx, lp = [0.0] * d, 0, 0.0
        for i, v in enumerate(x):
            o = line[idx]
            lp = 0.6 * o + 0.4 * lp  # amortece agudos na cauda
            line[idx] = v + lp * fb
            idx = (idx + 1) % d
            wet[i] += o * 0.25
    for d, g in ((556, 0.5), (441, 0.5)):
        line, idx = [0.0] * d, 0
        for i, v in enumerate(wet):
            o = line[idx]
            line[idx] = v + o * g
            wet[i] = o - v * g
            idx = (idx + 1) % d
    return [a * (1 - mix) + b * mix for a, b in zip(x, wet)]


def finish(x, peak_db=-1.0, fade=0.02):
    while x and abs(x[-1]) < 1e-5:
        x.pop()
    f = int(fade * SR)
    for i in range(min(f, len(x))):
        x[-1 - i] *= i / f
    pk = max(abs(v) for v in x) or 1.0
    g = 10 ** (peak_db / 20) / pk
    return [math.tanh(v * g * 1.05) / math.tanh(1.05) for v in x]


def write(path, x):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(b"".join(struct.pack("<h", int(max(-1, min(1, v)) * 32767)) for v in x))


# ------------------------------------------------------------------- blocos de construção
def tick(rng, bright=7000.0, body=110.0, length=0.03):
    """Um 'caractere' digital: estalo agudo de ruído + bip curtinho + corpo grave mínimo."""
    n = noise(length, rng)
    crack = mul(highpass(highpass(n, bright), bright), env_ad(len(n), 0.0003, 0.0035))
    blip = mul(sine(0.012, rng.uniform(2600, 3600)), env_ad(int(0.012 * SR), 0.0008, 0.003))
    thump = mul(sine(0.03, body * 1.6, body), env_ad(int(0.03 * SR), 0.001, 0.008))
    out = buf(length + 0.01)
    add(out, crack, 0, 2.2)
    add(out, blip, 0, 0.25)
    add(out, thump, 0, 0.18)
    return out


def deep_pulse(sec, f, attack, tau, drop=0.85):
    """Pulso grave: fundamental + oitava + sub, leve queda de afinação."""
    out = buf(sec)
    for mult, amp in ((1, 1.0), (2, 0.35), (0.5, 0.45), (3, 0.08)):
        add(out, sine(sec, f * mult, f * mult * drop, curve=0.5), 0, amp)
    return mul(out, env_ad(len(out), attack, tau))


def shimmer(sec, rng, f_from=3000, f_to=11000, attack=0.26, tau=0.25):
    """Brilho de ar que 'abre' (ruído com corte subindo)."""
    n = noise(sec, rng)
    m = len(n)
    sweep = [f_from + (f_to - f_from) * min(1, i / (attack * SR)) for i in range(m)]
    s = highpass(lowpass(n, sweep), 2500)
    return mul(s, env_ad(m, attack, tau))


# ------------------------------------------------------------------------- os candidatos
def s_digitar_rajada(rng):
    """Rajada de ~0,5 s: ~25 tiques/s, estalos agudos e cristalinos."""
    out, t, k = buf(0.75), 0.0, 0
    while t < 0.5:
        frac = t / 0.5
        add(out, tick(rng, bright=8000 - 5000 * frac, body=rng.uniform(90, 130)), t, 1 - 0.35 * frac)
        t += rng.choice((0.032, 0.04, 0.042, 0.042, 0.072 if k % 7 == 6 else 0.04))
        k += 1
    return finish(reverb(out, 0.7, 0.18, 0.5), -3)


def s_digitar_tecla(rng):
    """Um tique isolado (um por letra na animação de digitação)."""
    return finish(reverb(tick(rng), 0.6, 0.12, 0.25), -6)


def s_janela_abrir(rng):
    """Brilho subindo 0,26 s → baque grave + tom que ecoa ~1,5 s."""
    out = buf(2.2)
    add(out, shimmer(0.9, rng), 0, 0.5)
    add(out, deep_pulse(1.2, 62, 0.006, 0.18, 0.8), 0.24, 1.0)
    tone = buf(1.8)
    for f, a in ((330, 0.22), (495, 0.12), (742, 0.06)):
        add(tone, sine(1.8, f, f * 0.995), 0, a)
    add(out, mul(tone, env_ad(len(tone), 0.03, 0.5)), 0.26, 1.0)
    return finish(reverb(out, 1.1, 0.35, 2.0), -1)


def s_aviso_grave_a(rng):
    """Dois pulsos graves 'pesados' (~0,5 s de intervalo), sem nada agudo."""
    out = buf(1.6)
    add(out, deep_pulse(0.9, 58, 0.06, 0.16), 0.0, 0.8)
    add(out, deep_pulse(1.2, 52, 0.09, 0.28), 0.52, 1.0)
    return finish(reverb(out, 1.2, 0.25, 1.5), -1)


def s_aviso_grave_b(rng):
    """Pulso grave com 'respiração' (ataque lento) + fio de vidro muito baixo por cima."""
    out = buf(2.0)
    add(out, deep_pulse(1.4, 55, 0.25, 0.32, 0.9), 0.0, 1.0)
    glass = buf(1.6)
    for f in (1760, 2637):
        add(glass, sine(1.6, f), 0, 0.5)
    add(out, mul(glass, env_ad(len(glass), 0.2, 0.35)), 0.05, 0.05)
    add(out, shimmer(0.6, rng, 2500, 7000, 0.2, 0.15), 0.0, 0.15)
    return finish(reverb(out, 1.3, 0.3, 1.8), -1)


def s_status_revelar(rng):
    """Impacto (ataque ~10 ms) + acorde escuro que se abre e uma cauda longa (~4 s)."""
    out = buf(5.0)
    add(out, deep_pulse(1.5, 48, 0.008, 0.22, 0.7), 0, 1.0)
    add(out, mul(highpass(noise(0.15, rng), 900), env_ad(int(0.15 * SR), 0.001, 0.03)), 0, 0.35)
    pad = buf(4.5)
    for f in (110, 164.8, 220, 261.6, 329.6):  # Lá menor com 9ª implícita: escuro, não triunfal
        for det in (-0.6, 0.6):
            add(pad, sine(4.5, f + det, phase=rng.random() * TAU), 0, 0.12)
    sweep = [400 + 2200 * min(1, i / (1.5 * SR)) for i in range(len(pad))]
    pad = lowpass(pad, sweep)
    add(out, mul(pad, env_ad(len(pad), 0.6, 1.4, 0.4)), 0.05, 1.0)
    add(out, shimmer(2.5, rng, 4000, 10000, 1.2, 0.8), 0.3, 0.12)
    return finish(reverb(out, 1.3, 0.38, 3.0), -1)


def s_subir_nivel(rng):
    """Baque + três degraus graves subindo + brilho; cauda ~3 s."""
    out = buf(4.0)
    add(out, deep_pulse(1.0, 50, 0.008, 0.2, 0.75), 0, 0.9)
    for i, f in enumerate((220, 293.7, 440)):
        tone = buf(2.5)
        for m, a in ((1, 0.5), (2, 0.18), (3, 0.07)):
            add(tone, sine(2.5, f * m, phase=rng.random() * TAU), 0, a)
        add(out, mul(tone, env_ad(len(tone), 0.015, 0.7 + 0.3 * i)), 0.12 + 0.16 * i, 0.55)
    add(out, shimmer(2.0, rng, 5000, 11000, 0.5, 0.7), 0.44, 0.18)
    return finish(reverb(out, 1.2, 0.35, 2.5), -1)


def s_erro(rng):
    """Dois zumbidos graves curtos e dissonantes (trítono), secos."""
    out = buf(0.6)
    for at in (0.0, 0.17):
        z = buf(0.14)
        for f in (82, 116):
            s = sine(0.14, f)
            add(z, [math.copysign(min(1, abs(v) * 2.2), v) for v in s], 0, 0.5)
        add(out, mul(lowpass(z, 1400), env_ad(len(z), 0.004, 0.05)), at, 1.0)
    return finish(reverb(out, 0.6, 0.12, 0.4), -3)


def s_clique(rng):
    """Clique de interface: mais grave e mais curto que o tique de digitação."""
    t = tick(rng, bright=4000, body=150, length=0.02)
    return finish(reverb(t, 0.5, 0.08, 0.15), -9)


SOUNDS = {
    "01-digitar-rajada": s_digitar_rajada,
    "02-digitar-tecla": s_digitar_tecla,
    "03-janela-abrir": s_janela_abrir,
    "04-aviso-grave-A": s_aviso_grave_a,
    "05-aviso-grave-B": s_aviso_grave_b,
    "06-status-revelar": s_status_revelar,
    "07-subir-nivel": s_subir_nivel,
    "08-erro": s_erro,
    "09-clique": s_clique,
}

if __name__ == "__main__":
    dest = Path(sys.argv[1])
    dest.mkdir(parents=True, exist_ok=True)
    for name, fn in SOUNDS.items():
        x = fn(random.Random(name))
        write(dest / f"{name}.wav", x)
        print(f"{name}: {len(x) / SR:.2f}s")
