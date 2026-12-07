"""Terceira rodada (só síntese), no caráter do "Missão falhou", que foi aprovado: graves, curtos,
escuros e contidos. Sem vidro, sem sino, sem brilho de ruído agudo; filtro sempre fechado (< ~1,5 kHz)
e eco moderado. Reaproveita os blocos de ../sons e ../sons2.
Uso: python -I gen_sons3.py <pasta_saida>
"""

import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "sons"))
sys.path.insert(0, str(ROOT / "sons2"))
from gen_sons import SR, add, buf, deep_pulse, env_ad, finish, lowpass, mul, noise, reverb, sine, write  # noqa: E402
from gen_sons2 import falha, pad  # noqa: E402


def soft(x, fc=1400):
    """Tira qualquer agudo que tenha sobrado."""
    return lowpass(lowpass(x, fc), fc)


def tone(sec, f, attack, tau, rng, gain=1.0):
    """Tom médio-grave e redondo (fundamental + um pouco da oitava), para dar a "nota" sem brilho."""
    out = buf(sec)
    add(out, sine(sec, f, phase=rng.random() * 6.28), 0, gain)
    add(out, sine(sec, f * 2, phase=rng.random() * 6.28), 0, gain * 0.18)
    return mul(out, env_ad(len(out), attack, tau))


# ------------------------------------------------------------------- digitação
def d_surdo(rng):
    """Toque surdo: um "tuc" grave e curto, quase só sentido."""
    out = buf(0.08)
    add(out, mul(sine(0.05, 420, 260), env_ad(int(0.05 * SR), 0.001, 0.009)), 0, 1.0)
    n = noise(0.01, rng)
    add(out, mul(lowpass(n, 2000), env_ad(len(n), 0.0003, 0.002)), 0, 0.25)
    return finish(reverb(soft(out, 1800), 0.45, 0.08, 0.12), -14)


def d_suave(rng):
    """Tique suave: um pouco mais definido que o surdo, ainda sem agudo."""
    out = buf(0.08)
    add(out, mul(sine(0.04, 900, 700), env_ad(int(0.04 * SR), 0.0008, 0.006)), 0, 1.0)
    add(out, mul(sine(0.04, 200, 150), env_ad(int(0.04 * SR), 0.001, 0.008)), 0, 0.3)
    return finish(reverb(soft(out, 2200), 0.45, 0.08, 0.12), -15)


# ------------------------------------------------------------------- subiu de nível
def lv_subida(rng):
    """O espelho do "Falhou": dois pulsos graves SUBINDO e um acorde escuro que se abre pouco."""
    out = buf(3.2)
    add(out, deep_pulse(0.9, 46, 0.02, 0.2, 0.95), 0, 0.8)
    add(out, deep_pulse(1.4, 62, 0.03, 0.35, 0.97), 0.36, 1.0)
    add(out, pad(2.4, (123.5, 185, 246.9), 0.15, 0.6, 0.15, rng, (250, 1100), 0.8, 0.1), 0.36, 0.9)
    return finish(reverb(soft(out), 1.15, 0.3, 1.6), -3)


def lv_onda(rng):
    """Um pulso grave longo que "respira" e uma nota média que aparece devagar por cima."""
    out = buf(3.2)
    add(out, deep_pulse(1.6, 52, 0.18, 0.4, 0.97), 0, 1.0)
    add(out, tone(2.2, 311.1, 0.25, 0.45, rng), 0.2, 0.14)
    add(out, pad(2.4, (103.8, 155.6, 207.7), 0.3, 0.6, 0.2, rng, (200, 900), 1.0, 0.09), 0.1, 0.8)
    return finish(reverb(soft(out), 1.15, 0.3, 1.6), -3)


# ------------------------------------------------------------------- missão concluída
def mc_pulso(rng):
    """Um pulso grave firme e uma nota curta acima: "feito"."""
    out = buf(1.8)
    add(out, deep_pulse(0.9, 58, 0.01, 0.18, 0.92), 0, 1.0)
    add(out, tone(1.0, 233.1, 0.01, 0.18, rng), 0.03, 0.2)
    return finish(reverb(soft(out), 1.0, 0.25, 1.0), -4)


def mc_duplo(rng):
    """Dois pulsos curtos subindo (uma 4ª), secos."""
    out = buf(1.8)
    add(out, deep_pulse(0.6, 52, 0.01, 0.1, 0.95), 0, 0.8)
    add(out, deep_pulse(0.9, 69, 0.01, 0.18, 0.95), 0.18, 1.0)
    return finish(reverb(soft(out), 1.0, 0.25, 1.0), -4)


# ------------------------------------------------------------------- XP ganho
def xp_tum(rng):
    """Um "tum" macio e curto."""
    out = mul(sine(0.35, 140, 110), env_ad(int(0.35 * SR), 0.004, 0.06))
    add(out, tone(0.35, 280, 0.004, 0.05, rng), 0, 0.15)
    return finish(reverb(soft(out), 0.8, 0.18, 0.6), -9)


def xp_sopro(rng):
    """Sopro grave rápido subindo um pouco (sem nota definida)."""
    n = noise(0.4, rng)
    m = len(n)
    s = lowpass(lowpass(n, [200 + 500 * i / m for i in range(m)]), 700)
    out = mul(s, env_ad(m, 0.12, 0.08))
    add(out, mul(sine(0.4, 90, 120), env_ad(m, 0.1, 0.1)), 0, 0.5)
    return finish(reverb(out, 0.8, 0.2, 0.6), -10)


# ------------------------------------------------------------------- outros
def insignia(rng):
    """Pulso grave + acorde escuro curto com uma nota média sustentada (sem sino)."""
    out = buf(2.6)
    add(out, deep_pulse(1.0, 55, 0.01, 0.22, 0.93), 0, 0.9)
    add(out, pad(2.0, (110, 164.8, 220), 0.08, 0.5, 0.2, rng, (300, 1200), 0.5, 0.1), 0.02, 0.8)
    add(out, tone(1.8, 329.6, 0.06, 0.4, rng), 0.1, 0.12)
    return finish(reverb(soft(out), 1.1, 0.28, 1.4), -4)


def rank_subiu(rng):
    """O "Subida" mais lento e mais grave, com um terceiro pulso — ainda curto (≈4 s com eco)."""
    out = buf(4.0)
    add(out, deep_pulse(0.9, 41, 0.02, 0.2, 0.95), 0, 0.75)
    add(out, deep_pulse(0.9, 49, 0.02, 0.2, 0.95), 0.4, 0.85)
    add(out, deep_pulse(1.8, 62, 0.04, 0.5, 0.97), 0.8, 1.0)
    add(out, pad(3.0, (82.4, 123.5, 164.8, 246.9), 0.3, 0.8, 0.3, rng, (200, 1200), 1.2, 0.09), 0.8, 1.0)
    return finish(reverb(soft(out), 1.2, 0.32, 1.8), -3)


def nova_missao(rng):
    """Variação curta do Aviso grave B, sem o fio de vidro."""
    out = buf(2.0)
    add(out, deep_pulse(1.2, 55, 0.18, 0.26, 0.92), 0, 1.0)
    add(out, tone(1.2, 220, 0.15, 0.25, rng), 0.05, 0.12)
    return finish(reverb(soft(out), 1.15, 0.28, 1.4), -4)


SOUNDS = {
    "digitar-A-surdo": d_surdo, "digitar-B-suave": d_suave,
    "nivel-A-subida": lv_subida, "nivel-B-onda": lv_onda,
    "missao-A-pulso": mc_pulso, "missao-B-duplo": mc_duplo,
    "xp-A-tum": xp_tum, "xp-B-sopro": xp_sopro,
    "insignia": insignia, "rank-subiu": rank_subiu, "nova-missao": nova_missao,
    "missao-falhou": falha,  # aprovado — igual ao da rodada 2
}

if __name__ == "__main__":
    dest = Path(sys.argv[1])
    dest.mkdir(parents=True, exist_ok=True)
    for name, fn in SOUNDS.items():
        x = fn(random.Random(name))
        write(dest / f"{name}.wav", x)
        print(f"{name}: {len(x) / SR:.2f}s", flush=True)
