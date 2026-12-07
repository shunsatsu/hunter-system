"""Décima segunda rodada (só síntese): a "Ressonância" (subiu de nível) igualzinha, só mudando a NOTA.
Tudo o mais fica como na original (vibração de 5 Hz, envelope, eco, filtro da região média).
Uso: python -I gen_sons12.py <pasta_saida>
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for d in ("sons", "sons7", "sons8", "sons9", "sons10"):
    sys.path.insert(0, str(ROOT / d))
from gen_sons import SR, add, buf, env_ad, finish, mul, reverb, sine, write  # noqa: E402
from gen_sons8 import trim  # noqa: E402
from gen_sons9 import center  # noqa: E402


def resson(f):
    """Cópia exata da Ressonância da rodada 9 (sons9/gen_sons9.py), com a nota como parâmetro."""
    sec = 0.9
    p = buf(sec)
    add(p, sine(sec, f), 0, 1.0)
    add(p, sine(sec, f + 5.0, phase=1.0), 0, 0.8)
    out = mul(p, env_ad(len(p), 0.08, 0.22, 0.1))
    return trim(finish(reverb(center(out), 0.9, 0.22, 0.6), -5), 1.3)

# nome da nota (padrão brasileiro: Dó Ré Mi Fá Sol Lá Si) → frequência
NOTAS = [
    ("1-Fa-sustenido-3", "Fá♯3", 185.0),
    ("2-Sol-3", "Sol3", 196.0),
    ("3-La-3", "Lá3", 220.0),
    ("4-Si-3", "Si3 (a original)", 246.9),
    ("5-Do-4", "Dó4", 261.6),
    ("6-Re-4", "Ré4", 293.7),
    ("7-Mi-4", "Mi4", 329.6),
    ("8-Sol-4", "Sol4", 392.0),
]

if __name__ == "__main__":
    dest = Path(sys.argv[1])
    dest.mkdir(parents=True, exist_ok=True)
    for key, label, f in NOTAS:
        x = resson(f)
        write(dest / f"ressonancia-{key}.wav", x)
        print(f"{key} ({f} Hz): {len(x) / SR:.2f}s", flush=True)
