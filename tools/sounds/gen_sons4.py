"""Quarta rodada (só síntese). Aprovados até aqui: Aviso grave B, Missão falhou, Nova missão e Insígnia.
O que eles têm em comum: ataque LENTO (o grave "respira" em vez de bater), um tom médio macio que entra
devagar e um acorde escuro por baixo. Os reprovados tinham ataque seco ou brilho agudo. Esta rodada
parte do molde do Nova missão / Insígnia para os eventos que faltam.
Uso: python -I gen_sons4.py <pasta_saida>
"""

import math
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for d in ("sons", "sons2", "sons3"):
    sys.path.insert(0, str(ROOT / d))
from gen_sons import SR, add, buf, deep_pulse, env_ad, finish, lowpass, mul, noise, reverb, sine, write  # noqa: E402
from gen_sons2 import falha, pad  # noqa: E402
from gen_sons3 import insignia, nova_missao, soft, tone  # noqa: E402


# ------------------------------------------------------------------- digitação
def d_sopro(rng):
    """Sopro curtíssimo de ar filtrado ("tss" baixinho), sem nota."""
    n = noise(0.05, rng)
    s = lowpass(lowpass(n, 2600), 2600)
    s = [a - b for a, b in zip(s, lowpass(s, 500))]
    out = mul(s, env_ad(len(s), 0.004, 0.012))
    return finish(reverb(out, 0.4, 0.1, 0.12), -16)


def d_bolha(rng):
    """Bolha: tom médio que sobe um pouco, com ataque macio (3 ms) — não estala."""
    out = mul(sine(0.06, 480, 640, curve=0.7), env_ad(int(0.06 * SR), 0.003, 0.014))
    return finish(reverb(soft(out, 1600), 0.45, 0.1, 0.12), -16)


def d_continuo(rng):
    """Murmúrio contínuo (2 s, emenda sem corte): toca em loop ENQUANTO o texto aparece,
    em vez de um som por letra. Ar grave filtrado com uma leve oscilação, como um zumbido de dados."""
    sec = 2.0
    n = noise(sec + 0.5, rng)
    s = lowpass(lowpass(n, 900), 900)
    s = [a - b for a, b in zip(s, lowpass(s, 180))]
    m = int(sec * SR)
    flick = [0.75 + 0.25 * math.sin(2 * math.pi * 11 * i / SR) * math.sin(2 * math.pi * 3 * i / SR) for i in range(len(s))]
    s = mul(s, flick)
    hum = sine(sec + 0.5, 110)
    s = [a + 0.05 * b for a, b in zip(s, hum)]
    # emenda: mistura o fim com o começo para o loop não estalar
    xf = int(0.5 * SR)
    out = s[:m]
    for i in range(xf):
        k = i / xf
        out[i] = s[i] * k + s[m + i] * (1 - k)
    pk = max(abs(v) for v in out) or 1
    g = 10 ** (-20 / 20) / pk
    return [v * g for v in out]


# ------------------------------------------------------------------- subiu de nível
def lv_degraus(rng):
    """Molde da Insígnia: grave que respira + acorde escuro, e três tons macios subindo devagar."""
    out = buf(4.0)
    add(out, deep_pulse(1.6, 52, 0.2, 0.36, 0.93), 0, 1.0)
    add(out, pad(3.2, (103.8, 155.6, 207.7, 261.6), 0.35, 0.8, 0.4, rng, (250, 1400), 1.6, 0.09), 0.05, 0.9)
    for i, f in enumerate((207.7, 261.6, 311.1)):
        add(out, tone(2.2 - 0.3 * i, f, 0.12, 0.45, rng), 0.25 + 0.32 * i, 0.12)
    return finish(reverb(soft(out, 1500), 1.2, 0.3, 1.8), -3)


def lv_abrindo(rng):
    """O contrário do Falhou: dois graves que respiram SUBINDO e o acorde se ABRE (em vez de fechar)."""
    out = buf(4.0)
    add(out, deep_pulse(1.2, 49, 0.12, 0.25, 0.97), 0, 0.85)
    add(out, deep_pulse(1.8, 58, 0.16, 0.4, 0.97), 0.42, 1.0)
    add(out, pad(3.2, (116.5, 174.6, 233.1, 293.7), 0.5, 0.8, 0.4, rng, (250, 1500), 1.8, 0.1), 0.4, 0.9)
    add(out, tone(2.2, 349.2, 0.4, 0.5, rng), 0.7, 0.1)
    return finish(reverb(soft(out, 1500), 1.2, 0.3, 1.8), -3)


# ------------------------------------------------------------------- missão concluída
def mc_resolve(rng):
    """Molde do Nova missão, mas as duas notas RESOLVEM (sobem), em vez de ficar "em pergunta"."""
    out = buf(2.4)
    add(out, deep_pulse(1.2, 55, 0.18, 0.26, 0.92), 0, 1.0)
    add(out, tone(1.0, 220, 0.12, 0.2, rng), 0.05, 0.12)
    add(out, tone(1.4, 329.6, 0.12, 0.35, rng), 0.3, 0.12)
    return finish(reverb(soft(out), 1.15, 0.28, 1.4), -4)


def mc_acorde(rng):
    """Molde da Insígnia mais curto e mais leve: grave que respira + acorde escuro breve."""
    out = buf(2.2)
    add(out, deep_pulse(1.0, 58, 0.14, 0.2, 0.93), 0, 0.9)
    add(out, pad(1.6, (116.5, 174.6, 233.1), 0.12, 0.35, 0.1, rng, (300, 1100), 0.5, 0.1), 0.02, 0.8)
    add(out, tone(1.4, 293.7, 0.1, 0.3, rng), 0.12, 0.1)
    return finish(reverb(soft(out), 1.1, 0.28, 1.3), -4)


# ------------------------------------------------------------------- XP ganho
def xp_mini(rng):
    """Um Nova missão em miniatura: graveinho que respira + tom médio baixinho."""
    out = buf(1.0)
    add(out, deep_pulse(0.7, 62, 0.08, 0.12, 0.95), 0, 0.8)
    add(out, tone(0.7, 329.6, 0.08, 0.15, rng), 0.02, 0.1)
    return finish(reverb(soft(out), 0.9, 0.22, 0.8), -9)


def xp_onda(rng):
    """Só um tom macio que cresce e some (sem grave)."""
    out = tone(0.8, 261.6, 0.15, 0.15, rng)
    add(out, tone(0.8, 392, 0.2, 0.12, rng), 0, 0.3)
    return finish(reverb(soft(out), 0.9, 0.22, 0.8), -11)


# ------------------------------------------------------------------- rank subiu
def rank_degraus(rng):
    """O "Degraus" maior: grave mais fundo e longo, acorde mais largo e quatro tons subindo."""
    out = buf(5.5)
    add(out, deep_pulse(2.2, 44, 0.3, 0.55, 0.93), 0, 1.0)
    add(out, deep_pulse(1.6, 55, 0.2, 0.35, 0.95), 0.9, 0.6)
    add(out, pad(4.5, (82.4, 123.5, 164.8, 207.7, 246.9), 0.5, 1.1, 0.6, rng, (200, 1400), 2.2, 0.085), 0.05, 1.0)
    for i, f in enumerate((164.8, 207.7, 246.9, 329.6)):
        add(out, tone(2.8 - 0.3 * i, f, 0.15, 0.55, rng), 0.3 + 0.38 * i, 0.12)
    return finish(reverb(soft(out, 1500), 1.3, 0.32, 2.2), -3)


def rank_coro(rng):
    """Acorde largo que cresce devagar (2 s) sobre dois graves que respiram — mais solene."""
    out = buf(5.5)
    add(out, deep_pulse(1.8, 41, 0.35, 0.45, 0.95), 0, 0.9)
    add(out, deep_pulse(2.0, 49, 0.35, 0.5, 0.95), 1.0, 0.9)
    add(out, pad(4.8, (82.4, 123.5, 164.8, 196, 246.9, 329.6), 1.4, 1.0, 0.5, rng, (180, 1500), 2.4, 0.08), 0, 1.1)
    return finish(reverb(soft(out, 1500), 1.3, 0.32, 2.2), -3)


SOUNDS = {
    "digitar-A-sopro": d_sopro, "digitar-B-bolha": d_bolha, "digitar-C-continuo": d_continuo,
    "nivel-A-degraus": lv_degraus, "nivel-B-abrindo": lv_abrindo,
    "missao-A-resolve": mc_resolve, "missao-B-acorde": mc_acorde,
    "xp-A-mini": xp_mini, "xp-B-onda": xp_onda,
    "rank-A-degraus": rank_degraus, "rank-B-coro": rank_coro,
    # aprovados (mesma semente → idênticos aos das rodadas anteriores)
    "missao-falhou": falha, "nova-missao": nova_missao, "insignia": insignia,
}

if __name__ == "__main__":
    dest = Path(sys.argv[1])
    dest.mkdir(parents=True, exist_ok=True)
    for name, fn in SOUNDS.items():
        x = fn(random.Random(name))
        write(dest / f"{name}.wav", x)
        print(f"{name}: {len(x) / SR:.2f}s", flush=True)
