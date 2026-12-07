"""Troféus por disciplina (v0.7.0): calcula o que já foi cumprido e registra os troféus obtidos.

Regras:
- tudo é calculado do histórico real (atividades com tópico, laboratórios aprovados, estados das
  habilidades, XP por disciplina); a interface nunca concede troféu;
- `trophy_unlock` é append-only: um troféu obtido não se perde (como as conquistas);
- troféu não dá XP nem atributo;
- muitos troféus de uma vez (ex.: primeira abertura depois da atualização) viram UM aviso resumido.
"""

from __future__ import annotations

import sqlite3
from concurrent.futures import Future
from dataclasses import dataclass

from hunter_system.clock import iso_now
from hunter_system.content import trophies as content
from hunter_system.content.trophies import Trophy
from hunter_system.domain.skills import SkillState
from hunter_system.persistence import audit
from hunter_system.persistence import learning_repo as lrepo
from hunter_system.persistence import progression_repo as repo
from hunter_system.persistence.gateway import DatabaseGateway
from hunter_system.services import skill_states

SUMMARY_AFTER = 3  # mais que isso numa só verificação: um aviso resumido
SUMMARY_NAMES = 5


@dataclass(frozen=True)
class TrophyFacts:
    topic_minutes: dict[tuple[str, str], int]  # (disciplina, tópico) → minutos
    labs_passed: frozenset[str]
    skills_mastered: frozenset[str]  # "disciplina.chave"
    levels: dict[str, int]  # disciplina → nível


@dataclass(frozen=True)
class TrophyView:
    trophy: Trophy
    unlocked_at: str | None
    progress: str  # ex.: "35/60 min", "nível 3/5", "4/9 troféus"
    ratio: float  # 0..1


@dataclass(frozen=True)
class TrophyOverview:
    views: tuple[TrophyView, ...]
    unlocked: int
    total: int
    by_tier: dict[str, tuple[int, int]]  # metal → (obtidos, total)


# ---------------------------------------------------------------------------- fatos
def facts(conn: sqlite3.Connection) -> TrophyFacts:
    minutes: dict[tuple[str, str], int] = {}
    for disc, topic, total in conn.execute(
        "SELECT d.code, t.topic, SUM(COALESCE(a.duration_min, 0)) FROM activity_topic t"
        " JOIN activity a ON a.id = t.activity_id JOIN discipline d ON d.id = a.discipline_id"
        " WHERE a.reversed_at IS NULL GROUP BY d.code, t.topic"
    ):
        minutes[(disc, topic)] = int(total or 0)
    labs = frozenset(r[0] for r in conn.execute("SELECT DISTINCT lab_key FROM lab_attempt WHERE passed = 1"))
    states = skill_states.compute_states(conn)
    mastered = frozenset(s.code for s in lrepo.list_skills(conn) if states.get(s.id) == SkillState.MASTERED)
    curve = repo.active_curve(conn, "discipline")
    xp = repo.xp_by_discipline(conn)
    levels = {d.code: curve.progress(xp.get(d.id, 0)).level for d in repo.list_disciplines(conn)}
    return TrophyFacts(minutes, labs, mastered, levels)


def _progress(t: Trophy, f: TrophyFacts, unlocked: set[str]) -> tuple[bool, str, float]:
    """(cumprido?, texto do progresso, razão 0..1)."""
    if t.kind == "topic":
        m = f.topic_minutes.get((t.discipline, t.target), 0)
        return m >= content.TOPIC_MINUTES, f"{min(m, content.TOPIC_MINUTES)}/{content.TOPIC_MINUTES} min", min(1.0, m / content.TOPIC_MINUTES)
    if t.kind == "lab":
        ok = t.target in f.labs_passed
        return ok, "aprovado" if ok else "não aprovado", float(ok)
    if t.kind == "skill":
        ok = f"{t.discipline}.{t.target}" in f.skills_mastered
        return ok, "dominada" if ok else "não dominada", float(ok)
    if t.kind == "level":
        need = int(t.target)
        have = f.levels.get(t.discipline, 0)
        return have >= need, f"nível {min(have, need)}/{need}", min(1.0, have / need)
    others = [o.code for o in content.for_discipline(t.discipline) if o.kind != "master"]
    done = sum(1 for c in others if c in unlocked)
    return done == len(others), f"{done}/{len(others)} troféus", done / len(others) if others else 0.0


def unlocked_map(conn: sqlite3.Connection) -> dict[str, str]:
    return {r[0]: r[1] for r in conn.execute("SELECT code, unlocked_at FROM trophy_unlock ORDER BY id")}


# ---------------------------------------------------------------------------- concessão
def grant(conn: sqlite3.Connection) -> list[tuple[str, tuple[str, ...]]]:
    """Registra os troféus recém-cumpridos (chamar dentro de uma transação). Devolve os avisos."""
    if repo.get_character(conn) is None:
        return []
    f = facts(conn)
    have = unlocked_map(conn)
    unlocked = set(have)
    now = iso_now()
    new: list[Trophy] = []
    # Os "Mestre" vêm por último na lista de cada disciplina, então veem os troféus concedidos antes.
    for t in content.all_trophies():
        if t.code in unlocked:
            continue
        ok, progress, _ = _progress(t, f, unlocked)
        if not ok:
            continue
        cur = conn.execute(
            "INSERT INTO trophy_unlock (code, unlocked_at, facts) VALUES (?, ?, json_object('progress', ?))"
            " ON CONFLICT(code) DO NOTHING",
            (t.code, now, progress),
        )
        if cur.rowcount == 1:
            unlocked.add(t.code)
            new.append(t)
            audit.append_event(conn, event_type="trophy.unlocked", origin="system", payload={"trophy": t.code})
    if not new:
        return []
    if len(new) <= SUMMARY_AFTER:
        return [("TROFÉU OBTIDO", (t.name, f"{t.discipline_name} · {t.tier}")) for t in new]
    names = [f"{t.name} ({t.discipline_name})" for t in new[:SUMMARY_NAMES]]
    if len(new) > SUMMARY_NAMES:
        names.append(f"… e mais {len(new) - SUMMARY_NAMES}. Veja a guia Troféus.")
    return [(f"{len(new)} TROFÉUS OBTIDOS", tuple(names))]


def overview(conn: sqlite3.Connection) -> TrophyOverview:
    f = facts(conn)
    have = unlocked_map(conn)
    unlocked = set(have)
    views = []
    by_tier = {tier: [0, 0] for tier in content.TIERS}
    for t in content.all_trophies():
        _ok, progress, ratio = _progress(t, f, unlocked)
        at = have.get(t.code)
        views.append(TrophyView(t, at, progress, 1.0 if at else ratio))
        by_tier[t.tier][1] += 1
        by_tier[t.tier][0] += int(at is not None)
    return TrophyOverview(tuple(views), len([v for v in views if v.unlocked_at]), len(views),
                          {k: (v[0], v[1]) for k, v in by_tier.items()})


class TrophyService:
    def __init__(self, gateway: DatabaseGateway) -> None:
        self._gateway = gateway

    def overview(self) -> Future[TrophyOverview]:
        return self._gateway.submit(overview)
