"""Quinta rodada (só síntese). Aprovados: Aviso grave B, Falhou, Nova missão, Insígnia,
Missão concluída "Acorde" e XP "Mini". Faltam digitação, subiu de nível e rank subiu; aqui eles são
montados a partir das PEÇAS aprovadas (Acorde, Insígnia, Mini, Nova missão), sem ingredientes novos.
Uso: python -I gen_sons5.py <pasta_saida>
"""

import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for d in ("sons", "sons2", "sons3", "sons4"):
    sys.path.insert(0, str(ROOT / d))
from gen_sons import SR, add, buf, deep_pulse, env_ad, finish, mul, reverb, sine, write  # noqa: E402
from gen_sons2 import falha, pad  # noqa: E402
from gen_sons3 import insignia, nova_missao, soft, tone  # noqa: E402
from gen_sons4 import mc_acorde, xp_mini  # noqa: E402


def acorde(rng, root, f_pulse, chord, top, length=2.2, pad_len=1.6, hold=0.1, cut=1100):
    """A receita do "Missão concluída · Acorde", com tom e tamanho ajustáveis."""
    out = buf(length)
    add(out, deep_pulse(length * 0.45, f_pulse, 0.14, 0.2 + hold, 0.93), 0, 0.9)
    add(out, pad(pad_len, [root * r for r in chord], 0.12, 0.35 + hold, hold, rng, (300, cut), 0.5, 0.1), 0.02, 0.8)
    add(out, tone(pad_len * 0.9, top, 0.1, 0.3 + hold, rng), 0.12, 0.1)
    return out


MINOR = (1, 1.5, 2)  # 1ª, 5ª, 8ª (como no Acorde): sem 3ª → nem alegre nem triste


# ------------------------------------------------------------------- digitação
def d_gota(rng):
    """Uma "gota" grave: o tom médio do Mini, encurtado para 60 ms e com ataque macio de 5 ms."""
    out = mul(sine(0.09, 330), env_ad(int(0.09 * SR), 0.005, 0.02))
    add(out, mul(sine(0.09, 110), env_ad(int(0.09 * SR), 0.006, 0.02)), 0, 0.35)
    return finish(reverb(soft(out, 1200), 0.45, 0.12, 0.15), -17)


def d_palavra(rng):
    """Um respiro curtinho (o Mini pela metade), pensado para tocar a cada PALAVRA, não a cada letra."""
    out = buf(0.5)
    add(out, deep_pulse(0.35, 70, 0.04, 0.06, 0.96), 0, 0.8)
    add(out, tone(0.35, 349.2, 0.04, 0.07, rng), 0, 0.08)
    return finish(reverb(soft(out), 0.7, 0.18, 0.4), -14)


# ------------------------------------------------------------------- subiu de nível
def lv_dois_acordes(rng):
    """Dois "Acordes" seguidos, o segundo uma 4ª acima e mais longo: sobe sem exagero."""
    out = buf(4.2)
    add(out, acorde(rng, 116.5, 58, MINOR, 293.7), 0, 0.85)
    add(out, acorde(rng, 155.6, 62, MINOR, 392, 3.0, 2.4, 0.3, 1300), 0.55, 1.0)
    return finish(reverb(soft(out), 1.15, 0.3, 1.6), -3)


def lv_insignia_maior(rng):
    """A Insígnia com um segundo grave que respira e o tom de cima subindo uma vez (329 → 392)."""
    out = buf(4.0)
    add(out, deep_pulse(1.0, 55, 0.12, 0.22, 0.93), 0, 0.85)
    add(out, deep_pulse(1.4, 62, 0.14, 0.3, 0.95), 0.5, 0.8)
    add(out, pad(3.0, (110, 164.8, 220), 0.1, 0.7, 0.4, rng, (300, 1300), 0.8, 0.1), 0.02, 0.85)
    add(out, tone(0.9, 329.6, 0.06, 0.25, rng), 0.1, 0.12)
    add(out, tone(2.2, 392, 0.1, 0.5, rng), 0.55, 0.12)
    return finish(reverb(soft(out), 1.15, 0.3, 1.6), -3)


def lv_acorde_longo(rng):
    """Um único "Acorde", mais grave e com o dobro do tamanho: o mesmo som, com mais peso."""
    out = acorde(rng, 103.8, 52, MINOR, 311.1, 4.0, 3.2, 0.5, 1300)
    return finish(reverb(soft(out), 1.2, 0.3, 1.8), -3)


# ------------------------------------------------------------------- rank subiu
def rank_tres_acordes(rng):
    """Três "Acordes" subindo devagar, o último bem longo."""
    out = buf(6.0)
    add(out, acorde(rng, 87.3, 44, MINOR, 261.6, 2.4), 0, 0.8)
    add(out, acorde(rng, 116.5, 52, MINOR, 349.2, 2.4), 0.7, 0.85)
    add(out, acorde(rng, 155.6, 58, MINOR, 466.2, 4.2, 3.4, 0.6, 1400), 1.4, 1.0)
    return finish(reverb(soft(out), 1.25, 0.32, 2.0), -3)


def rank_grave(rng):
    """Um "Acorde" muito grave e lento (o grave respira 0,4 s) com cauda longa: solene, sem degraus."""
    out = buf(5.5)
    add(out, deep_pulse(2.4, 41, 0.4, 0.6, 0.93), 0, 1.0)
    add(out, pad(4.6, (82.4, 123.5, 164.8, 246.9), 0.5, 1.1, 0.8, rng, (220, 1300), 1.6, 0.09), 0.05, 0.9)
    add(out, tone(3.6, 246.9, 0.5, 0.8, rng), 0.3, 0.1)
    return finish(reverb(soft(out), 1.3, 0.33, 2.2), -3)


SOUNDS = {
    "digitar-A-gota": d_gota, "digitar-B-palavra": d_palavra,
    "nivel-A-dois-acordes": lv_dois_acordes, "nivel-B-insignia-maior": lv_insignia_maior, "nivel-C-acorde-longo": lv_acorde_longo,
    "rank-A-tres-acordes": rank_tres_acordes, "rank-B-grave": rank_grave,
    # aprovados (mesma semente → idênticos)
    "missao-falhou": falha, "nova-missao": nova_missao, "insignia": insignia,
    "missao-B-acorde": mc_acorde, "xp-A-mini": xp_mini,
}

if __name__ == "__main__":
    dest = Path(sys.argv[1])
    dest.mkdir(parents=True, exist_ok=True)
    for name, fn in SOUNDS.items():
        x = fn(random.Random(name))
        write(dest / f"{name}.wav", x)
        print(f"{name}: {len(x) / SR:.2f}s", flush=True)
