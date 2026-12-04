"""Cálculo compartilhado: estados das habilidades, bônus de habilidade e fatos de rank.

Usado pelos serviços de progressão, aprendizagem e Reavaliação. Roda sempre na
thread do banco, com a conexão recebida.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass

from hunter_system.domain import ranks
from hunter_system.domain import skills as rules
from hunter_system.domain.skills import SkillFacts, SkillState
from hunter_system.persistence import learning_repo as lrepo
from hunter_system.persistence import progression_repo as repo


@dataclass(frozen=True)
class SkillChange:
    skill_id: int
    skill_name: str
    before: SkillState
    after: SkillState


def skill_facts(conn: sqlite3.Connection) -> dict[int, SkillFacts]:
    studied = lrepo.skills_with_study(conn)
    max_level: dict[int, int] = {}
    quiz: set[int] = set()
    for ev in lrepo.list_evidence(conn):
        if not ev.active:
            continue
        max_level[ev.skill_id] = max(max_level.get(ev.skill_id, 0), ev.level)
        if ev.kind == "quiz":
            quiz.add(ev.skill_id)
    return {
        s.id: SkillFacts(max_evidence_level=max_level.get(s.id, 0), quiz_passed=s.id in quiz, has_study=s.id in studied)
        for s in lrepo.list_skills(conn)
    }


def compute_states(conn: sqlite3.Connection) -> dict[int, SkillState]:
    return rules.compute_states(lrepo.prerequisites(conn), skill_facts(conn))


def reconcile_skill_bonuses(conn: sqlite3.Connection, before: dict[int, SkillState]) -> tuple[list[SkillChange], dict[str, int]]:
    """Depois de uma mudança em evidências: ajusta bônus e devolve o que mudou.

    Os bônus "habilidade desbloqueada" e "habilidade dominada" existem se e somente
    se o estado atual justificar (estorno de evidência estorna o bônus).
    """
    from hunter_system.services.progression_service import reconcile_bonus  # evita import circular

    after = compute_states(conn)
    names = {s.id: s for s in lrepo.list_skills(conn)}
    attribute_changes: dict[str, int] = {}
    for skill_id, state in after.items():
        skill = names[skill_id]
        reconcile_bonus(
            conn, "skill_unlocked", skill.uuid, state >= SkillState.UNLOCKED,
            f"Habilidade desbloqueada: {skill.name}", attribute_changes,
        )
        reconcile_bonus(
            conn, "skill_mastered", skill.uuid, state == SkillState.MASTERED,
            f"Habilidade dominada: {skill.name}", attribute_changes,
        )
    changes = [
        SkillChange(sid, names[sid].name, before.get(sid, SkillState.AVAILABLE), st)
        for sid, st in after.items()
        if before.get(sid) is not None and before[sid] != st
    ]
    return changes, {k: v for k, v in attribute_changes.items() if v}


def rank_facts(conn: sqlite3.Connection) -> ranks.RankFacts:
    curve = repo.active_curve(conn, "discipline")
    level5 = sum(1 for total in repo.xp_by_discipline(conn).values() if curve.progress(total).level >= 5)
    states = compute_states(conn)
    skills = {s.id: s for s in lrepo.list_skills(conn)}
    unlocked = [sid for sid, st in states.items() if st >= SkillState.UNLOCKED]
    mastered = [sid for sid, st in states.items() if st == SkillState.MASTERED]
    labs = sum(1 for ev in lrepo.list_evidence(conn) if ev.active and ev.kind in ("lab", "project"))
    from hunter_system.persistence import practice_repo  # Fase 4: Dungeons e Boss Challenges

    by_kind, _ = practice_repo.completed_counts(conn)
    return ranks.RankFacts(
        awakened=repo.get_character(conn) is not None,
        skills_unlocked_ev2=len(unlocked),
        projects_or_labs=labs,
        disciplines_level5=level5,
        skills_mastered_ev3=len(mastered),
        mastered_skill_areas=len({skills[sid].area_id for sid in mastered}),
        dungeons_completed=by_kind["dungeon"],
        boss_challenges=by_kind["boss"],
    )
