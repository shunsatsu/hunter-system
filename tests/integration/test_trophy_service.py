"""v0.7.0 — troféus por disciplina: gatilhos reais, todos os troféus, sem XP, append-only e avisos."""

import sqlite3
import uuid
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date

import pytest

from hunter_system.bootstrap.paths import AppPaths
from hunter_system.content import trophies as content
from hunter_system.content.labs import lab_by_key
from hunter_system.persistence import progression_repo as repo
from hunter_system.persistence.db import open_connection, transaction
from hunter_system.persistence.gateway import DatabaseGateway
from hunter_system.persistence.migrations.runner import migrate
from hunter_system.services import trophy_service
from hunter_system.services.lab_service import LabService, LabSubmission
from hunter_system.services.practice_service import PracticeService
from hunter_system.services.progression_service import (
    ActivityInput,
    AwakeningInput,
    ProgressionError,
    ProgressionService,
)
from hunter_system.services.trophy_service import TrophyFacts, TrophyService

TODAY = date(2026, 12, 7)


@dataclass
class Env:
    progression: ProgressionService
    practice: PracticeService
    labs: LabService
    trophies: TrophyService
    db: sqlite3.Connection

    def awaken(self) -> None:
        cat = self.progression.catalog().result()
        py = next(d.id for d in cat.disciplines if d.name == "Python")
        self.progression.complete_awakening(AwakeningInput(
            request_id=str(uuid.uuid4()), name="Hunter", goals={"short": "Python"},
            interest_area_codes=("dev",), self_assessment={py: 3},
        )).result()

    def disc(self, code: str) -> int:
        return next(d.id for d in self.progression.catalog().result().disciplines if d.code == code)

    def study(self, code: str, topic: str | None, minutes: int | None) -> str:
        rid = str(uuid.uuid4())
        self.progression.register_activity(ActivityInput(
            request_id=rid, rule_code="study_module", title="Estudo", occurred_on=TODAY,
            discipline_id=self.disc(code), duration_min=minutes, topic=topic)).result()
        return rid

    def unlocked(self) -> set[str]:
        return {r[0] for r in self.db.execute("SELECT code FROM trophy_unlock")}

    def xp(self) -> int:
        return repo.total_xp(self.db)


@pytest.fixture
def env(app_paths: AppPaths) -> Iterator[Env]:
    conn = open_connection(app_paths.db)
    migrate(conn)
    conn.close()
    gw = DatabaseGateway(app_paths.db)
    db = open_connection(app_paths.db)
    labs = LabService(gw, today=lambda: TODAY)
    yield Env(ProgressionService(gw, today=lambda: TODAY), PracticeService(gw, app_paths, today=lambda: TODAY),
              labs, TrophyService(gw), db)
    labs.close()
    db.close()
    gw.shutdown()


# ---------------------------------------------------------------------------- catálogo
def test_catalog_is_unique_and_covers_every_discipline() -> None:
    trophies = content.all_trophies()
    codes = [t.code for t in trophies]
    assert len(codes) == len(set(codes))
    assert {t.discipline for t in trophies} == {t.discipline for t in trophies if t.kind == "master"}
    assert len({t.discipline for t in trophies}) == 81
    for t in trophies:
        assert t.tier in content.TIERS and t.kind in content.KINDS and t.name and t.goal
        assert len(t.code) <= 200
    # cada disciplina: tópicos do guia + laboratórios + níveis 5/10/20 + Mestre (o Mestre por último)
    for disc in {t.discipline for t in trophies}:
        own = content.for_discipline(disc)
        assert own[-1].kind == "master"
        assert sum(1 for t in own if t.kind == "topic") >= 5
        assert sum(1 for t in own if t.kind == "lab") >= 1
        assert [t.target for t in own if t.kind == "level"] == ["5", "10", "20"]


def test_styles_do_not_repeat_inside_a_discipline_while_there_are_free_ones() -> None:
    for disc in {t.discipline for t in content.all_trophies()}:
        free = [t.style for t in content.for_discipline(disc) if t.kind in ("topic", "lab", "skill")]
        first = free[: len(content.FREE_STYLES)]
        assert len(first) == len(set(first)), disc


# ---------------------------------------------------------------------------- gatilhos reais
def test_nothing_before_awakening_and_nothing_without_progress(env: Env) -> None:
    assert env.practice.sync().result() == ()
    env.awaken()
    env.practice.sync().result()
    assert env.unlocked() == set()


def test_topic_trophy_needs_60_minutes_in_that_topic(env: Env) -> None:
    env.awaken()
    key = content.topics_for("linux")[3][0]  # usuários, grupos e permissões
    code = f"linux:topic:{key}"
    env.study("linux", key, 30)
    env.study("linux", None, 120)  # sem tópico: não conta
    env.study("linux", content.topics_for("linux")[0][0], 120)  # outro tópico: não conta
    env.practice.sync().result()
    assert code not in env.unlocked()
    view = next(v for v in env.trophies.overview().result().views if v.trophy.code == code)
    assert view.progress == "30/60 min" and view.unlocked_at is None

    xp_before = env.xp()
    env.study("linux", key, 30)
    notices = env.practice.sync().result()
    assert code in env.unlocked()
    assert any(n.kind == "trophy" for n in notices)
    xp_after_sync = env.xp()
    assert xp_after_sync > xp_before  # só o XP da atividade...
    env.practice.sync().result()
    assert env.xp() == xp_after_sync  # ...troféu não dá XP


def test_activity_without_duration_counts_zero_minutes(env: Env) -> None:
    env.awaken()
    key = content.topics_for("git")[0][0]
    for _ in range(5):
        env.study("git", key, None)
    env.practice.sync().result()
    assert f"git:topic:{key}" not in env.unlocked()


def test_reversed_activity_does_not_count(env: Env) -> None:
    env.awaken()
    key = content.topics_for("sql")[0][0]
    rid = env.study("sql", key, 60)
    env.progression.reverse_activity(rid, "registrado por engano").result()
    env.practice.sync().result()
    assert f"sql:topic:{key}" not in env.unlocked()


def test_invalid_topic_is_rejected(env: Env) -> None:
    env.awaken()
    with pytest.raises(ProgressionError):
        env.study("linux", "topico-inexistente", 60)
    with pytest.raises(ProgressionError):  # tópico de outra disciplina
        env.study("linux", content.topics_for("python")[0][0], 60)
    with pytest.raises(ProgressionError):  # tópico sem disciplina
        env.progression.register_activity(ActivityInput(
            request_id=str(uuid.uuid4()), rule_code="study_module", title="x", occurred_on=TODAY,
            topic=content.topics_for("linux")[0][0])).result()
    assert env.db.execute("SELECT count(*) FROM activity_topic").fetchone()[0] == 0


def test_lab_trophy_after_passing_the_lab(env: Env) -> None:
    env.awaken()
    lab = lab_by_key("web-fundamentos")
    assert lab is not None
    code = f"{lab.discipline}:lab:{lab.key}"
    wrong = LabSubmission(str(uuid.uuid4()), lab.key, answers=tuple("???" for _ in lab.items))
    env.labs.submit(wrong).result()
    env.practice.sync().result()
    assert code not in env.unlocked()
    right = LabSubmission(str(uuid.uuid4()), lab.key, answers=tuple(i.accepted[0] for i in lab.items))
    assert env.labs.submit(right).result().grade.passed
    env.practice.sync().result()
    assert code in env.unlocked()


def test_trophy_unlock_is_append_only(env: Env) -> None:
    env.awaken()
    key = content.topics_for("linux")[0][0]
    env.study("linux", key, 90)
    env.practice.sync().result()
    with pytest.raises(sqlite3.DatabaseError):
        env.db.execute("DELETE FROM trophy_unlock")
    with pytest.raises(sqlite3.DatabaseError):
        env.db.execute("UPDATE trophy_unlock SET code = 'x'")
    with pytest.raises(sqlite3.DatabaseError):
        env.db.execute("DELETE FROM activity_topic")


def test_audit_records_each_trophy(env: Env) -> None:
    env.awaken()
    env.study("linux", content.topics_for("linux")[0][0], 60)
    env.practice.sync().result()
    events = env.db.execute("SELECT payload FROM audit_log WHERE event_type = 'trophy.unlocked'").fetchall()
    assert len(events) == 1 and "linux:topic:" in events[0][0]


# ---------------------------------------------------------------------------- todos os troféus
def _all_done() -> TrophyFacts:
    trophies = content.all_trophies()
    return TrophyFacts(
        topic_minutes={(t.discipline, t.target): 60 for t in trophies if t.kind == "topic"},
        labs_passed=frozenset(t.target for t in trophies if t.kind == "lab"),
        skills_mastered=frozenset(f"{t.discipline}.{t.target}" for t in trophies if t.kind == "skill"),
        levels={t.discipline: 20 for t in trophies},
    )


def test_every_trophy_can_be_unlocked_once_with_one_summary_notice(env: Env, monkeypatch: pytest.MonkeyPatch) -> None:
    env.awaken()
    monkeypatch.setattr(trophy_service, "facts", lambda conn: _all_done())
    xp = env.xp()
    notices = env.practice.sync().result()
    total = len(content.all_trophies())
    assert env.unlocked() == {t.code for t in content.all_trophies()}
    trophy_notices = [n for n in notices if n.kind == "trophy"]
    assert len(trophy_notices) == 1 and trophy_notices[0].title == f"{total} TROFÉUS OBTIDOS"
    assert env.xp() == xp
    assert all(n.kind != "trophy" for n in env.practice.sync().result())  # nada é concedido duas vezes
    ov = env.trophies.overview().result()
    assert ov.unlocked == ov.total == total
    assert sum(b for _, b in ov.by_tier.values()) == total


def test_master_needs_every_other_trophy_of_the_discipline(env: Env, monkeypatch: pytest.MonkeyPatch) -> None:
    env.awaken()
    done = _all_done()
    missing = next(t for t in content.for_discipline("docker") if t.kind == "topic")
    minutes = dict(done.topic_minutes)
    minutes[(missing.discipline, missing.target)] = 59
    monkeypatch.setattr(trophy_service, "facts", lambda conn: TrophyFacts(minutes, done.labs_passed,
                                                                          done.skills_mastered, done.levels))
    env.practice.sync().result()
    got = env.unlocked()
    assert missing.code not in got and "docker:master" not in got
    assert "linux:master" in got


def test_level_trophies_follow_discipline_level() -> None:
    trophies = {t.code: t for t in content.for_discipline("python")}
    facts = TrophyFacts({}, frozenset(), frozenset(), {"python": 9})
    assert trophy_service._progress(trophies["python:level:5"], facts, set())[0]
    ok, text, ratio = trophy_service._progress(trophies["python:level:10"], facts, set())
    assert not ok and text == "nível 9/10" and ratio == pytest.approx(.9)


def test_few_trophies_get_one_notice_each(env: Env) -> None:
    env.awaken()
    for key, _name in content.topics_for("linux")[:2]:
        env.study("linux", key, 60)
    notices = [n for n in env.practice.sync().result() if n.kind == "trophy"]
    assert [n.title for n in notices] == ["TROFÉU OBTIDO", "TROFÉU OBTIDO"]


def test_migration_8_tables_exist(env: Env) -> None:
    names = {r[0] for r in env.db.execute("SELECT name FROM sqlite_master WHERE type IN ('table', 'trigger')")}
    assert {"activity_topic", "trophy_unlock", "trophy_unlock_no_update", "trophy_unlock_no_delete"} <= names


def test_grant_is_safe_inside_one_transaction(env: Env) -> None:
    env.awaken()
    with transaction(env.db):
        assert trophy_service.grant(env.db) == []
