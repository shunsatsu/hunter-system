"""Décima rodada (só síntese): variações em volta dos dois que ficaram "quase bons" na rodada 9 —
SUBIU DE NÍVEL "Ressonância" e DIGITAÇÃO "Eco escuro". Cada variação muda UMA coisa por vez, para
ficar fácil dizer o que melhorou.
Uso: python -I gen_sons10.py <pasta_saida>
"""

import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for d in ("sons", "sons7", "sons8", "sons9"):
    sys.path.insert(0, str(ROOT / d))
from gen_sons import SR, add, bandpass, buf, env_ad, finish, lowpass, mul, noise, reverb, sine, write  # noqa: E402
from gen_sons8 import trim  # noqa: E402
from gen_sons9 import center, d_eco_escuro, lv_ressonancia  # noqa: E402


# ------------------------------------------------------------------- Ressonância (subiu de nível)
def resson(rng, f=246.9, beat=5.0, attack=0.08, tau=0.22, hold=0.1, room=(0.9, 0.22, 0.6), air=0.0, maxlen=1.3):
    sec = 0.9 + hold
    p = buf(sec)
    add(p, sine(sec, f), 0, 1.0)
    add(p, sine(sec, f + beat, phase=1.0), 0, 0.8)
    if air:
        n = noise(sec, rng)
        add(p, bandpass(bandpass(n, f, 30), f, 30), 0, air)
    out = mul(p, env_ad(len(p), attack, tau, hold))
    return trim(finish(reverb(center(out), *room), -5), maxlen)


def r_lenta(rng):
    """Vibração mais lenta (3 Hz em vez de 5): mais "onda", menos tremido."""
    return resson(rng, beat=3.0)


def r_mais_baixa(rng):
    """Um tom abaixo (220 Hz), mesma vibração."""
    return resson(rng, f=220.0)


def r_com_ar(rng):
    """A mesma, com um pouco de ar soprado na mesma nota por baixo (mais "presença")."""
    return resson(rng, air=0.5)


def r_respira(rng):
    """Entra mais devagar (150 ms) e com um pouco mais de eco."""
    return resson(rng, attack=0.15, room=(1.0, 0.28, 0.7), maxlen=1.4)


# ------------------------------------------------------------------- Eco escuro (digitação)
def eco(rng, f=250.0, f_end=None, attack=0.003, tau=0.009, partner=0.0, room=(0.9, 0.35, 0.3), lp=800, maxlen=0.3):
    sec = 0.04
    out = mul(sine(sec, f, f_end or f, curve=0.6), env_ad(int(sec * SR), attack, tau))
    if partner:
        add(out, mul(sine(sec, f * 1.06), env_ad(int(sec * SR), attack, tau)), 0, partner)
    return trim(finish(reverb(lowpass(out, lp), *room), -18), maxlen)


def e_fundo(rng):
    """Mais grave (200 Hz) e sala maior: mais "caverna"."""
    return eco(rng, f=200.0, room=(1.1, 0.4, 0.4), maxlen=0.4)


def e_choque(rng):
    """Com uma segunda nota colada (choque de segunda menor) dentro da mesma sala: mais inquietante."""
    return eco(rng, partner=0.7)


def e_caindo(rng):
    """O tom cai um pouco (260 → 220 Hz) enquanto soa: como uma gota pesada."""
    return eco(rng, f=260.0, f_end=220.0)


def e_seco(rng):
    """Menos eco e ataque mais macio: o mesmo timbre, mais discreto para textos longos."""
    return eco(rng, attack=0.005, room=(0.7, 0.22, 0.18), maxlen=0.2)


SOUNDS = {
    "nivel-ressonancia-original": lv_ressonancia,
    "nivel-ressonancia-lenta": r_lenta, "nivel-ressonancia-mais-baixa": r_mais_baixa,
    "nivel-ressonancia-com-ar": r_com_ar, "nivel-ressonancia-respira": r_respira,
    "digitar-eco-original": d_eco_escuro,
    "digitar-eco-fundo": e_fundo, "digitar-eco-choque": e_choque, "digitar-eco-caindo": e_caindo, "digitar-eco-seco": e_seco,
}

if __name__ == "__main__":
    dest = Path(sys.argv[1])
    dest.mkdir(parents=True, exist_ok=True)
    for name, fn in SOUNDS.items():
        x = fn(random.Random(name))
        write(dest / f"{name}.wav", x)
        print(f"{name}: {len(x) / SR:.2f}s", flush=True)
