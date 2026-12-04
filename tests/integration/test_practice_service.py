"""Fase 4: missões, Dungeons, Boss, projetos, anexos, cursos, coleção e eventos."""

from __future__ import annotations

import sqlite3
import uuid
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

import pytest

from hunter_system.bootstrap.paths import AppPaths
from hunter_system.content import practice_seed as seed
from hunter_system.domain.skills import SkillState
from hunter_system.persistence import practice_repo as prepo
from hunter_system.persistence import progression_repo as repo
from hunter_system.persistence.db import open_connection
from hunter_system.persistence.gateway import DatabaseGateway
from hunter_system.persistence.migrations.runner import migrate
from hunter_system.services import skill_states
from hunter_system.services.learning_service import EvidenceInput, LearningService
from hunter_system.services.practice_service import (
    CompletionInput,
    CourseInput,
    MissionInput,
    PracticeService,
    PracticeSettings,
    ProjectInput,
    global_facts,
)
from hunter_system.services.progression_service import (
    ActivityInput,
    AwakeningInput,
    ProgressionError,
    ProgressionService,
)

TODAY = date(2026, 12, 4)  # sexta-feira
REPORT = "Fiz todas as etapas e documentei os resultados no repositório."


class Clock:
    def __init__(self) -> None:
        self.today = TODAY

    def __call__(self) -> date:
        return self.today


@dataclass
class Env:
    progression: ProgressionService
    learning: LearningService
    practice: PracticeService
    clock: Clock
    db: sqlite3.Connection
    paths: AppPaths

    def awaken(self) -> None:
        python = next(d.id for d in self.progression.catalog().result().disciplines if d.name == "Python")
        self.progression.complete_awakening(AwakeningInput(
            request_id=str(uuid.uuid4()), name="Hunter", goals={"short": "Python"},
            interest_area_codes=("dev",), self_assessment={python: 2},
        )).result()

    def skills(self, disc: str) -> list:
        return [s for s in self.learning.skills().result() if s.code.startswith(f"{disc}.")]

    def unlock(self, disc: str, n: int) -> None:
        """Registra exercícios até `n` habilidades da disciplina ficarem desbloqueadas."""
        for _ in range(20):
            states = skill_states.compute_states(self.db)
            skills = self.skills(disc)
            unlocked = [s for s in skills if states[s.id] >= SkillState.UNLOCKED]
            if len(unlocked) >= n:
                return
            target = next(s for s in skills if states[s.id] in (SkillState.AVAILABLE, SkillState.IN_PROGRESS))
            self.learning.register_evidence(
                EvidenceInput(str(uuid.uuid4()), target.id, "exercise", f"Exercício de {target.name}", self.clock.today)
            ).result()
        raise AssertionError("não consegui desbloquear")

    def lab(self, disc: str) -> None:
        states = skill_states.compute_states(self.db)
        target = next(s for s in self.skills(disc) if states[s.id] >= SkillState.UNLOCKED)
        self.learning.register_evidence(
            EvidenceInput(str(uuid.uuid4()), target.id, "lab", "Laboratório de teste", self.clock.today)
        ).result()

    def view(self, group: str, code: str):  # noqa: ANN201
        return next(v for v in self.practice.missions(group).result() if v.template.code == code)

    def finish_steps(self, mission_uuid: str) -> None:
        m = prepo.mission_by_uuid(self.db, mission_uuid)
        for i in range(len(m.template.steps)):
            self.practice.mark_step(mission_uuid, i).result()


@pytest.fixture
def env(app_paths: AppPaths) -> Iterator[Env]:
    conn = open_connection(app_paths.db)
    migrate(conn)
    conn.close()
    gw = DatabaseGateway(app_paths.db)
    clock = Clock()
    db = open_connection(app_paths.db)
    yield Env(ProgressionService(gw, today=clock), LearningService(gw, today=clock, seed=1),
              PracticeService(gw, app_paths, today=clock), clock, db, app_paths)
    db.close()
    gw.shutdown()


def _xp(env: Env) -> int:
    return repo.total_xp(env.db)


# ------------------------------------------------------------------ sincronização
def test_seed_templates_and_sync_requires_awakening(env: Env) -> None:
    assert len(prepo.list_templates(env.db)) == len(seed.MISSIONS)
    assert env.practice.sync().result() == ()
    assert prepo.list_missions(env.db) == []


def test_sync_generates_daily_missions_once_and_grants_apprentice(env: Env) -> None:
    env.awaken()
    notices = env.practice.sync().result()
    heads = [n.title for n in notices]
    assert "NOVO TÍTULO OBTIDO" in heads and "EVENTO ESPECIAL DISPONÍVEL" in heads
    daily = prepo.list_missions(env.db, kinds=("daily",))
    assert len(daily) == 3 and all(m.state == "accepted" and m.cycle == TODAY.isoformat() for m in daily)
    assert env.practice.sync().result() == ()  # idempotente
    assert len(prepo.list_missions(env.db, kinds=("daily",))) == 3
    inventory = {code for code, _, _ in prepo.inventory(env.db)}
    assert "frame.apprentice" in inventory


def test_daily_missions_expire_without_penalty_and_new_cycle_starts(env: Env) -> None:
    env.awaken()
    env.practice.sync().result()
    xp = _xp(env)
    env.clock.today = TODAY + timedelta(days=1)
    env.practice.sync().result()
    old = [m for m in prepo.list_missions(env.db, kinds=("daily",)) if m.cycle == TODAY.isoformat()]
    new = [m for m in prepo.list_missions(env.db, kinds=("daily",)) if m.cycle != TODAY.isoformat()]
    assert {m.state for m in old} == {"expired"} and len(new) == 3
    assert _xp(env) == xp  # ausência não tira XP


def test_daily_count_setting(env: Env) -> None:
    env.awaken()
    env.practice.save_settings(PracticeSettings(0, True, "weekly")).result()
    env.practice.sync().result()
    assert prepo.list_missions(env.db, kinds=("daily",)) == []
    with pytest.raises(ProgressionError):
        env.practice.save_settings(PracticeSettings(9, True, "weekly")).result()


def _daily_with(env: Env, code: str) -> str:
    """Avança dias até a missão diária `code` ser sorteada; devolve o uuid."""
    for i in range(60):
        env.clock.today = TODAY + timedelta(days=i)
        env.practice.sync().result()
        for m in prepo.list_missions(env.db, kinds=("daily",)):
            if m.template.code == code and m.cycle == env.clock.today.isoformat():
                return m.uuid
    raise AssertionError(f"{code} nunca foi sorteada")


def test_daily_check_is_verified(env: Env) -> None:
    env.awaken()
    mission = _daily_with(env, "daily.log")
    with pytest.raises(ProgressionError, match="Ainda não verificado"):
        env.practice.complete(CompletionInput(mission)).result()
    python = next(d.id for d in env.progression.catalog().result().disciplines if d.name == "Python")
    env.progression.register_activity(
        ActivityInput(str(uuid.uuid4()), "simple", "Li um capítulo", env.clock.today, python)
    ).result()
    xp = _xp(env)
    r = env.practice.complete(CompletionInput(mission)).result()
    assert r.activity is not None and r.activity.xp_awarded == 25
    assert _xp(env) == xp + 25
    assert env.practice.complete(CompletionInput(mission)).result().duplicate  # idempotente
    assert _xp(env) == xp + 25
    assert any(n.title == "CONQUISTA DESBLOQUEADA" for n in r.notices)


def test_daily_steps_must_be_marked(env: Env) -> None:
    env.awaken()
    mission = _daily_with(env, "daily.docs")
    with pytest.raises(ProgressionError, match="etapas"):
        env.practice.complete(CompletionInput(mission)).result()
    env.finish_steps(mission)
    assert prepo.mission_by_uuid(env.db, mission).state == "in_progress"
    assert env.practice.complete(CompletionInput(mission)).result().activity.xp_awarded == 25


# ------------------------------------------------------------------ principais
def test_main_mission_requires_prerequisites_and_report(env: Env) -> None:
    env.awaken()
    v = env.view("missions", "main.linux_server")
    assert v.state == "locked" and v.criteria
    with pytest.raises(ProgressionError, match="pré-requisitos"):
        env.practice.accept(v.key).result()
    env.unlock("linux", 5)
    v = env.view("missions", "main.linux_server")
    assert v.state == "available"
    mission = env.practice.accept(v.key).result()
    assert env.practice.accept(mission).result() == mission  # idempotente
    env.finish_steps(mission)
    with pytest.raises(ProgressionError, match="relatório"):
        env.practice.complete(CompletionInput(mission, report="curto")).result()
    r = env.practice.complete(CompletionInput(mission, report=REPORT, link="https://example.com/repo")).result()
    assert r.activity.xp_awarded == 250
    assert r.evidence_skills  # evidências de exercício nas habilidades ligadas
    with pytest.raises(ProgressionError):
        env.practice.cancel(mission, "mudei de ideia").result()
    assert env.practice.archive(mission).result()


def test_cancel_and_invalid_link(env: Env) -> None:
    env.awaken()
    v = env.view("missions", "side.new_tech")
    mission = env.practice.accept(v.key).result()
    env.finish_steps(mission)
    with pytest.raises(ProgressionError, match="link"):
        env.practice.complete(CompletionInput(mission, link="ftp://x")).result()
    assert env.practice.cancel(mission, "sem tempo agora").result()
    assert prepo.mission_by_uuid(env.db, mission).state == "cancelled"
    events = prepo.mission_events(env.db, prepo.mission_by_uuid(env.db, mission).id)
    assert [e.to_state for e in events] == ["accepted", "in_progress", "cancelled"]


def test_custom_mission(env: Env) -> None:
    env.awaken()
    code = env.practice.add_mission(MissionInput(str(uuid.uuid4()), "side", "Ler sobre Docker", "", ("Ler", "Resumir"))).result()
    v = env.view("missions", code)
    assert v.state == "accepted" and v.template.origin == "user"
    with pytest.raises(ProgressionError, match="título"):
        env.practice.add_mission(MissionInput(str(uuid.uuid4()), "side", "ler sobre docker", "", ())).result()


# ------------------------------------------------------------------ Dungeons, anexos e Boss
def test_dungeon_with_attachments_registers_lab_evidence(env: Env, tmp_path: Path) -> None:
    env.awaken()
    env.unlock("linux", 6)
    mission = env.practice.accept(env.view("dungeons", "dungeon.linux_users").key).result()
    env.finish_steps(mission)
    f = tmp_path / "saida.txt"
    f.write_text("resultado dos testes", encoding="utf-8")
    r = env.practice.complete(CompletionInput(mission, report=REPORT, attachments=(f, f))).result()
    assert r.activity.xp_awarded == 100
    assert set(r.evidence_skills) | set(r.skipped_skills) == {"Usuários e grupos", "Permissões"}
    atts = prepo.attachments_for(env.db, "mission", mission)
    assert len(atts) == 1  # mesmo conteúdo → um anexo só
    stored = env.paths.attachments / atts[0].rel_path
    assert stored.read_text(encoding="utf-8") == "resultado dos testes" and f.exists()
    assert skill_states.rank_facts(env.db).dungeons_completed == 1
    assert global_facts(env.db, TODAY)["dungeons"] == 1


def test_attachment_limits(env: Env, tmp_path: Path) -> None:
    env.awaken()
    mission = env.practice.accept(env.view("missions", "side.new_tech").key).result()
    with pytest.raises(ProgressionError, match="não encontrado"):
        env.practice.attach("mission", mission, (tmp_path / "nao-existe.txt",)).result()


def _boss_ready(env: Env) -> str:
    env.awaken()
    env.unlock("linux", 11)
    for code in ("dungeon.linux_users", "dungeon.linux_service"):
        m = env.practice.accept(env.view("dungeons", code).key).result()
        env.finish_steps(m)
        env.practice.complete(CompletionInput(m, report=REPORT)).result()
    m = env.practice.accept(env.view("dungeons", "boss.troubleshooting").key).result()
    env.finish_steps(m)
    return m


def test_boss_rubric_fail_keeps_mission_open(env: Env) -> None:
    mission = _boss_ready(env)
    xp = _xp(env)
    with pytest.raises(ProgressionError, match="rubrica"):
        env.practice.complete(CompletionInput(mission, report=REPORT)).result()
    low = {"reasoning": 2, "knowledge": 3, "execution": 1, "quality": 3}
    r = env.practice.complete(CompletionInput(mission, report=REPORT, rubric=low)).result()
    assert not r.passed and r.rubric.gaps == ["reasoning", "execution"]
    m = prepo.mission_by_uuid(env.db, mission)
    assert m.state == "in_progress" and m.report["rubric"] == low
    assert _xp(env) == xp


def test_boss_pass_registers_project_evidence(env: Env) -> None:
    mission = _boss_ready(env)
    good = {"reasoning": 4, "knowledge": 4, "execution": 3, "quality": 4}
    r = env.practice.complete(CompletionInput(mission, report=REPORT, rubric=good)).result()
    assert r.passed and r.activity.xp_awarded == 250
    assert r.rubric.strengths == ["reasoning", "knowledge", "quality"]
    assert skill_states.rank_facts(env.db).boss_challenges == 1
    titles = [n for n in r.notices if n.title == "CONQUISTA DESBLOQUEADA"]
    assert any("Primeiro Boss" in n.lines for n in titles)


# ------------------------------------------------------------------ ocultas
def test_hidden_mission_discovery_respects_setting(env: Env) -> None:
    env.awaken()
    env.unlock("linux", 3)
    env.practice.save_settings(PracticeSettings(3, False, "weekly")).result()
    for _ in range(3):
        env.lab("linux")
    env.practice.sync().result()
    assert not any(v.template.code == "hidden.lab_streak" for v in env.practice.missions("missions").result())
    env.practice.save_settings(PracticeSettings(3, True, "weekly")).result()
    notices = env.practice.sync().result()
    found = [n for n in notices if n.title == "MISSÃO OCULTA DESCOBERTA"]
    assert found and "Laboratórios" in found[0].lines[1]
    v = env.view("missions", "hidden.lab_streak")
    assert v.state == "available" and v.mission.discovered_reason
    assert env.practice.sync().result() == () or all(n.title != "MISSÃO OCULTA DESCOBERTA" for n in env.practice.sync().result())


# ------------------------------------------------------------------ projetos
def test_project_lifecycle(env: Env) -> None:
    env.awaken()
    env.unlock("python", 3)
    skills = [s.id for s in env.skills("python")[:2]]
    project = env.practice.save_project(ProjectInput("Organizador de arquivos", skill_ids=tuple(skills),
                                                     steps=("Planejar", "Implementar"))).result()
    with pytest.raises(ProgressionError, match="nome"):
        env.practice.save_project(ProjectInput("organizador de arquivos")).result()
    assert env.practice.set_project_state(project, "active").result()
    with pytest.raises(ProgressionError, match="etapas"):
        env.practice.complete_project(project, REPORT).result()
    pv = next(p for p in env.practice.projects().result() if p.project.uuid == project)
    for step in pv.steps:
        env.practice.toggle_project_step(project, step.id, True).result()
    r = env.practice.complete_project(project, REPORT).result()
    assert r.activity.xp_awarded == 250 and len(r.evidence_skills) == 2
    assert env.practice.complete_project(project, REPORT).result().duplicate
    assert global_facts(env.db, TODAY)["projects_completed"] == 1


def test_registering_a_project_is_not_proof(env: Env) -> None:
    env.awaken()
    xp = _xp(env)
    env.practice.save_project(ProjectInput("Só uma ideia")).result()
    assert _xp(env) == xp and global_facts(env.db, TODAY)["labs"] == 0


# ------------------------------------------------------------------ cursos
def test_course_completion_xp_once_and_certification_achievement(env: Env) -> None:
    env.awaken()
    data = CourseInput("Linux Essentials", "official_certification", "completed", institution="LPI",
                       finished_on=TODAY - timedelta(days=200), hours=40)
    r = env.practice.save_course(data).result()
    assert r.activity is not None and r.activity.xp_awarded == 50
    course = env.practice.courses().result()[0].course
    r2 = env.practice.save_course(CourseInput("Linux Essentials", "official_certification", "completed",
                                              finished_on=TODAY - timedelta(days=200), course_uuid=course.uuid)).result()
    assert r2.activity is None  # XP não se repete
    with pytest.raises(ProgressionError, match="concluído"):
        env.practice.save_course(CourseInput("Linux Essentials", "official_certification", "in_progress",
                                             course_uuid=course.uuid)).result()
    assert {"first_cert"} <= {u.code for u in prepo.unlocked(env.db, "achievement_unlock")}


def test_free_course_is_not_certification(env: Env) -> None:
    env.awaken()
    env.practice.save_course(CourseInput("Curso livre de Git", "free_course", "completed", finished_on=TODAY)).result()
    facts = global_facts(env.db, TODAY)
    assert facts["courses_completed"] == 1 and facts["certs_any"] == 0 and facts["certs_official"] == 0


# ------------------------------------------------------------------ coleção
def test_equip_rules(env: Env) -> None:
    env.awaken()
    env.practice.sync().result()
    with pytest.raises(ProgressionError, match="título"):
        env.practice.equip("title", "architect").result()
    assert env.practice.equip("title", "apprentice").result()
    assert env.practice.equip("frame", "frame.apprentice").result()
    with pytest.raises(ProgressionError):
        env.practice.equip("theme", "frame.apprentice").result()
    with pytest.raises(ProgressionError, match="não tem"):
        env.practice.equip("theme", "theme.violet").result()
    profile = env.practice.profile().result()
    assert profile.title == "Aprendiz" and profile.frame_color == "#22d3ee"
    assert env.practice.equip("title", None).result()


def test_achievements_need_requirements(env: Env) -> None:
    env.awaken()
    env.practice.sync().result()
    col = env.practice.collection().result()
    unlocked = {a.code for a in col.achievements if a.unlocked_at}
    assert unlocked == set()  # nada foi feito ainda
    boss = next(a for a in col.achievements if a.code == "first_boss")
    assert boss.criteria == ("Boss Challenges vencidos: 0/1",)


# ------------------------------------------------------------------ eventos
def test_weekly_event_lifecycle(env: Env) -> None:
    env.awaken()
    env.practice.sync().result()
    ov = env.practice.events().result()
    assert ov.current is not None
    assert ov.current.event.starts_on == "2026-11-30" and ov.current.event.ends_on == "2026-12-06"
    with pytest.raises(ProgressionError, match="objetivos"):
        env.practice.complete_event(ov.current.event.uuid).result()
    env.clock.today = TODAY + timedelta(days=7)
    env.practice.sync().result()
    events = prepo.list_events(env.db)
    assert [e.state for e in events] == ["active", "expired"]


def test_event_completion_rewards(env: Env) -> None:
    from hunter_system.persistence import learning_repo as lrepo
    from hunter_system.services.learning_service import QuizSubmission

    env.awaken()
    for week in range(12):  # semana cujo tema é Linux
        env.clock.today = TODAY + timedelta(days=7 * week)
        env.practice.sync().result()
        ev = env.practice.events().result().current
        if ev.template.code == "event.linux_week":
            break
    else:
        raise AssertionError("tema de Linux não apareceu")
    linux = next(d.id for d in env.progression.catalog().result().disciplines if d.name == "Linux")
    for _ in range(3):
        env.progression.register_activity(
            ActivityInput(str(uuid.uuid4()), "simple", "Terminal", env.clock.today, linux)).result()
    with pytest.raises(ProgressionError, match="objetivos"):
        env.practice.complete_event(ev.event.uuid).result()
    skill = env.skills("linux")[0]
    plan = env.learning.quiz_plan(skill.id).result()
    rows = lrepo.questions_by_ids(env.db, [q.id for q in plan.questions])
    env.learning.submit_answers(QuizSubmission(plan.attempt_uuid, "quiz", {q.id: rows[q.id].correct_index for q in plan.questions},
                                               skill.id)).result()
    ev = env.practice.events().result().current
    assert ev.complete_ready
    r = env.practice.complete_event(ev.event.uuid).result()
    assert r.activity.xp_awarded == 100
    assert any(n.title == "ITEM OBTIDO" for n in r.notices)
    assert env.practice.complete_event(ev.event.uuid).result().duplicate


def test_events_can_be_disabled(env: Env) -> None:
    env.awaken()
    env.practice.save_settings(PracticeSettings(3, True, "off")).result()
    env.practice.sync().result()
    assert prepo.list_events(env.db) == []


# ------------------------------------------------------------------ integridade
def test_closed_mission_is_protected_by_trigger(env: Env) -> None:
    env.awaken()
    mission = env.practice.accept(env.view("missions", "side.new_tech").key).result()
    env.practice.cancel(mission, "teste").result()
    with pytest.raises(sqlite3.IntegrityError):
        env.db.execute("UPDATE mission SET state = 'completed' WHERE uuid = ?", (mission,))
    with pytest.raises(sqlite3.IntegrityError):
        env.db.execute("DELETE FROM mission_event")


def test_rank_c_dungeon_criterion_available(env: Env) -> None:
    env.awaken()
    status = env.progression.overview().result()
    assert status.awakened
    from hunter_system.domain import ranks

    ev = ranks.evaluate("C", skill_states.rank_facts(env.db))
    assert all(c.available for c in ev.criteria)
