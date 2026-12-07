"""Recria os sons ORIGINAIS aprovados para a v0.6.0 (síntese pura em Python, sem amostras externas).

Os geradores `gen_sons*.py` desta pasta são as rodadas de criação dos sons; este script escolhe os
aprovados e grava os WAV usados pelo app em `src/hunter_system/ui/sounds/`.

Uso (pode levar alguns minutos — a reverberação é calculada amostra a amostra):
    python -I tools/sounds/build_app_sounds.py [pasta_saida]
"""

from __future__ import annotations

import importlib
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

# evento do app → (módulo gerador, nome do som na rodada)
APPROVED: dict[str, tuple[str, str]] = {
    "notice": ("gen_sons", "05-aviso-grave-B"),  # Aviso do Sistema (aviso grave B)
    "error": ("gen_sons5", "missao-falhou"),  # algo falhou / perdeu
    "new_mission": ("gen_sons5", "nova-missao"),  # nova missão / evento disponível
    "badge": ("gen_sons5", "insignia"),  # conquista, título, habilidade desbloqueada
    "completed": ("gen_sons5", "missao-B-acorde"),  # missão concluída (acorde)
    "xp": ("gen_sons5", "xp-A-mini"),  # XP ganho (mini)
    "rank_up": ("gen_sons5", "rank-B-grave"),  # rank subiu (grave)
    "typing": ("gen_sons10", "digitar-eco-seco"),  # digitação (eco seco), por letra
}
LEVEL_UP_HZ = 220.0  # subiu de nível: "Ressonância" na nota Lá3


def build(dest: Path) -> list[Path]:
    from gen_sons import write  # noqa: PLC0415

    dest.mkdir(parents=True, exist_ok=True)
    out = []
    for event, (module, key) in APPROVED.items():
        fn = importlib.import_module(module).SOUNDS[key]
        path = dest / f"{event}.wav"
        write(path, fn(random.Random(key)))
        out.append(path)
        print(f"{event}: {key}", flush=True)
    path = dest / "level_up.wav"
    write(path, importlib.import_module("gen_sons12").resson(LEVEL_UP_HZ))
    out.append(path)
    print("level_up: ressonancia La3", flush=True)
    return out


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE.parent.parent / "src" / "hunter_system" / "ui" / "sounds"
    build(target)
