"""Serviço de progressão: o ÚNICO lugar que concede ou estorna XP, atributos e rank.

Regras aprovadas (ADR-0004 + decisões P1–P8 da Fase 2):
- XP vem de atividades registradas, com valores da tabela `reward_rule` (versionada).
- Teto diário de XP manual (padrão 500; 0 = sem teto). A atividade além do teto é
  salva, mas rende só o que cabe no teto; sem XP, ela também não rende atributos.
- O XP de uma atividade com disciplina conta inteiro no geral e na disciplina.
- Bônus de atributo: "dia com atividade" (Disciplina) e "primeira atividade numa
  disciplina" (Adaptabilidade). Bônus são reconciliados: se o estorno remove a
  única atividade que os justificava, eles são estornados também.
- Correção só por estorno: lançamentos negativos; nada é apagado.
- Despertar não dá XP; a autoavaliação não altera nível, XP nem atributos.
- O rank E vem do Despertar; os seguintes, só pelo exame de Reavaliação (Fase 3).
- Repetir uma operação com o mesmo identificador não concede nada de novo.
"""

from __future__ import annotations

import logging
import sqlite3
import uuid
from collections.abc import Callable
from concurrent.futures import Future
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from hunter_system.clock import iso_now
from hunter_system.domain import attributes as attrs
from hunter_system.domain import ranks
from hunter_system.domain.levels import LevelProgress
from hunter_system.errors import HunterError
from hunter_system.persistence import audit
from hunter_system.persistence import progression_repo as repo
from hunter_system.persistence.db import transaction
from hunter_system.persistence.gateway import DatabaseGateway
from hunter_system.services import skill_states

log = logging.getLogger(__name__)

DAILY_CAP_KEY = "daily_manual_xp_cap"
DAILY_CAP_MAX = 10_000
BACKDATE_DAYS = 7
HISTORY_LIMIT = 200
HORIZONS = ("short", "medium", "long")


class ProgressionError(HunterError):
    """Operação de progressão recusada por uma regra (mensagem para o usuário)."""


# ---------------------------------------------------------------------------- entradas
@dataclass(frozen=True)
class AwakeningInput:
    request_id: str
    name: str
    goals: dict[str, str]
    interest_area_codes: tuple[str, ...]
    self_assessment: dict[int, int]
    technologies: str = ""
    courses: str = ""
    projects: str = ""
    weekly_hours: int = 0
    weekly_days: int = 0


@dataclass(frozen=True)
class ActivityInput:
    request_id: str
    rule_code: str
    title: str
    occurred_on: date
    discipline_id: int | None = None
    notes: str = ""
    duration_min: int | None = None
    topic: str | None = None  # chave do tópico do guia (content/trophies.topics_for)


# ---------------------------------------------------------------------------- saídas
@dataclass(frozen=True)
class AttributeView:
    code: str
    name: str
    description: str
    value: int
    points: int
    sources: tuple[str, ...]
    derived: bool


@dataclass(frozen=True)
class CharacterOverview:
    awakened: bool
    name: str | None
    rank: str | None
    level: LevelProgress
    attributes: tuple[AttributeView, ...]
    goals: tuple[tuple[str, str], ...]
    daily_cap: int
    xp_today: int
    today: date
    awakening_count: int
    # v0.8.0 (janela STATUS): ganho de hoje no valor exibido, sequência de dias e foco atual
    gains_today: dict[str, int] = field(default_factory=dict)
    streak: int = 0
    focus: str | None = None


@dataclass(frozen=True)
class AwakeningResult:
    session_uuid: str
    first_time: bool
    rank_granted: str | None
    duplicate: bool = False


@dataclass(frozen=True)
class ActivityResult:
    activity_uuid: str
    duplicate: bool
    rule_name: str
    rule_xp: int
    xp_awarded: int
    capped: bool
    attribute_gains: dict[str, int] = field(default_factory=dict)
    level_before: int = 1
    level_after: int = 1
    discipline_name: str | None = None
    discipline_level_before: int | None = None
    discipline_level_after: int | None = None

    @property
    def leveled_up(self) -> bool:
        return self.level_after > self.level_before

    @property
    def discipline_leveled_up(self) -> bool:
        return (
            self.discipline_level_before is not None
            and self.discipline_level_after is not None
            and self.discipline_level_after > self.discipline_level_before
        )


@dataclass(frozen=True)
class ReversalResult:
    activity_uuid: str
    already_reversed: bool
    xp_removed: int
    attribute_changes: dict[str, int]


@dataclass(frozen=True)
class Catalog:
    areas: tuple[repo.Area, ...]
    disciplines: tuple[repo.Discipline, ...]

    def by_area(self, area_id: int) -> list[repo.Discipline]:
        return [d for d in self.disciplines if d.area_id == area_id]


@dataclass(frozen=True)
class DisciplineProgress:
    discipline: repo.Discipline
    level: LevelProgress
    self_assessment: int | None


@dataclass(frozen=True)
class History:
    activities: tuple[repo.ActivityRow, ...]
    xp_entries: tuple[repo.XpEntry, ...]


@dataclass(frozen=True)
class RankStatus:
    current: str | None
    next_rank: str | None
    evaluation: ranks.RankEvaluation | None


# ---------------------------------------------------------------------------- serviço
def _local_today() -> date:
    return datetime.now().astimezone().date()


class ProgressionService:
    def __init__(self, gateway: DatabaseGateway, today: Callable[[], date] = _local_today) -> None:
        self._gateway = gateway
        self._today = today

    # API (Futures) -------------------------------------------------------
    def overview(self) -> Future[CharacterOverview]:
        return self._gateway.submit(self._overview)

    def catalog(self) -> Future[Catalog]:
        return self._gateway.submit(_catalog)

    def activity_rules(self) -> Future[list[repo.RewardRule]]:
        return self._gateway.submit(lambda c: repo.active_rules(c, kind="activity"))

    def complete_awakening(self, data: AwakeningInput) -> Future[AwakeningResult]:
        return self._gateway.submit(lambda c: _complete_awakening(c, data))

    def register_activity(self, data: ActivityInput) -> Future[ActivityResult]:
        return self._gateway.submit(lambda c: _register_activity(c, data, self._today()))

    def reverse_activity(self, activity_uuid: str, reason: str) -> Future[ReversalResult]:
        return self._gateway.submit(lambda c: _reverse_activity(c, activity_uuid, reason))

    def history(self, limit: int = HISTORY_LIMIT) -> Future[History]:
        return self._gateway.submit(
            lambda c: History(tuple(repo.list_activities(c, limit)), tuple(repo.list_xp_entries(c, limit)))
        )

    def disciplines_progress(self) -> Future[list[DisciplineProgress]]:
        return self._gateway.submit(_disciplines_progress)

    def rank_status(self) -> Future[RankStatus]:
        return self._gateway.submit(_rank_status)

    def add_discipline(self, area_id: int, name: str) -> Future[repo.Discipline]:
        return self._gateway.submit(lambda c: _add_discipline(c, area_id, name))

    def set_daily_cap(self, value: int) -> Future[int]:
        return self._gateway.submit(lambda c: _set_daily_cap(c, value))

    # -------------------------------------------------------------------
    def _overview(self, conn: sqlite3.Connection) -> CharacterOverview:
        character = repo.get_character(conn)
        points = repo.attribute_points(conn)
        values = attrs.attribute_values(points)
        sources = _attribute_sources(repo.active_rules(conn))
        today = self._today()
        return CharacterOverview(
            awakened=character is not None,
            name=character["name"] if character else None,
            rank=repo.current_rank(conn),
            level=repo.active_curve(conn, "general").progress(repo.total_xp(conn)),
            attributes=tuple(
                AttributeView(
                    code=a.code,
                    name=a.name,
                    description=a.description,
                    value=values[a.code],
                    points=points.get(a.code, 0),
                    sources=sources.get(a.code, ()),
                    derived=a.derived,
                )
                for a in attrs.ATTRIBUTES
            ),
            goals=tuple(repo.latest_goals(conn)),
            daily_cap=_daily_cap(conn),
            xp_today=repo.manual_xp_on_day(conn, today.isoformat()),
            today=today,
            awakening_count=repo.session_count(conn),
            gains_today=_gains_today(conn, points, today),
            streak=_streak(conn, today),
            focus=_focus(conn),
        )


def _gains_today(conn: sqlite3.Connection, points: dict[str, int], today: date) -> dict[str, int]:
    """Quanto o valor EXIBIDO de cada atributo subiu hoje (dia local); só ganhos positivos."""
    since = (datetime.combine(today, datetime.min.time()) - timedelta(days=2)).isoformat()
    earned: dict[str, int] = {}
    for attribute, pts, created in conn.execute(
        "SELECT attribute, points, created_at FROM attribute_ledger WHERE created_at >= ?", (since,)
    ):
        try:
            day = datetime.fromisoformat(created).astimezone().date()
        except ValueError:
            continue
        if day == today:
            earned[attribute] = earned.get(attribute, 0) + int(pts)
    if not earned:
        return {}
    before = {code: points.get(code, 0) - earned.get(code, 0) for code in attrs.POINT_ATTRIBUTES}
    now_v, before_v = attrs.attribute_values(points), attrs.attribute_values(before)
    return {code: now_v[code] - before_v[code] for code in now_v if now_v[code] > before_v[code]}


def _streak(conn: sqlite3.Connection, today: date) -> int:
    """Dias seguidos com atividade que rendeu XP, terminando hoje (ou ontem, se hoje ainda não houve)."""
    days = {
        r[0]
        for r in conn.execute(
            "SELECT DISTINCT occurred_on FROM activity WHERE reversed_at IS NULL AND xp_awarded > 0 "
            "AND occurred_on <= ?",
            (today.isoformat(),),
        )
    }
    day = today if today.isoformat() in days else today - timedelta(days=1)
    count = 0
    while day.isoformat() in days:
        count += 1
        day -= timedelta(days=1)
    return count


def _focus(conn: sqlite3.Connection) -> str | None:
    """Disciplina com mais XP acumulado (o "foco" mostrado na janela STATUS)."""
    row = conn.execute(
        "SELECT d.name FROM xp_ledger x JOIN discipline d ON d.id = x.discipline_id "
        "GROUP BY x.discipline_id HAVING SUM(x.amount) > 0 ORDER BY SUM(x.amount) DESC, d.name LIMIT 1"
    ).fetchone()
    return row[0] if row else None


# ---------------------------------------------------------------------------- casos de uso
def _catalog(conn: sqlite3.Connection) -> Catalog:
    return Catalog(tuple(repo.list_areas(conn)), tuple(repo.list_disciplines(conn)))


def _attribute_sources(rules: list[repo.RewardRule]) -> dict[str, tuple[str, ...]]:
    result: dict[str, list[str]] = {}
    for rule in rules:
        for code, pts in rule.attributes.items():
            result.setdefault(code, []).append(f"{rule.name} (+{pts})")
    return {k: tuple(v) for k, v in result.items()}


def _daily_cap(conn: sqlite3.Connection) -> int:
    raw = repo.get_setting(conn, DAILY_CAP_KEY)
    return int(raw) if raw is not None else 0


def _clean(text: str, field_name: str, *, max_len: int, required: bool = True) -> str:
    value = (text or "").strip()
    if required and not value:
        raise ProgressionError(f"Preencha o campo {field_name}.")
    if len(value) > max_len:
        raise ProgressionError(f"O campo {field_name} aceita até {max_len} caracteres.")
    return value


def _complete_awakening(conn: sqlite3.Connection, data: AwakeningInput) -> AwakeningResult:
    name = _clean(data.name, "nome do personagem", max_len=40)
    goals = {h: _clean(t, "objetivo", max_len=300, required=False) for h, t in data.goals.items()}
    if set(goals) - set(HORIZONS):
        raise ProgressionError("Horizonte de objetivo desconhecido.")
    goals = {h: t for h, t in goals.items() if t}
    if not goals:
        raise ProgressionError("Escreva pelo menos um objetivo.")
    if not data.interest_area_codes:
        raise ProgressionError("Escolha pelo menos uma área de interesse.")
    if not 0 <= data.weekly_hours <= 168 or not 0 <= data.weekly_days <= 7:
        raise ProgressionError("Disponibilidade semanal inválida.")
    if any(not 0 <= lvl <= 4 for lvl in data.self_assessment.values()):
        raise ProgressionError("A autoavaliação vai de 0 a 4.")
    texts = {k: _clean(getattr(data, k), k, max_len=2000, required=False) for k in ("technologies", "courses", "projects")}

    with transaction(conn):
        if repo.session_exists(conn, data.request_id):
            return AwakeningResult(data.request_id, first_time=False, rank_granted=None, duplicate=True)

        areas = {a.code: a for a in repo.list_areas(conn)}
        unknown = set(data.interest_area_codes) - set(areas)
        if unknown:
            raise ProgressionError(f"Áreas desconhecidas: {sorted(unknown)}")
        known_disciplines = {d.id for d in repo.list_disciplines(conn)}
        if set(data.self_assessment) - known_disciplines:
            raise ProgressionError("A autoavaliação cita disciplinas inexistentes.")

        now = iso_now()
        first_time = repo.upsert_character(conn, name, now)
        session_id = repo.insert_session(
            conn,
            session_uuid=data.request_id,
            completed_at=now,
            character_name=name,
            weekly_hours=data.weekly_hours,
            weekly_days=data.weekly_days,
            **texts,
        )
        for code in dict.fromkeys(data.interest_area_codes):
            repo.insert_interest(conn, session_id, areas[code].id)
        for discipline_id, level in data.self_assessment.items():
            repo.insert_self_assessment(conn, session_id, discipline_id, level)
        for horizon in HORIZONS:
            if horizon in goals:
                repo.insert_goal(conn, session_id, horizon, goals[horizon])

        audit.append_event(
            conn,
            event_type="awakening.completed",
            origin="user",
            payload={
                "session": data.request_id,
                "first_time": first_time,
                "areas": len(set(data.interest_area_codes)),
                "self_assessed": len(data.self_assessment),
            },
        )

        granted = None
        if repo.current_rank(conn) is None:
            evaluation = ranks.evaluate("E", ranks.RankFacts(awakened=True))
            if evaluation.all_met:
                repo.insert_rank(conn, "E", "awakening", _criteria_snapshot(evaluation))
                audit.append_event(conn, event_type="rank.achieved", origin="system", payload={"rank": "E"})
                granted = "E"

    return AwakeningResult(data.request_id, first_time=first_time, rank_granted=granted)


def _criteria_snapshot(evaluation: ranks.RankEvaluation) -> list[dict[str, object]]:
    return [
        {"key": c.definition.key, "required": c.definition.required, "current": c.current, "met": c.met}
        for c in evaluation.criteria
    ]


def _register_activity(conn: sqlite3.Connection, data: ActivityInput, today: date) -> ActivityResult:
    with transaction(conn):
        return award_activity(conn, data, today, origin="user")


def award_activity(conn: sqlite3.Connection, data: ActivityInput, today: date, *, origin: str) -> ActivityResult:
    """Registra uma atividade e concede XP/atributos. DEVE rodar dentro de uma transação.

    É o único caminho de concessão de XP: o registro manual e as ações de estudo
    (conteúdo estudado, revisão, questionário aprovado) passam por aqui, com o
    mesmo teto diário, os mesmos bônus e o mesmo estorno.
    """
    if not conn.in_transaction:
        raise RuntimeError("award_activity exige uma transação aberta.")
    title = _clean(data.title, "título", max_len=200)
    notes = _clean(data.notes, "observações", max_len=2000, required=False)
    if data.duration_min is not None and not 1 <= data.duration_min <= 1440:
        raise ProgressionError("A duração deve ficar entre 1 e 1440 minutos.")
    if data.occurred_on > today:
        raise ProgressionError("A data da atividade não pode estar no futuro.")
    if data.occurred_on < today - timedelta(days=BACKDATE_DAYS):
        raise ProgressionError(f"Só é possível registrar atividades dos últimos {BACKDATE_DAYS} dias.")
    try:
        uuid.UUID(data.request_id)
    except ValueError as exc:
        raise ProgressionError("Identificador de operação inválido.") from exc

    existing = repo.activity_by_uuid(conn, data.request_id)
    if existing is not None:
        return ActivityResult(
            activity_uuid=existing.uuid,
            duplicate=True,
            rule_name=existing.rule_name,
            rule_xp=existing.rule_xp,
            xp_awarded=existing.xp_awarded,
            capped=existing.capped,
        )
    if repo.get_character(conn) is None:
        raise ProgressionError("Conclua o Despertar antes de registrar atividades.")
    rule = repo.active_rule(conn, data.rule_code)
    if rule is None or rule.kind != "activity":
        raise ProgressionError("Tipo de atividade desconhecido.")
    discipline = None
    if data.discipline_id is not None:
        discipline = repo.get_discipline(conn, data.discipline_id)
        if discipline is None:
            raise ProgressionError("Disciplina inexistente.")
    if data.topic:
        from hunter_system.content.trophies import topics_for  # conteúdo estático, import local

        if discipline is None or data.topic not in {k for k, _ in topics_for(discipline.code)}:
            raise ProgressionError("Tópico inválido para esta disciplina.")

    general_curve = repo.active_curve(conn, "general")
    discipline_curve = repo.active_curve(conn, "discipline")
    level_before = general_curve.progress(repo.total_xp(conn)).level
    disc_before = (
        discipline_curve.progress(repo.discipline_xp(conn, discipline.id)).level if discipline else None
    )

    day = data.occurred_on.isoformat()
    cap = _daily_cap(conn)
    if cap > 0:
        awarded = max(0, min(rule.xp, cap - repo.manual_xp_on_day(conn, day)))
    else:
        awarded = rule.xp
    capped = awarded < rule.xp

    activity_id = repo.insert_activity(
        conn,
        activity_uuid=data.request_id,
        occurred_on=day,
        recorded_at=iso_now(),
        rule=rule,
        discipline_id=discipline.id if discipline else None,
        title=title,
        notes=notes,
        duration_min=data.duration_min,
        xp_awarded=awarded,
        capped=capped,
    )
    if data.topic:
        conn.execute("INSERT INTO activity_topic (activity_id, topic) VALUES (?, ?)", (activity_id, data.topic))

    gains: dict[str, int] = {}
    if awarded > 0:
        reason = f"{rule.name}: {title}" + (" (limitado pelo teto diário)" if capped else "")
        repo.insert_xp(
            conn,
            op_id=f"activity:{data.request_id}:xp",
            amount=awarded,
            discipline_id=discipline.id if discipline else None,
            source_type="activity",
            source_ref=data.request_id,
            rule_code=rule.code,
            rule_version=rule.version,
            reason=reason,
        )
        for attribute, pts in rule.attributes.items():
            repo.insert_attribute(
                conn,
                op_id=f"activity:{data.request_id}:attr:{attribute}",
                attribute=attribute,
                points=pts,
                source_type="activity",
                source_ref=data.request_id,
                rule_code=rule.code,
                rule_version=rule.version,
                reason=f"{rule.name}: {title}",
            )
            gains[attribute] = gains.get(attribute, 0) + pts
    for attribute, delta in _reconcile_bonuses(conn, day=day, discipline=discipline).items():
        gains[attribute] = gains.get(attribute, 0) + delta

    audit.append_event(
        conn,
        event_type="activity.registered",
        origin=origin,
        payload={
            "activity": data.request_id,
            "rule": f"{rule.code}@{rule.version}",
            "xp_awarded": awarded,
            "capped": capped,
            "discipline": discipline.uuid if discipline else None,
        },
    )

    level_after = general_curve.progress(repo.total_xp(conn)).level
    disc_after = (
        discipline_curve.progress(repo.discipline_xp(conn, discipline.id)).level if discipline else None
    )
    if level_after > level_before:
        audit.append_event(
            conn, event_type="level.increased", origin="system", payload={"from": level_before, "to": level_after}
        )

    return ActivityResult(
        activity_uuid=data.request_id,
        duplicate=False,
        rule_name=rule.name,
        rule_xp=rule.xp,
        xp_awarded=awarded,
        capped=capped,
        attribute_gains={k: v for k, v in gains.items() if v},
        level_before=level_before,
        level_after=level_after,
        discipline_name=discipline.name if discipline else None,
        discipline_level_before=disc_before,
        discipline_level_after=disc_after,
    )


def _reconcile_bonuses(
    conn: sqlite3.Connection, *, day: str, discipline: repo.Discipline | None
) -> dict[str, int]:
    changes: dict[str, int] = {}
    reconcile_bonus(
        conn, "daily_streak", day, repo.has_rewarded_activity(conn, day=day), f"Dia com atividade: {day}", changes
    )
    if discipline is not None:
        reconcile_bonus(
            conn,
            "new_discipline",
            discipline.uuid,
            repo.has_rewarded_activity(conn, discipline_id=discipline.id),
            f"Primeira atividade em {discipline.name}",
            changes,
        )
    return changes


def reconcile_bonus(
    conn: sqlite3.Connection, rule_code: str, ref: str, should_have: bool, reason: str, changes: dict[str, int]
) -> None:
    """Garante que o bônus `rule_code` para `ref` exista se e somente se `should_have`."""
    nets = repo.attribute_nets(conn, rule_code, ref)
    seq = repo.attribute_row_count(conn, rule_code, ref) + 1
    has_now = any(v > 0 for v in nets.values())
    if should_have and not has_now:
        rule = repo.active_rule(conn, rule_code)
        if rule is None:
            return
        for attribute, pts in rule.attributes.items():
            repo.insert_attribute(
                conn,
                op_id=f"bonus:{rule_code}:{ref}:{seq}:{attribute}",
                attribute=attribute,
                points=pts,
                source_type=rule_code,
                source_ref=ref,
                rule_code=rule.code,
                rule_version=rule.version,
                reason=reason,
            )
            changes[attribute] = changes.get(attribute, 0) + pts
    elif not should_have and has_now:
        for attribute, net in nets.items():
            if net:
                repo.insert_attribute(
                    conn,
                    op_id=f"bonus:{rule_code}:{ref}:{seq}:{attribute}",
                    attribute=attribute,
                    points=-net,
                    source_type=rule_code,
                    source_ref=ref,
                    rule_code=None,
                    rule_version=None,
                    reason=f"Estorno de bônus — {reason}",
                )
                changes[attribute] = changes.get(attribute, 0) - net


def _reverse_activity(conn: sqlite3.Connection, activity_uuid: str, reason: str) -> ReversalResult:
    why = _clean(reason, "motivo do estorno", max_len=200)
    with transaction(conn):
        act = repo.activity_by_uuid(conn, activity_uuid)
        if act is None:
            raise ProgressionError("Atividade não encontrada.")
        if act.reversed_at is not None:
            return ReversalResult(activity_uuid, already_reversed=True, xp_removed=0, attribute_changes={})

        repo.mark_reversed(conn, act.id, iso_now(), why)
        if act.xp_awarded > 0:
            repo.insert_xp(
                conn,
                op_id=f"activity:{act.uuid}:reversal",
                amount=-act.xp_awarded,
                discipline_id=act.discipline_id,
                source_type="activity_reversal",
                source_ref=act.uuid,
                rule_code=act.rule_code,
                rule_version=act.rule_version,
                reason=f"Estorno: {act.title} — {why}",
            )
        changes: dict[str, int] = {}
        for attribute, net in repo.attribute_nets(conn, "activity", act.uuid).items():
            if net:
                repo.insert_attribute(
                    conn,
                    op_id=f"activity:{act.uuid}:reversal:attr:{attribute}",
                    attribute=attribute,
                    points=-net,
                    source_type="activity",
                    source_ref=act.uuid,
                    rule_code=act.rule_code,
                    rule_version=act.rule_version,
                    reason=f"Estorno: {act.title} — {why}",
                )
                changes[attribute] = changes.get(attribute, 0) - net
        discipline = repo.get_discipline(conn, act.discipline_id) if act.discipline_id else None
        for attribute, delta in _reconcile_bonuses(conn, day=act.occurred_on, discipline=discipline).items():
            changes[attribute] = changes.get(attribute, 0) + delta

        audit.append_event(
            conn,
            event_type="activity.reversed",
            origin="user",
            payload={"activity": act.uuid, "xp_removed": act.xp_awarded, "reason": why},
        )
    return ReversalResult(
        activity_uuid, already_reversed=False, xp_removed=act.xp_awarded, attribute_changes={k: v for k, v in changes.items() if v}
    )


def _disciplines_progress(conn: sqlite3.Connection) -> list[DisciplineProgress]:
    curve = repo.active_curve(conn, "discipline")
    xp = repo.xp_by_discipline(conn)
    assessed = repo.latest_self_assessment(conn)
    items = [
        DisciplineProgress(d, curve.progress(xp.get(d.id, 0)), assessed.get(d.id))
        for d in repo.list_disciplines(conn)
    ]
    return items


def _rank_status(conn: sqlite3.Connection) -> RankStatus:
    current = repo.current_rank(conn)
    target = ranks.next_rank(current)
    evaluation = ranks.evaluate(target, skill_states.rank_facts(conn)) if target else None
    return RankStatus(current=current, next_rank=target, evaluation=evaluation)


def _add_discipline(conn: sqlite3.Connection, area_id: int, name: str) -> repo.Discipline:
    clean = _clean(name, "nome da disciplina", max_len=60)
    with transaction(conn):
        if area_id not in {a.id for a in repo.list_areas(conn)}:
            raise ProgressionError("Área inexistente.")
        if repo.discipline_name_taken(conn, area_id, clean):
            raise ProgressionError("Já existe uma disciplina com esse nome nessa área.")
        new_id = repo.insert_discipline(conn, area_id, clean)
        discipline = repo.get_discipline(conn, new_id)
        assert discipline is not None
        audit.append_event(
            conn, event_type="catalog.discipline_added", origin="user", payload={"discipline": discipline.uuid, "name": clean}
        )
    return discipline


def _set_daily_cap(conn: sqlite3.Connection, value: int) -> int:
    if type(value) is not int or not 0 <= value <= DAILY_CAP_MAX:
        raise ProgressionError(f"O teto diário deve ficar entre 0 (sem teto) e {DAILY_CAP_MAX}.")
    with transaction(conn):
        before = _daily_cap(conn)
        if before != value:
            repo.set_setting(conn, DAILY_CAP_KEY, str(value))
            audit.append_event(
                conn, event_type="progression.daily_cap_changed", origin="user", payload={"from": before, "to": value}
            )
    return value
