"""Segunda rodada de sons ORIGINAIS do v0.6.0 (só síntese), da mesma "família" do Aviso grave B:
pulso grave que respira, fios de vidro baixinhos por cima e o salão escuro (eco longo).

Nada de áudio de terceiros. Reaproveita os blocos de ../sons/gen_sons.py.
Uso: python -I gen_sons2.py <pasta_saida>
"""

import math
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "sons"))
from gen_sons import (SR, TAU, add, buf, deep_pulse, env_ad, finish, highpass,  # noqa: E402
                      lowpass, bandpass, mul, noise, reverb, shimmer, sine, write)


# ---------------------------------------------------------------- blocos novos
def glass(sec, f, tau, attack=0.004, rng=None, bright=1.0):
    """Nota de vidro: parciais quase harmônicas (dão o brilho "cristal"), cada uma some num ritmo."""
    out = buf(sec)
    for m, a, k in ((1, 1.0, 1.0), (2.01, 0.32 * bright, 0.6), (3.03, 0.12 * bright, 0.4), (4.1, 0.05 * bright, 0.3)):
        ph = rng.random() * TAU if rng else 0.0
        s = sine(sec, f * m, phase=ph)
        add(out, mul(s, env_ad(len(s), attack, tau * k)), 0, a)
    return out


def bell(sec, f, tau, rng):
    """Sino metálico: parciais inarmônicas (não lembra nenhum instrumento específico)."""
    out = buf(sec)
    for m, a, k in ((1, 1.0, 1.0), (2.76, 0.45, 0.55), (5.40, 0.22, 0.35), (8.93, 0.10, 0.2)):
        s = sine(sec, f * m, phase=rng.random() * TAU)
        add(out, mul(s, env_ad(len(s), 0.002, tau * k)), 0, a)
    return out


def pad(sec, freqs, attack, tau, hold, rng, sweep=(300, 2600), sweep_t=1.2, gain=0.1):
    """Acorde largo e escuro: pares levemente desafinados + filtro abrindo."""
    p = buf(sec)
    for f in freqs:
        for det in (-0.7, 0.7):
            add(p, sine(sec, f + det, phase=rng.random() * TAU), 0, gain)
    cut = [sweep[0] + (sweep[1] - sweep[0]) * min(1, i / (sweep_t * SR)) for i in range(len(p))]
    return mul(lowpass(p, cut), env_ad(len(p), attack, tau, hold))


def riser(sec, rng, f0=400, f1=5000):
    """Ruído filtrado subindo (a energia "carregando")."""
    n = noise(sec, rng)
    m = len(n)
    cut = [f0 * (f1 / f0) ** (i / m) for i in range(m)]
    s = lowpass(lowpass(n, cut), cut)
    e = [(i / m) ** 2.2 for i in range(m)]
    return mul(s, e)


# ---------------------------------------------------------------- digitação (um por letra)
def d_vidro(rng):
    """Tique de vidro: um "tic" agudo e limpo, quase uma gota."""
    out = buf(0.12)
    add(out, mul(sine(0.05, 4200, 3900), env_ad(int(0.05 * SR), 0.0005, 0.006)), 0, 0.5)
    n = noise(0.02, rng)
    add(out, mul(highpass(n, 6000), env_ad(len(n), 0.0002, 0.0015)), 0, 0.6)
    return finish(reverb(out, 0.5, 0.15, 0.25), -8)


def d_pulso(rng):
    """Pulso abafado: mais grave e macio, cansa menos em textos longos."""
    out = buf(0.1)
    add(out, mul(sine(0.04, 1250, 900), env_ad(int(0.04 * SR), 0.0008, 0.007)), 0, 0.7)
    add(out, mul(sine(0.04, 180, 120), env_ad(int(0.04 * SR), 0.001, 0.01)), 0, 0.25)
    return finish(reverb(out, 0.5, 0.12, 0.2), -8)


def d_estatica(rng):
    """Faísca digital: estalinho de estática filtrado, bem curto."""
    n = noise(0.03, rng)
    s = bandpass(highpass(n, 1500), 3200, 3.0)
    out = mul(s, env_ad(len(s), 0.0003, 0.004))
    add(out, mul(sine(0.02, 2600), env_ad(int(0.02 * SR), 0.0005, 0.003)), 0, 0.12)
    return finish(reverb(out, 0.45, 0.1, 0.2), -9)


# ---------------------------------------------------------------- subir de nível
def lv_ascensao(rng):
    """Energia carregando (1 s) → baque grave → acorde de vidro que se abre devagar."""
    out = buf(5.5)
    add(out, riser(1.0, rng, 300, 6000), 0, 0.35)
    add(out, deep_pulse(1.6, 52, 0.01, 0.35, 0.8), 0.95, 1.0)
    add(out, pad(4.0, (110, 164.8, 246.9, 329.6), 0.4, 1.3, 0.3, rng), 1.0, 1.0)
    for i, f in enumerate((659.3, 987.8, 1318.5)):
        add(out, glass(3.0, f, 0.9, 0.01, rng), 1.0 + 0.09 * i, 0.12)
    add(out, shimmer(2.0, rng, 4000, 11000, 0.4, 0.8), 1.0, 0.12)
    return finish(reverb(out, 1.3, 0.38, 3.0), -1)


def lv_despertar(rng):
    """Dois batimentos graves (como um coração) e então uma onda larga sobe e brilha."""
    out = buf(5.5)
    add(out, deep_pulse(0.8, 55, 0.02, 0.15), 0.0, 0.8)
    add(out, deep_pulse(0.8, 55, 0.02, 0.15), 0.32, 0.65)
    add(out, deep_pulse(1.8, 49, 0.25, 0.4, 0.9), 0.9, 1.0)
    add(out, pad(4.2, (98, 146.8, 196, 293.7, 392), 0.7, 1.4, 0.4, rng, (200, 3200), 1.6), 0.9, 1.1)
    add(out, mul(glass(3.0, 1174.7, 1.0, 0.3, rng), [1.0] * int(3.0 * SR)), 1.3, 0.08)
    add(out, shimmer(2.5, rng, 3000, 10000, 0.9, 0.9), 1.0, 0.15)
    return finish(reverb(out, 1.35, 0.4, 3.0), -1)


def lv_cristal(rng):
    """Arpejo de vidro subindo sobre um pulso grave; o mais "limpo" dos três."""
    out = buf(5.0)
    add(out, deep_pulse(1.5, 55, 0.2, 0.32, 0.9), 0, 0.9)
    for i, f in enumerate((440, 659.3, 880, 1318.5, 1760)):
        add(out, glass(3.0, f, 0.7 + 0.15 * i, 0.003, rng), 0.15 + 0.11 * i, 0.22 - 0.02 * i)
    add(out, pad(3.5, (110, 220, 329.6), 0.5, 1.0, 0.3, rng), 0.5, 0.6)
    return finish(reverb(out, 1.3, 0.4, 3.0), -1)


# ---------------------------------------------------------------- missão completa
def mc_selo(rng):
    """Selo: baque médio + duas notas de vidro (5ª justa) — "confirmado"."""
    out = buf(3.0)
    add(out, deep_pulse(0.8, 70, 0.006, 0.14, 0.8), 0, 0.7)
    add(out, glass(2.0, 880, 0.5, 0.003, rng), 0.02, 0.22)
    add(out, glass(2.2, 1318.5, 0.6, 0.003, rng), 0.16, 0.2)
    add(out, shimmer(0.8, rng, 4000, 9000, 0.1, 0.3), 0.15, 0.08)
    return finish(reverb(out, 1.1, 0.32, 2.0), -2)


def mc_respiro(rng):
    """Igual ao Aviso grave B na respiração, mas termina numa nota clara (resolução)."""
    out = buf(3.5)
    add(out, deep_pulse(1.2, 58, 0.15, 0.25, 0.92), 0, 0.85)
    add(out, glass(2.5, 987.8, 0.8, 0.12, rng), 0.25, 0.16)
    add(out, glass(2.5, 1479.98, 0.8, 0.12, rng, 0.6), 0.3, 0.08)
    return finish(reverb(out, 1.25, 0.35, 2.2), -2)


def mc_tres(rng):
    """Três tiques de vidro subindo bem rápido + pulso grave no fim."""
    out = buf(3.0)
    for i, f in enumerate((1318.5, 1760, 2637)):
        add(out, glass(1.2, f, 0.18 + 0.1 * i, 0.002, rng), 0.08 * i, 0.18)
    add(out, deep_pulse(1.0, 62, 0.01, 0.2, 0.85), 0.22, 0.75)
    add(out, shimmer(1.0, rng, 5000, 11000, 0.15, 0.4), 0.22, 0.1)
    return finish(reverb(out, 1.15, 0.33, 2.0), -2)


# ---------------------------------------------------------------- outros eventos
def xp_ganho(rng):
    """XP ganho: brilhinho curto subindo (para não cansar, é o mais discreto)."""
    out = buf(1.2)
    add(out, mul(sine(0.25, 900, 1800, curve=0.6), env_ad(int(0.25 * SR), 0.01, 0.06)), 0, 0.2)
    add(out, glass(0.9, 1760, 0.25, 0.003, rng), 0.12, 0.18)
    add(out, shimmer(0.5, rng, 5000, 11000, 0.08, 0.15), 0.1, 0.08)
    return finish(reverb(out, 0.9, 0.28, 1.0), -6)


def xp_gota(rng):
    """XP ganho (alternativa): uma gota de vidro grave → aguda."""
    out = buf(1.2)
    add(out, mul(sine(0.12, 600, 1400, curve=0.5), env_ad(int(0.12 * SR), 0.002, 0.03)), 0, 0.35)
    add(out, glass(0.8, 1396.9, 0.22, 0.002, rng), 0.05, 0.15)
    return finish(reverb(out, 0.9, 0.3, 1.0), -6)


def insignia(rng):
    """Insígnia/conquista: sino metálico + acorde de vidro + brilho que se espalha."""
    out = buf(4.0)
    add(out, deep_pulse(1.0, 65, 0.006, 0.2, 0.85), 0, 0.6)
    add(out, bell(3.0, 523.25, 1.0, rng), 0.03, 0.22)
    for f in (1046.5, 1568, 2093):
        add(out, glass(2.5, f, 0.8, 0.02, rng), 0.12, 0.07)
    add(out, shimmer(2.0, rng, 6000, 12000, 0.3, 0.9), 0.05, 0.14)
    return finish(reverb(out, 1.25, 0.38, 2.5), -1)


def rank_subiu(rng):
    """Rank subiu: o mais pesado — carga longa, impacto duplo e acorde grande que fica."""
    out = buf(7.0)
    add(out, riser(1.6, rng, 200, 8000), 0, 0.4)
    add(out, deep_pulse(2.0, 44, 0.008, 0.5, 0.7), 1.55, 1.0)
    add(out, mul(highpass(noise(0.2, rng), 700), env_ad(int(0.2 * SR), 0.001, 0.05)), 1.55, 0.3)
    add(out, deep_pulse(1.6, 55, 0.01, 0.35, 0.8), 1.85, 0.6)
    add(out, pad(5.0, (82.4, 123.5, 164.8, 246.9, 329.6, 493.9), 0.5, 1.8, 0.6, rng, (200, 3800), 1.8, 0.09), 1.55, 1.1)
    for i, f in enumerate((987.8, 1318.5, 1975.5)):
        add(out, glass(4.0, f, 1.4, 0.2, rng), 1.7 + 0.15 * i, 0.07)
    add(out, shimmer(3.0, rng, 3000, 12000, 1.0, 1.2), 1.6, 0.16)
    return finish(reverb(out, 1.4, 0.42, 3.5), -1)


def falha(rng):
    """Missão falhou/expirou: dois pulsos graves descendo e se apagando (sem ser alarme)."""
    out = buf(3.5)
    add(out, deep_pulse(1.0, 62, 0.02, 0.22, 0.85), 0, 0.85)
    add(out, deep_pulse(1.5, 46, 0.03, 0.4, 0.8), 0.38, 1.0)
    p = pad(2.5, (98, 116.5, 146.8), 0.2, 0.6, 0.1, rng, (1200, 250), 1.0, 0.1)
    add(out, p, 0.38, 0.8)
    return finish(reverb(out, 1.2, 0.33, 2.2), -2)


def nova_missao(rng):
    """Nova missão/dungeon: Aviso grave B mais curto + duas notas de vidro em pergunta."""
    out = buf(3.0)
    add(out, deep_pulse(1.2, 55, 0.2, 0.28, 0.9), 0, 0.9)
    add(out, glass(1.8, 1318.5, 0.5, 0.01, rng), 0.25, 0.1)
    add(out, glass(1.8, 1174.7, 0.6, 0.01, rng), 0.42, 0.1)
    add(out, shimmer(0.6, rng, 2500, 7000, 0.2, 0.15), 0, 0.12)
    return finish(reverb(out, 1.3, 0.32, 2.0), -2)


SOUNDS = {
    "digitar-A-vidro": d_vidro, "digitar-B-pulso": d_pulso, "digitar-C-estatica": d_estatica,
    "nivel-A-ascensao": lv_ascensao, "nivel-B-despertar": lv_despertar, "nivel-C-cristal": lv_cristal,
    "missao-A-selo": mc_selo, "missao-B-respiro": mc_respiro, "missao-C-tres-notas": mc_tres,
    "xp-A-brilho": xp_ganho, "xp-B-gota": xp_gota,
    "insignia": insignia, "rank-subiu": rank_subiu, "missao-falhou": falha, "nova-missao": nova_missao,
}

if __name__ == "__main__":
    dest = Path(sys.argv[1])
    dest.mkdir(parents=True, exist_ok=True)
    for name, fn in SOUNDS.items():
        x = fn(random.Random(name))
        write(dest / f"{name}.wav", x)
        print(f"{name}: {len(x) / SR:.2f}s", flush=True)
