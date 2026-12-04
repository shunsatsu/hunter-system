import sqlite3
import uuid
from collections.abc import Iterator
from datetime import date, timedelta

import pytest

from hunter_system.bootstrap.paths import AppPaths
from hunter_system.content.catalog import AREAS
from hunter_system.persistence import audit
from hunter_system.persistence import progression_repo as repo
from hunter_system.persistence.db import open_connection
from hunter_system.persistence.gateway import DatabaseGateway
from hunter_system.persistence.migrations.runner import migrate
from hunter_system.services.progression_service import (
    ActivityInput,
    AwakeningInput,
    ProgressionError,
    ProgressionService,
)

TODAY = date(2026, 12, 4)


class Clock:
    def __init__(self) -> None:
        self.today = TODAY

    def __call__(self) -> date:
        return self.today


@pytest.fixture
def clock() -> Clock:
    return Clock()


@pytest.fixture
def svc(app_paths: AppPaths, clock: Clock) -> Iterator[ProgressionService]:
    conn = open_connection(app_paths.db)
    migrate(conn)
    conn.close()
    gw = DatabaseGateway(app_paths.db)
    yield ProgressionService(gw, today=clock)
    gw.shutdown()


@pytest.fixture
def db(app_paths: AppPaths, svc: ProgressionService) -> Iterator[sqlite3.Connection]:
    """Conexão de leitura para conferir o banco diretamente."""
    conn = open_connection(app_paths.db)
    yield conn
    conn.close()


def _discipline(svc: ProgressionService, name: str) -> int:
    return next(d.id for d in svc.catalog().result().disciplines if d.name == name)


def _awaken(svc: ProgressionService, **overrides: object) -> None:
    python = _discipline(svc, "Python")
    data = {
        "request_id": str(uuid.uuid4()),
        "name": "Hunter",
        "goals": {"short": "Aprender Python", "medium": "", "long": "Trabalhar com cloud"},
        "interest_area_codes": ("dev", "cloud"),
        "self_assessment": {python: 3},
        "weekly_hours": 10,
        "weekly_days": 5,
    }
    data.update(overrides)
    svc.complete_awakening(AwakeningInput(**data)).result()  # type: ignore[arg-type]


def _activity(svc: ProgressionService, rule: str = "study_module", *, discipline: int | None = None,
              day: date = TODAY, request_id: str | None = None, title: str = "Estudo") -> object:
    return svc.register_activity(
        ActivityInput(
            request_id=request_id or str(uuid.uuid4()),
            rule_code=rule,
            title=title,
            occurred_on=day,
            discipline_id=discipline,
        )
    ).result()


# ----------------------------------------------------------------------- catálogo e migração
def test_catalog_is_seeded(svc: ProgressionService) -> None:
    cat = svc.catalog().result()
    assert len(cat.areas) == 9
    assert len(cat.disciplines) == sum(len(d) for _, _, d in AREAS)
    assert len({d.code for d in cat.disciplines}) == len(cat.disciplines)


def test_rules_match_approved_values(svc: ProgressionService) -> None:
    rules = {r.code: r.xp for r in svc.activity_rules().result()}
    assert rules == {"simple": 25, "study_module": 50, "exercise": 100, "assessment": 150, "project": 250}


# ----------------------------------------------------------------------- Despertar
def test_activity_requires_awakening(svc: ProgressionService) -> None:
    with pytest.raises(ProgressionError, match="Despertar"):
        _activity(svc)


def test_awakening_grants_rank_e_but_no_xp_or_attributes(svc: ProgressionService, db: sqlite3.Connection) -> None:
    assert svc.rank_status().result().current is None
    _awaken(svc)
    ov = svc.overview().result()
    assert ov.awakened and ov.name == "Hunter" and ov.rank == "E"
    assert ov.level.total_xp == 0 and ov.level.level == 1
    assert all(a.points == 0 for a in ov.attributes)
    assert ov.goals == (("short", "Aprender Python"), ("long", "Trabalhar com cloud"))
    # autoavaliação registrada, mas a disciplina continua nível 1 sem XP
    python = next(p for p in svc.disciplines_progress().result() if p.discipline.name == "Python")
    assert python.self_assessment == 3 and python.level.level == 1 and python.level.total_xp == 0
    assert repo.total_xp(db) == 0


def test_redoing_awakening_keeps_history_and_rank(svc: ProgressionService, db: sqlite3.Connection) -> None:
    _awaken(svc)
    _awaken(svc, name="Novo Nome", goals={"short": "Outro objetivo"})
    ov = svc.overview().result()
    assert ov.name == "Novo Nome" and ov.awakening_count == 2 and ov.rank == "E"
    assert ov.goals == (("short", "Outro objetivo"),)
    assert db.execute("SELECT COUNT(*) FROM rank_history").fetchone()[0] == 1


def test_awakening_is_idempotent(svc: ProgressionService) -> None:
    rid = str(uuid.uuid4())
    _awaken(svc, request_id=rid)
    _awaken(svc, request_id=rid)
    assert svc.overview().result().awakening_count == 1


@pytest.mark.parametrize(
    "override",
    [
        {"name": "  "},
        {"goals": {"short": "", "medium": "", "long": ""}},
        {"interest_area_codes": ()},
        {"interest_area_codes": ("inexistente",)},
        {"weekly_days": 8},
    ],
)
def test_awakening_validation(svc: ProgressionService, override: dict) -> None:
    with pytest.raises(ProgressionError):
        _awaken(svc, **override)
    assert not svc.overview().result().awakened


# ----------------------------------------------------------------------- atividades e XP
def test_activity_grants_xp_attributes_and_bonuses(svc: ProgressionService) -> None:
    _awaken(svc)
    python = _discipline(svc, "Python")
    result = _activity(svc, "exercise", discipline=python)
    assert result.xp_awarded == 100 and not result.capped
    # exercício: técnico +2, resolução +2; bônus: dia (+3 disciplina), disciplina nova (+5 adaptabilidade)
    assert result.attribute_gains == {"technical": 2, "problem_solving": 2, "self_discipline": 3, "adaptability": 5}
    assert result.level_before == 1 and result.level_after == 2 and result.leveled_up
    assert result.discipline_level_before == 1 and result.discipline_level_after == 2  # 100 ≥ 50
    ov = svc.overview().result()
    assert ov.level.total_xp == 100 and ov.xp_today == 100


def test_same_request_never_pays_twice(svc: ProgressionService, db: sqlite3.Connection) -> None:
    _awaken(svc)
    rid = str(uuid.uuid4())
    first = _activity(svc, request_id=rid)
    second = _activity(svc, request_id=rid)
    assert not first.duplicate and second.duplicate
    assert repo.total_xp(db) == 50
    assert db.execute("SELECT COUNT(*) FROM activity").fetchone()[0] == 1


def test_bonuses_are_granted_once(svc: ProgressionService) -> None:
    _awaken(svc)
    python = _discipline(svc, "Python")
    _activity(svc, discipline=python)
    second = _activity(svc, discipline=python)
    assert second.attribute_gains == {"knowledge": 2}  # sem bônus repetidos
    next_day = _activity(svc, discipline=python, day=TODAY - timedelta(days=1))
    assert next_day.attribute_gains == {"knowledge": 2, "self_discipline": 3}  # novo dia, mesma disciplina


def test_discipline_xp_counts_in_both(svc: ProgressionService) -> None:
    _awaken(svc)
    sql = _discipline(svc, "SQL")
    _activity(svc, "project", discipline=sql)
    _activity(svc, "simple")
    progress = {p.discipline.name: p for p in svc.disciplines_progress().result()}
    assert progress["SQL"].level.total_xp == 250
    assert svc.overview().result().level.total_xp == 275


def test_daily_cap_limits_and_explains(svc: ProgressionService) -> None:
    _awaken(svc)
    awarded = [_activity(svc, "project").xp_awarded for _ in range(3)]
    assert awarded == [250, 250, 0]
    partial_day = TODAY - timedelta(days=1)
    _activity(svc, "project", day=partial_day)
    _activity(svc, "assessment", day=partial_day)  # 400 usados
    partial = _activity(svc, "assessment", day=partial_day)
    assert partial.xp_awarded == 100 and partial.capped
    zero = _activity(svc, "simple")
    assert zero.xp_awarded == 0 and zero.capped
    assert zero.attribute_gains == {}  # sem XP, sem atributos
    history = svc.history().result()
    assert any(a.capped and a.xp_awarded == 0 for a in history.activities)


def test_daily_cap_can_be_disabled_and_is_audited(svc: ProgressionService, db: sqlite3.Connection) -> None:
    _awaken(svc)
    svc.set_daily_cap(0).result()
    total = sum(_activity(svc, "project").xp_awarded for _ in range(4))
    assert total == 1000
    events = [e.event_type for e in audit.recent_events(db, 100)]
    assert "progression.daily_cap_changed" in events
    with pytest.raises(ProgressionError):
        svc.set_daily_cap(-1).result()


def test_date_limits(svc: ProgressionService) -> None:
    _awaken(svc)
    with pytest.raises(ProgressionError, match="futuro"):
        _activity(svc, day=TODAY + timedelta(days=1))
    with pytest.raises(ProgressionError, match="7 dias"):
        _activity(svc, day=TODAY - timedelta(days=8))
    assert _activity(svc, day=TODAY - timedelta(days=7)).xp_awarded == 50


def test_activity_validation(svc: ProgressionService) -> None:
    _awaken(svc)
    with pytest.raises(ProgressionError):
        _activity(svc, title="   ")
    with pytest.raises(ProgressionError):
        _activity(svc, rule="daily_streak")  # regra de bônus não é tipo de atividade
    with pytest.raises(ProgressionError):
        _activity(svc, discipline=999_999)


# ----------------------------------------------------------------------- estorno
def test_reversal_undoes_everything_but_keeps_history(svc: ProgressionService, db: sqlite3.Connection) -> None:
    _awaken(svc)
    python = _discipline(svc, "Python")
    act = _activity(svc, "exercise", discipline=python)
    result = svc.reverse_activity(act.activity_uuid, "registrei errado").result()
    assert result.xp_removed == 100
    ov = svc.overview().result()
    assert ov.level.total_xp == 0
    assert all(a.points == 0 for a in ov.attributes)  # inclusive os bônus
    assert db.execute("SELECT COUNT(*) FROM xp_ledger").fetchone()[0] == 2  # +100 e -100
    row = repo.activity_by_uuid(db, act.activity_uuid)
    assert row is not None and row.reversed_at and row.reversal_reason == "registrei errado"


def test_reversal_is_idempotent_and_requires_reason(svc: ProgressionService) -> None:
    _awaken(svc)
    act = _activity(svc)
    with pytest.raises(ProgressionError):
        svc.reverse_activity(act.activity_uuid, " ").result()
    svc.reverse_activity(act.activity_uuid, "erro").result()
    again = svc.reverse_activity(act.activity_uuid, "erro").result()
    assert again.already_reversed
    assert svc.overview().result().level.total_xp == 0


def test_bonus_survives_when_another_activity_remains(svc: ProgressionService) -> None:
    _awaken(svc)
    python = _discipline(svc, "Python")
    first = _activity(svc, discipline=python)
    _activity(svc, discipline=python)
    svc.reverse_activity(first.activity_uuid, "duplicado").result()
    points = {a.code: a.points for a in svc.overview().result().attributes}
    assert points["self_discipline"] == 3 and points["adaptability"] == 5 and points["knowledge"] == 2


def test_bonus_is_regranted_after_reversal(svc: ProgressionService) -> None:
    _awaken(svc)
    act = _activity(svc)
    svc.reverse_activity(act.activity_uuid, "erro").result()
    again = _activity(svc)
    assert again.attribute_gains.get("self_discipline") == 3
    points = {a.code: a.points for a in svc.overview().result().attributes}
    assert points["self_discipline"] == 3


def test_reversal_frees_daily_cap(svc: ProgressionService) -> None:
    _awaken(svc)
    a = _activity(svc, "project")
    _activity(svc, "project")
    svc.reverse_activity(a.activity_uuid, "erro").result()
    assert _activity(svc, "project").xp_awarded == 250


# ----------------------------------------------------------------------- integridade
def test_ledgers_are_append_only(svc: ProgressionService, db: sqlite3.Connection) -> None:
    _awaken(svc)
    _activity(svc)
    for table in ("xp_ledger", "attribute_ledger", "rank_history"):
        with pytest.raises(sqlite3.IntegrityError):
            db.execute(f"DELETE FROM {table}")
        with pytest.raises(sqlite3.IntegrityError):
            db.execute(f"UPDATE {table} SET id = id")
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("UPDATE activity SET title = 'outro'")
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("DELETE FROM activity")


def test_level_is_derived_and_curve_change_keeps_history(svc: ProgressionService, db: sqlite3.Connection) -> None:
    _awaken(svc)
    svc.set_daily_cap(0).result()
    for _ in range(5):
        _activity(svc, "project")
    assert svc.overview().result().level.level == 4  # 1250 XP (nível 4 começa em 903)
    # Uma nova versão da curva recalcula o nível sem alterar o histórico.
    db.execute("BEGIN")
    db.execute("UPDATE level_curve SET active = 0 WHERE scope = 'general'")
    db.execute("INSERT INTO level_curve VALUES ('general', 2, 50, 1.0, 1, '2026-12-04T00:00:00+00:00')")
    db.execute("COMMIT")
    ov = svc.overview().result()
    assert ov.level.total_xp == 1250
    assert ov.level.level > 4
    assert repo.total_xp(db) == 1250


def test_audit_chain_stays_valid(svc: ProgressionService, db: sqlite3.Connection) -> None:
    _awaken(svc)
    act = _activity(svc)
    svc.reverse_activity(act.activity_uuid, "erro").result()
    assert audit.verify_chain(db) == []
    types = {e.event_type for e in audit.recent_events(db, 50)}
    assert {"awakening.completed", "rank.achieved", "activity.registered", "activity.reversed"} <= types


# ----------------------------------------------------------------------- disciplinas e rank
def test_custom_discipline(svc: ProgressionService) -> None:
    area = svc.catalog().result().areas[0]
    d = svc.add_discipline(area.id, "Kubernetes").result()
    assert d.is_custom and d.name == "Kubernetes"
    with pytest.raises(ProgressionError, match="Já existe"):
        svc.add_discipline(area.id, "kubernetes").result()
    with pytest.raises(ProgressionError):
        svc.add_discipline(9999, "X").result()


def test_rank_status_after_awakening(svc: ProgressionService) -> None:
    _awaken(svc)
    status = svc.rank_status().result()
    assert status.current == "E" and status.next_rank == "D"
    # Fase 3 (L9): os critérios do Rank D já podem ser cumpridos, mas ainda não foram.
    assert status.evaluation is not None and not status.evaluation.blocked_by_future_phase
    assert not status.evaluation.all_met
