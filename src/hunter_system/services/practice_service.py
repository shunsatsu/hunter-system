"""Serviço de prática e gamificação (Fase 4, decisões M1–M10 em docs/practice.md).

- Missões com ciclo de vida validado (domain/missions.py); conclusão idempotente: o XP usa
  um ID determinístico e passa por `award_activity` (mesmo teto diário e estorno).
- Diárias: geradas por dia (instâncias novas, nunca sobrescritas); expiram sem punição.
- Especiais e ocultas: descobertas quando critérios verificáveis são cumpridos; o motivo
  fica registrado. Ocultas podem ser desativadas.
- Dungeons e Boss Challenges: relatório obrigatório; Boss exige rubrica (autoavaliação).
  Conclusão registra evidências (laboratório/projeto) nas habilidades ligadas.
- Projetos e cursos: cadastro não prova domínio; só a conclusão gera XP/evidência.
- Conquistas, títulos e itens: concedidos uma vez quando os critérios são cumpridos.
- Eventos: locais, por semana; não punem ausência.
"""

from __future__ import annotations

import hashlib
import json
import mimetypes
import shutil
import sqlite3
import uuid
from collections.abc import Callable
from concurrent.futures import Future
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path

from hunter_system.bootstrap.paths import AppPaths
from hunter_system.clock import iso_now
from hunter_system.content import practice_seed as seed
from hunter_system.domain import missions as rules
from hunter_system.domain.ranks import RANKS
from hunter_system.domain.skills import SkillState
from hunter_system.persistence import audit
from hunter_system.persistence import learning_repo as lrepo
from hunter_system.persistence import practice_repo as prepo
from hunter_system.persistence import progression_repo as repo
from hunter_system.persistence.db import transaction
from hunter_system.persistence.gateway import DatabaseGateway
from hunter_system.services import skill_states, trophy_service
from hunter_system.services.learning_service import stable_id
from hunter_system.services.progression_service import (
    ActivityInput,
    ActivityResult,
    ProgressionError,
    _clean,
    _local_today,
    award_activity,
)
from hunter_system.services.skill_states import SkillChange

MAX_ATTACHMENT_BYTES = 50 * 1024 * 1024
MAX_ATTACHMENTS_PER_OP = 10
DAILY_COUNT_MAX = 5
ITEMS = {i.code: i for i in seed.ITEMS}
ACHIEVEMENTS = {a.code: a for a in seed.ACHIEVEMENTS}
TITLES = {t.code: t for t in seed.TITLES}
EVENTS = {e.code: e for e in seed.EVENTS}
API_CODES = frozenset({"main.rest_api", "dungeon.python_api", "boss.full_app", "boss.data_api"})


# ---------------------------------------------------------------------------- entradas
@dataclass(frozen=True)
class CompletionInput:
    mission_uuid: str
    report: str = ""
    link: str = ""
    attachments: tuple[Path, ...] = ()
    rubric: dict[str, int] | None = None


@dataclass(frozen=True)
class MissionInput:
    request_id: str
    kind: str
    title: str
    description: str
    steps: tuple[str, ...]
    discipline_id: int | None = None
    difficulty: int = 2


@dataclass(frozen=True)
class ProjectInput:
    name: str
    description: str = ""
    technologies: str = ""
    objectives: str = ""
    competencies: str = ""
    repository: str = ""
    documentation: str = ""
    skill_ids: tuple[int, ...] = ()
    steps: tuple[str, ...] = ()
    project_uuid: str | None = None  # None = novo


@dataclass(frozen=True)
class CourseInput:
    name: str
    kind: str
    state: str
    institution: str = ""
    platform: str = ""
    discipline_id: int | None = None
    started_on: date | None = None
    finished_on: date | None = None
    hours: int | None = None
    link: str = ""
    description: str = ""
    skill_ids: tuple[int, ...] = ()
    course_uuid: str | None = None


@dataclass(frozen=True)
class PracticeSettings:
    daily_count: int
    hidden_enabled: bool
    events_frequency: str  # weekly | biweekly | off


# ---------------------------------------------------------------------------- saídas
@dataclass(frozen=True)
class Notice:
    """Algo que o Sistema deve anunciar (descoberta, conquista, título, item, evento)."""

    kind: str
    title: str
    lines: tuple[str, ...]


@dataclass(frozen=True)
class MissionView:
    key: str  # uuid da instância ou "tpl:<id>"
    template: prepo.TemplateRow
    mission: prepo.MissionRow | None
    state: str  # locked | available | accepted | ... (estado da instância)
    criteria: tuple[str, ...]
    reward_xp: int
    reward_items: tuple[str, ...]

    @property
    def can_accept(self) -> bool:
        return self.state == "available"

    @property
    def can_complete(self) -> bool:
        return self.state in ("accepted", "in_progress")

    @property
    def can_cancel(self) -> bool:
        return self.mission is not None and self.state in rules.OPEN_STATES

    @property
    def can_archive(self) -> bool:
        return self.mission is not None and self.state in rules.FINAL_STATES


@dataclass(frozen=True)
class MissionDetail:
    view: MissionView
    events: tuple[prepo.MissionEventRow, ...]
    attachments: tuple[prepo.AttachmentRow, ...]
    skill_names: tuple[str, ...]


@dataclass(frozen=True)
class PracticeResult:
    activity: ActivityResult | None = None
    skill_changes: tuple[SkillChange, ...] = ()
    attribute_changes: dict[str, int] = field(default_factory=dict)
    notices: tuple[Notice, ...] = ()
    evidence_skills: tuple[str, ...] = ()
    skipped_skills: tuple[str, ...] = ()
    passed: bool = True
    rubric: rules.RubricResult | None = None
    duplicate: bool = False


@dataclass(frozen=True)
class ProjectView:
    project: prepo.ProjectRow
    steps: tuple[prepo.ProjectStepRow, ...]
    skills: tuple[lrepo.SkillRow, ...]
    attachments: tuple[prepo.AttachmentRow, ...]


@dataclass(frozen=True)
class CourseView:
    course: prepo.CourseRow
    skills: tuple[lrepo.SkillRow, ...]
    attachments: tuple[prepo.AttachmentRow, ...]


@dataclass(frozen=True)
class CollectionEntry:
    code: str
    name: str
    description: str
    category: str
    unlocked_at: str | None
    criteria: tuple[str, ...]
    extra: str = ""  # efeito (título) / raridade (item)
    equipped: bool = False


@dataclass(frozen=True)
class Collection:
    achievements: tuple[CollectionEntry, ...]
    titles: tuple[CollectionEntry, ...]
    items: tuple[CollectionEntry, ...]
    loadout: dict[str, str | None]


@dataclass(frozen=True)
class EventView:
    event: prepo.EventRow
    template: seed.EventT
    objectives: tuple[str, ...]
    complete_ready: bool
    reward_xp: int


@dataclass(frozen=True)
class EventsOverview:
    current: EventView | None
    history: tuple[EventView, ...]
    frequency: str


@dataclass(frozen=True)
class Profile:
    """O que a tela de personagem mostra da Fase 4."""

    title: str | None
    frame_color: str | None
    badge: str | None
    theme_color: str | None


# ---------------------------------------------------------------------------- serviço
class PracticeService:
    def __init__(self, gateway: DatabaseGateway, paths: AppPaths, today: Callable[[], date] = _local_today) -> None:
        self._gateway = gateway
        self._paths = paths
        self._today = today

    def today(self) -> date:
        return self._today()

    def sync(self) -> Future[tuple[Notice, ...]]:
        """Gera diárias, expira o que venceu, descobre missões, abre eventos e concede coleção."""
        return self._gateway.submit(lambda c: _sync(c, self._today()))

    # missões
    def missions(self, group: str) -> Future[list[MissionView]]:
        return self._gateway.submit(lambda c: _mission_views(c, group, self._today()))

    def mission_detail(self, key: str) -> Future[MissionDetail]:
        return self._gateway.submit(lambda c: _mission_detail(c, key, self._today()))

    def accept(self, key: str) -> Future[str]:
        return self._gateway.submit(lambda c: _accept(c, key, self._today()))

    def mark_step(self, mission_uuid: str, step_no: int) -> Future[bool]:
        return self._gateway.submit(lambda c: _mark_step(c, mission_uuid, step_no))

    def complete(self, data: CompletionInput) -> Future[PracticeResult]:
        return self._gateway.submit(lambda c: _complete(c, self._paths, data, self._today()))

    def cancel(self, mission_uuid: str, reason: str) -> Future[bool]:
        return self._gateway.submit(lambda c: _close(c, mission_uuid, "cancelled", reason))

    def archive(self, mission_uuid: str) -> Future[bool]:
        return self._gateway.submit(lambda c: _close(c, mission_uuid, "archived", "Arquivada pelo usuário"))

    def add_mission(self, data: MissionInput) -> Future[str]:
        return self._gateway.submit(lambda c: _add_mission(c, data, self._today()))

    # projetos
    def projects(self) -> Future[list[ProjectView]]:
        return self._gateway.submit(_project_views)

    def save_project(self, data: ProjectInput) -> Future[str]:
        return self._gateway.submit(lambda c: _save_project(c, data))

    def toggle_project_step(self, project_uuid: str, step_id: int, done: bool) -> Future[bool]:
        return self._gateway.submit(lambda c: _toggle_step(c, project_uuid, step_id, done))

    def set_project_state(self, project_uuid: str, state: str) -> Future[bool]:
        return self._gateway.submit(lambda c: _project_state(c, project_uuid, state, self._today()))

    def complete_project(self, project_uuid: str, summary: str, attachments: tuple[Path, ...] = ()) -> Future[PracticeResult]:
        return self._gateway.submit(lambda c: _complete_project(c, self._paths, project_uuid, summary, attachments, self._today()))

    def attach(self, owner_type: str, owner_uuid: str, files: tuple[Path, ...]) -> Future[int]:
        return self._gateway.submit(lambda c: _attach_only(c, self._paths, owner_type, owner_uuid, files))

    def attachment_path(self, att: prepo.AttachmentRow) -> Path:
        return self._paths.attachments / att.rel_path

    # cursos
    def courses(self) -> Future[list[CourseView]]:
        return self._gateway.submit(_course_views)

    def save_course(self, data: CourseInput) -> Future[PracticeResult]:
        return self._gateway.submit(lambda c: _save_course(c, data, self._today()))

    # coleção
    def collection(self) -> Future[Collection]:
        return self._gateway.submit(lambda c: _collection(c, self._today()))

    def equip(self, slot: str, code: str | None) -> Future[bool]:
        return self._gateway.submit(lambda c: _equip(c, slot, code))

    def profile(self) -> Future[Profile]:
        return self._gateway.submit(_profile)

    # eventos
    def events(self) -> Future[EventsOverview]:
        return self._gateway.submit(lambda c: _events(c, self._today()))

    def complete_event(self, event_uuid: str) -> Future[PracticeResult]:
        return self._gateway.submit(lambda c: _complete_event(c, event_uuid, self._today()))

    # configurações
    def settings(self) -> Future[PracticeSettings]:
        return self._gateway.submit(_settings)

    def save_settings(self, value: PracticeSettings) -> Future[PracticeSettings]:
        return self._gateway.submit(lambda c: _save_settings(c, value))


# ---------------------------------------------------------------------------- fatos
def _states_by_code(conn: sqlite3.Connection) -> tuple[dict[int, SkillState], dict[int, lrepo.SkillRow]]:
    skills = {s.id: s for s in lrepo.list_skills(conn)}
    return skill_states.compute_states(conn), skills


def global_facts(conn: sqlite3.Connection, today: date) -> dict[str, int]:
    facts: dict[str, int] = {}
    facts["awakened"] = int(repo.get_character(conn) is not None)
    rank = repo.current_rank(conn)
    facts["rank_level"] = RANKS.index(rank) + 1 if rank else 0
    by_kind, codes = prepo.completed_counts(conn)
    facts["missions_completed"] = sum(by_kind.values())
    for kind in rules.KINDS:
        facts[f"missions:{kind}"] = by_kind[kind]
    facts["dungeons"] = by_kind["dungeon"]
    facts["bosses"] = by_kind["boss"]
    facts["api_built"] = len(codes & API_CODES)
    facts["projects_completed"] = prepo.project_counts(conn)
    facts["courses_completed"], facts["certs_official"], facts["certs_any"] = prepo.course_counts(conn)
    facts["quizzes_passed"] = len(prepo.attempt_days(conn, "quiz", passed_only=True))
    facts["reviews"] = len(prepo.attempt_days(conn, "review", passed_only=False))
    states, skills = _states_by_code(conn)
    for sid, st in states.items():
        disc = skills[sid].code.split(".")[0] if "." in skills[sid].code else f"d{skills[sid].discipline_id}"
        if st >= SkillState.UNLOCKED:
            facts["skills_unlocked"] = facts.get("skills_unlocked", 0) + 1
            facts[f"unlocked:{disc}"] = facts.get(f"unlocked:{disc}", 0) + 1
        if st == SkillState.MASTERED:
            facts["skills_mastered"] = facts.get("skills_mastered", 0) + 1
            facts[f"mastered:{disc}"] = facts.get(f"mastered:{disc}", 0) + 1
    facts["tracks_completed"] = prepo.tracks_completed(conn)
    facts["events_completed"] = prepo.events_completed(conn)
    acts = prepo.activity_rows(conn)
    facts["activities"] = len(acts)
    facts["study_days"] = len({a[0] for a in acts})
    facts["areas_active"] = len({a[2] for a in acts if a[2] is not None})
    facts["disciplines_active"] = len({a[1] for a in acts if a[1]})
    for _, disc, _ in acts:
        if disc:
            facts[f"activities:{disc}"] = facts.get(f"activities:{disc}", 0) + 1
    evidences = prepo.evidence_rows(conn)
    facts["evidences"] = len(evidences)
    facts["labs"] = sum(1 for _, kind in evidences if kind in ("lab", "project"))
    facts["contents_studied"] = len(prepo.studied_days(conn))
    for u in prepo.unlocked(conn, "title_unlock"):
        facts[f"title:{u.code}"] = 1
    return facts


def period_facts(conn: sqlite3.Connection, start: date, end: date) -> dict[str, int]:
    """Fatos contados só dentro de [start, end] (datas locais)."""

    def inside(day: date | str) -> bool:
        d = date.fromisoformat(day) if isinstance(day, str) else day
        return start <= d <= end

    facts: dict[str, int] = {}
    acts = [a for a in prepo.activity_rows(conn) if inside(a[0])]
    facts["activities"] = len(acts)
    facts["disciplines_active"] = len({a[1] for a in acts if a[1]})
    for _, disc, _ in acts:
        if disc:
            facts[f"activities:{disc}"] = facts.get(f"activities:{disc}", 0) + 1
    facts["quizzes_passed"] = sum(1 for d in prepo.attempt_days(conn, "quiz", passed_only=True) if inside(d))
    facts["reviews"] = sum(1 for d in prepo.attempt_days(conn, "review", passed_only=False) if inside(d))
    facts["contents_studied"] = sum(1 for d in prepo.studied_days(conn) if inside(d))
    facts["evidences"] = sum(1 for d, _ in prepo.evidence_rows(conn) if inside(d))
    facts["missions_completed"] = sum(
        1 for at in prepo.completed_missions_between(conn) if inside(prepo.local_day(at))
    )
    return facts


def _names(conn: sqlite3.Connection) -> dict[str, str]:
    """Códigos de disciplina e títulos → nomes legíveis, para explicar critérios."""
    names = {d.code: d.name for d in repo.list_disciplines(conn) if getattr(d, "code", None)}
    names.update({code: t.name for code, t in TITLES.items()})
    return names


# ---------------------------------------------------------------------------- utilidades
def _require_awakened(conn: sqlite3.Connection) -> None:
    if repo.get_character(conn) is None:
        raise ProgressionError("Conclua o Despertar antes de usar missões, projetos e eventos.")


def _setting(conn: sqlite3.Connection, key: str, default: str) -> str:
    value = repo.get_setting(conn, key)
    return value if value is not None else default


def _settings(conn: sqlite3.Connection) -> PracticeSettings:
    count = _setting(conn, "practice.daily_count", "3")
    return PracticeSettings(
        daily_count=int(count) if count.isdigit() else 3,
        hidden_enabled=_setting(conn, "practice.hidden_enabled", "1") == "1",
        events_frequency=_setting(conn, "practice.events_frequency", "weekly"),
    )


def _save_settings(conn: sqlite3.Connection, value: PracticeSettings) -> PracticeSettings:
    if not 0 <= value.daily_count <= DAILY_COUNT_MAX:
        raise ProgressionError(f"O número de missões diárias deve ficar entre 0 e {DAILY_COUNT_MAX}.")
    if value.events_frequency not in ("weekly", "biweekly", "off"):
        raise ProgressionError("Frequência de eventos inválida.")
    with transaction(conn):
        before = _settings(conn)
        repo.set_setting(conn, "practice.daily_count", str(value.daily_count))
        repo.set_setting(conn, "practice.hidden_enabled", "1" if value.hidden_enabled else "0")
        repo.set_setting(conn, "practice.events_frequency", value.events_frequency)
        if before != value:
            audit.append_event(
                conn, event_type="practice.settings_changed", origin="user",
                payload={"from": before.__dict__, "to": value.__dict__},
            )
    return value


def _rule_xp(conn: sqlite3.Connection, code: str) -> int:
    rule = repo.active_rule(conn, code)
    return rule.xp if rule else 0


def _grant_item(conn: sqlite3.Connection, code: str, source: str, notices: list[Notice]) -> None:
    item = ITEMS.get(code)
    if item is None:
        return
    if prepo.insert_item(conn, code, iso_now(), source):
        audit.append_event(conn, event_type="inventory.item_obtained", origin="system", payload={"item": code, "source": source})
        notices.append(Notice("item", "ITEM OBTIDO", (item.name, f"Origem: {source}")))


def _store_files(conn: sqlite3.Connection, paths: AppPaths, owner_type: str, owner_uuid: str,
                 files: tuple[Path, ...]) -> int:
    """Copia arquivos para data/attachments/<aa>/<sha256><ext> (ADR-0005). Original intocado."""
    if len(files) > MAX_ATTACHMENTS_PER_OP:
        raise ProgressionError(f"Envie no máximo {MAX_ATTACHMENTS_PER_OP} anexos por vez.")
    linked = 0
    for src in files:
        src = Path(src)
        if not src.is_file():
            raise ProgressionError(f"Arquivo não encontrado: {src.name}")
        size = src.stat().st_size
        if size > MAX_ATTACHMENT_BYTES:
            raise ProgressionError(f"{src.name} passa do limite de {MAX_ATTACHMENT_BYTES // (1024 * 1024)} MB.")
        h = hashlib.sha256()
        with src.open("rb") as fh:
            for chunk in iter(lambda: fh.read(1 << 20), b""):
                h.update(chunk)
        sha = h.hexdigest()
        existing = prepo.attachment_by_sha(conn, sha)
        if existing is None:
            ext = src.suffix.lower()[:10] if src.suffix and src.suffix[1:].isalnum() else ""
            rel = f"{sha[:2]}/{sha}{ext}"
            dest = paths.attachments / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            if not dest.exists():
                tmp = dest.with_suffix(dest.suffix + ".part")
                shutil.copyfile(src, tmp)
                tmp.replace(dest)
            mime = mimetypes.guess_type(src.name)[0] or "application/octet-stream"
            att_id = prepo.insert_attachment(conn, sha=sha, name=src.name[:255], mime=mime, size=size, rel_path=rel, at=iso_now())
        else:
            att_id = existing.id
        if prepo.link_attachment(conn, att_id, owner_type, owner_uuid, iso_now()):
            linked += 1
    if linked:
        audit.append_event(conn, event_type="attachment.added", origin="user",
                           payload={"owner": owner_type, "ref": owner_uuid, "count": linked})
    return linked


def _attach_only(conn: sqlite3.Connection, paths: AppPaths, owner_type: str, owner_uuid: str, files: tuple[Path, ...]) -> int:
    if owner_type == "mission":
        exists = prepo.mission_by_uuid(conn, owner_uuid) is not None
    elif owner_type == "project":
        exists = prepo.project_by_uuid(conn, owner_uuid) is not None
    elif owner_type == "course":
        exists = prepo.course_by_uuid(conn, owner_uuid) is not None
    else:
        raise ProgressionError("Tipo de anexo inválido.")
    if not exists:
        raise ProgressionError("Registro não encontrado para anexar.")
    with transaction(conn):
        return _store_files(conn, paths, owner_type, owner_uuid, files)


def _clean_link(link: str) -> str:
    value = (link or "").strip()
    if value and (len(value) > 500 or not value.startswith(("http://", "https://"))):
        raise ProgressionError("O link deve começar com http:// ou https:// e ter até 500 caracteres.")
    return value


def _add_evidence(conn: sqlite3.Connection, skill_codes: tuple[str, ...] | list[int], kind: str, description: str,
                  link: str, ref: str, today: date) -> tuple[list[str], list[str]]:
    """Registra evidência nas habilidades (pulando as bloqueadas). Devolve (registradas, puladas)."""
    states, skills = _states_by_code(conn)
    by_code = {s.code: s for s in skills.values()}
    targets = [by_code[c] for c in skill_codes if isinstance(c, str) and c in by_code]
    targets += [skills[i] for i in skill_codes if isinstance(i, int) and i in skills]
    level = 3 if kind in ("lab", "project") else 2
    done: list[str] = []
    skipped: list[str] = []
    for s in targets:
        if states[s.id] == SkillState.LOCKED:
            skipped.append(s.name)
            continue
        if lrepo.insert_evidence(
            conn, evidence_uuid=stable_id("practice-evidence", ref, s.uuid), skill_id=s.id, kind=kind, level=level,
            source="user", source_ref=ref, description=description[:2000] or ref, link=link,
            occurred_on=today.isoformat(), recorded_at=iso_now(),
        ):
            audit.append_event(conn, event_type="evidence.registered", origin="user",
                               payload={"skill": s.id, "kind": kind, "ref": ref})
            done.append(s.name)
    return done, skipped


def _skill_wrapup(conn: sqlite3.Connection, before: dict[int, SkillState]) -> tuple[list[SkillChange], dict[str, int]]:
    changes, attributes = skill_states.reconcile_skill_bonuses(conn, before)
    for ch in changes:
        audit.append_event(conn, event_type="skill.state_changed", origin="user",
                           payload={"skill": ch.skill_id, "from": ch.before.code, "to": ch.after.code})
    return changes, attributes


# ---------------------------------------------------------------------------- sincronização
def _sync(conn: sqlite3.Connection, today: date) -> tuple[Notice, ...]:
    if repo.get_character(conn) is None:
        return ()
    with transaction(conn):
        notices: list[Notice] = []
        settings = _settings(conn)
        now = iso_now()
        templates = prepo.list_templates(conn)

        # 1. Diárias de ciclos anteriores expiram (sem punição); as de hoje são geradas.
        for m in prepo.list_missions(conn, kinds=("daily",), states=tuple(rules.OPEN_STATES)):
            if m.cycle < today.isoformat():
                prepo.set_mission_state(conn, m, "expired", now, "Fim do dia: a missão diária expirou sem penalidade.")
        daily = [t for t in templates if t.kind == "daily"]
        existing_today = {m.template.id for m in prepo.list_missions(conn, kinds=("daily",)) if m.cycle == today.isoformat()}
        wanted = rules.pick_daily([t.code for t in daily], today, settings.daily_count)
        for t in daily:
            if t.code in wanted and t.id not in existing_today and len(existing_today) < settings.daily_count:
                if prepo.insert_mission(conn, mission_uuid=str(uuid.uuid4()), template_id=t.id, cycle=today.isoformat(),
                                        state="accepted", at=now, discovered_reason=None):
                    existing_today.add(t.id)

        # 2. Especiais e ocultas: descoberta por critérios verificáveis.
        facts = global_facts(conn, today)
        names = _names(conn)
        for t in templates:
            if t.kind not in ("special", "hidden") or not t.unlock:
                continue
            if t.kind == "hidden" and not settings.hidden_enabled:
                continue
            if prepo.mission_for(conn, t.id, "") is not None or not rules.criteria_met(t.unlock, facts):
                continue
            reason = "Critérios cumpridos: " + "; ".join(rules.describe(t.unlock, facts, names))
            prepo.insert_mission(conn, mission_uuid=str(uuid.uuid4()), template_id=t.id, cycle="", state="available",
                                 at=now, discovered_reason=reason)
            event = "mission.hidden_discovered" if t.kind == "hidden" else "mission.unlocked"
            audit.append_event(conn, event_type=event, origin="system", payload={"template": t.code})
            head = "MISSÃO OCULTA DESCOBERTA" if t.kind == "hidden" else "MISSÃO DESBLOQUEADA"
            notices.append(Notice(t.kind, head, (t.title, reason)))

        # 3. Eventos: expira os vencidos e abre o da janela atual.
        for ev in prepo.list_events(conn, limit=20):
            if ev.state == "active" and date.fromisoformat(ev.ends_on) < today:
                prepo.close_event(conn, ev.id, "expired", None, None)
                audit.append_event(conn, event_type="event.expired", origin="system", payload={"event": ev.code})
        window = rules.event_window(today, settings.events_frequency)
        if window is not None:
            code = rules.pick_event(list(EVENTS), window[0])
            if code and prepo.insert_event(conn, event_uuid=str(uuid.uuid4()), code=code,
                                           starts_on=window[0].isoformat(), ends_on=window[1].isoformat()):
                audit.append_event(conn, event_type="event.started", origin="system", payload={"event": code})
                notices.append(Notice("event", "EVENTO ESPECIAL DISPONÍVEL",
                                      (EVENTS[code].name, EVENTS[code].description)))

        # 4. Coleção.
        notices += _grant_collection(conn, global_facts(conn, today))

        # 5. Troféus por disciplina (não dão XP).
        notices += [Notice("trophy", head, lines) for head, lines in trophy_service.grant(conn)]
    return tuple(notices)


def _grant_collection(conn: sqlite3.Connection, facts: dict[str, int]) -> list[Notice]:
    notices: list[Notice] = []
    now = iso_now()
    snapshot = {k: v for k, v in facts.items() if v}
    for a in seed.ACHIEVEMENTS:
        crit = [{"fact": f, "min": n} for f, n in a.criteria]
        if rules.criteria_met(crit, facts) and prepo.insert_unlock(conn, "achievement_unlock", a.code, now, snapshot):
            audit.append_event(conn, event_type="achievement.unlocked", origin="system", payload={"achievement": a.code})
            notices.append(Notice("achievement", "CONQUISTA DESBLOQUEADA", (a.name, a.description)))
            if a.item:
                _grant_item(conn, a.item, f"Conquista: {a.name}", notices)
    for t in seed.TITLES:
        crit = [{"fact": f, "min": n} for f, n in t.criteria]
        if rules.criteria_met(crit, facts) and prepo.insert_unlock(conn, "title_unlock", t.code, now, snapshot):
            audit.append_event(conn, event_type="title.unlocked", origin="system", payload={"title": t.code})
            notices.append(Notice("title", "NOVO TÍTULO OBTIDO", (t.name, t.description, f"Efeito: {t.effect}")))
            if t.item:
                _grant_item(conn, t.item, f"Título: {t.name}", notices)
    # Títulos podem liberar missões especiais (ex.: Arquiteto): a próxima sincronização as descobre.
    return notices


# ---------------------------------------------------------------------------- missões
GROUPS: dict[str, tuple[str, ...]] = {
    "missions": ("daily", "main", "side", "special", "hidden"),
    "dungeons": ("dungeon", "boss"),
}


def _view(conn: sqlite3.Connection, t: prepo.TemplateRow, m: prepo.MissionRow | None, facts: dict[str, int],
          names: dict[str, str]) -> MissionView:
    if m is not None:
        state = m.state
        criteria = tuple(rules.describe(t.requires, facts, names)) if t.requires else ()
    else:
        met = rules.criteria_met(t.requires, facts)
        state = "available" if met else "locked"
        criteria = tuple(rules.describe(t.requires, facts, names))
    return MissionView(m.uuid if m else f"tpl:{t.id}", t, m, state, criteria, _rule_xp(conn, t.reward_rule), t.reward_items)


def _mission_views(conn: sqlite3.Connection, group: str, today: date) -> list[MissionView]:
    kinds = GROUPS.get(group)
    if kinds is None:
        raise ProgressionError("Grupo de missões inválido.")
    facts = global_facts(conn, today)
    names = _names(conn)
    missions = prepo.list_missions(conn, kinds=kinds)
    by_template: dict[int, list[prepo.MissionRow]] = {}
    for m in missions:
        by_template.setdefault(m.template.id, []).append(m)
    views: list[MissionView] = []
    for t in prepo.list_templates(conn, active_only=False):
        if t.kind not in kinds:
            continue
        instances = by_template.get(t.id, [])
        if t.kind == "daily":
            views += [_view(conn, t, m, facts, names) for m in instances if m.state != "archived"]
            continue
        open_or_last = [m for m in instances if m.state != "archived"]
        if open_or_last:
            views += [_view(conn, t, m, facts, names) for m in open_or_last]
        elif t.kind in ("special", "hidden"):
            continue  # ainda não descobertas
        elif t.active and not instances:
            views.append(_view(conn, t, None, facts, names))
    order = {s: i for i, s in enumerate(("accepted", "in_progress", "available", "locked", "completed", "expired", "cancelled"))}
    kind_order = {k: i for i, k in enumerate(rules.KINDS)}
    views.sort(key=lambda v: (order.get(v.state, 9), kind_order[v.template.kind], v.template.difficulty, v.template.id))
    return views


def _find(conn: sqlite3.Connection, key: str) -> tuple[prepo.TemplateRow, prepo.MissionRow | None]:
    if key.startswith("tpl:"):
        t = prepo.get_template(conn, int(key[4:]))
        if t is None:
            raise ProgressionError("Missão não encontrada.")
        return t, prepo.mission_for(conn, t.id, "")
    m = prepo.mission_by_uuid(conn, key)
    if m is None:
        raise ProgressionError("Missão não encontrada.")
    return m.template, m


def _mission_detail(conn: sqlite3.Connection, key: str, today: date) -> MissionDetail:
    t, m = _find(conn, key)
    view = _view(conn, t, m, global_facts(conn, today), _names(conn))
    skills = {s.code: s.name for s in lrepo.list_skills(conn)}
    return MissionDetail(
        view,
        tuple(prepo.mission_events(conn, m.id)) if m else (),
        tuple(prepo.attachments_for(conn, "mission", m.uuid)) if m else (),
        tuple(skills.get(c, c) for c in t.skill_codes),
    )


def _accept(conn: sqlite3.Connection, key: str, today: date) -> str:
    _require_awakened(conn)
    with transaction(conn):
        t, m = _find(conn, key)
        now = iso_now()
        if m is None:
            if t.kind in ("daily", "special", "hidden"):
                raise ProgressionError("Esta missão ainda não está disponível.")
            if not t.active:
                raise ProgressionError("Este modelo de missão foi desativado.")
            facts = global_facts(conn, today)
            if not rules.criteria_met(t.requires, facts):
                raise ProgressionError("Os pré-requisitos desta missão ainda não foram cumpridos.")
            new_uuid = str(uuid.uuid4())
            prepo.insert_mission(conn, mission_uuid=new_uuid, template_id=t.id, cycle="", state="accepted", at=now,
                                 discovered_reason=None)
            audit.append_event(conn, event_type="mission.accepted", origin="user", payload={"template": t.code})
            return new_uuid
        if m.state == "accepted" or m.state == "in_progress":
            return m.uuid  # idempotente
        if not rules.can_transition(m.state, "accepted"):
            raise ProgressionError("Esta missão não pode ser aceita no estado atual.")
        prepo.set_mission_state(conn, m, "accepted", now, "Aceita pelo usuário")
        audit.append_event(conn, event_type="mission.accepted", origin="user", payload={"mission": m.uuid})
        return m.uuid


def _mark_step(conn: sqlite3.Connection, mission_uuid: str, step_no: int) -> bool:
    with transaction(conn):
        m = prepo.mission_by_uuid(conn, mission_uuid)
        if m is None:
            raise ProgressionError("Missão não encontrada.")
        if m.state not in ("accepted", "in_progress"):
            raise ProgressionError("Aceite a missão antes de marcar etapas.")
        if not 0 <= step_no < len(m.template.steps):
            raise ProgressionError("Etapa inexistente.")
        now = iso_now()
        added = prepo.mark_step(conn, m.id, step_no, now)
        if added and m.state == "accepted":
            prepo.set_mission_state(conn, m, "in_progress", now, f"Etapa concluída: {m.template.steps[step_no]}")
        return added


def _complete(conn: sqlite3.Connection, paths: AppPaths, data: CompletionInput, today: date) -> PracticeResult:
    _require_awakened(conn)
    with transaction(conn):
        m = prepo.mission_by_uuid(conn, data.mission_uuid)
        if m is None:
            raise ProgressionError("Missão não encontrada.")
        t = m.template
        if m.state == "completed":
            return PracticeResult(duplicate=True)
        if m.state not in ("accepted", "in_progress"):
            raise ProgressionError("Só missões aceitas ou em andamento podem ser concluídas.")
        if t.kind == "daily" and m.cycle != today.isoformat():
            raise ProgressionError("Esta missão diária era de outro dia.")
        missing = [s for i, s in enumerate(t.steps) if i not in m.steps_done]
        if missing:
            raise ProgressionError("Conclua todas as etapas antes: " + "; ".join(missing))
        if t.daily_check:
            facts = period_facts(conn, today, today)
            if not rules.criteria_met(t.daily_check, facts):
                raise ProgressionError(
                    "Ainda não verificado hoje — " + "; ".join(rules.describe(t.daily_check, facts, _names(conn)))
                )
        report_text = _clean(data.report, "relatório", max_len=4000, required=t.kind in rules.REPORT_KINDS)
        if t.kind in rules.REPORT_KINDS and len(report_text) < rules.REPORT_MIN_CHARS:
            raise ProgressionError(f"Descreva o que foi feito no relatório (mínimo de {rules.REPORT_MIN_CHARS} caracteres).")
        link = _clean_link(data.link)
        now = iso_now()
        report: dict[str, object] = {"text": report_text, "link": link, "at": now}

        result_rubric: rules.RubricResult | None = None
        if t.kind == "boss":
            if data.rubric is None:
                raise ProgressionError("Preencha a rubrica de autoavaliação do Boss Challenge.")
            try:
                result_rubric = rules.rubric(data.rubric)
            except ValueError as exc:
                raise ProgressionError(str(exc)) from exc
            report["rubric"] = result_rubric.scores
            report["strengths"] = result_rubric.strengths
            report["gaps"] = result_rubric.gaps
            if not result_rubric.passed:
                _store_files(conn, paths, "mission", m.uuid, data.attachments)
                prepo.save_report(conn, m, report, now, f"Tentativa sem aprovação (média {result_rubric.average:.1f})")
                audit.append_event(conn, event_type="mission.attempted", origin="user",
                                   payload={"mission": m.uuid, "average": result_rubric.average})
                return PracticeResult(passed=False, rubric=result_rubric)

        _store_files(conn, paths, "mission", m.uuid, data.attachments)
        before = skill_states.compute_states(conn)
        activity_uuid = stable_id("mission", m.uuid)
        prepo.set_mission_state(conn, m, "completed", now, "Concluída", report=report, activity_uuid=activity_uuid)
        activity = award_activity(
            conn, ActivityInput(activity_uuid, t.reward_rule, f"Missão concluída: {t.title}"[:200], today, t.discipline_id),
            today, origin="user",
        )
        audit.append_event(conn, event_type="mission.completed", origin="user",
                           payload={"mission": m.uuid, "template": t.code})
        evidence_kind = {"dungeon": "lab", "boss": "project", "main": "exercise", "special": "exercise"}.get(t.kind)
        done: list[str] = []
        skipped: list[str] = []
        if evidence_kind and t.skill_codes:
            done, skipped = _add_evidence(conn, t.skill_codes, evidence_kind, f"{t.title}: {report_text}", link,
                                          f"mission:{m.uuid}", today)
        notices: list[Notice] = []
        for code in t.reward_items:
            _grant_item(conn, code, f"Missão: {t.title}", notices)
        changes, attributes = _skill_wrapup(conn, before)
        notices += _grant_collection(conn, global_facts(conn, today))
    return PracticeResult(activity, tuple(changes), attributes, tuple(notices), tuple(done), tuple(skipped),
                          True, result_rubric)


def _close(conn: sqlite3.Connection, mission_uuid: str, target: str, reason: str) -> bool:
    note = _clean(reason, "motivo", max_len=300)
    with transaction(conn):
        m = prepo.mission_by_uuid(conn, mission_uuid)
        if m is None:
            raise ProgressionError("Missão não encontrada.")
        if m.state == target:
            return False
        if not rules.can_transition(m.state, target):
            raise ProgressionError("Esta mudança de estado não é permitida.")
        prepo.set_mission_state(conn, m, target, iso_now(), note)
        audit.append_event(conn, event_type=f"mission.{target}", origin="user", payload={"mission": m.uuid})
        return True


def _add_mission(conn: sqlite3.Connection, data: MissionInput, today: date) -> str:
    _require_awakened(conn)
    if data.kind not in rules.USER_KINDS:
        raise ProgressionError("Tipo de missão inválido.")
    title = _clean(data.title, "título", max_len=120)
    description = _clean(data.description, "descrição", max_len=2000, required=False)
    steps = [_clean(s, "etapa", max_len=200) for s in data.steps if s.strip()]
    if len(steps) > 12:
        raise ProgressionError("Use no máximo 12 etapas.")
    if not 1 <= data.difficulty <= 5:
        raise ProgressionError("A dificuldade deve ficar entre 1 e 5.")
    try:
        uuid.UUID(data.request_id)
    except ValueError as exc:
        raise ProgressionError("Identificador de operação inválido.") from exc
    code = f"custom.{data.request_id}"
    with transaction(conn):
        if conn.execute("SELECT 1 FROM mission_template WHERE code = ?", (code,)).fetchone():
            return code
        if prepo.template_title_taken(conn, title):
            raise ProgressionError("Já existe uma missão com esse título.")
        if data.discipline_id is not None and repo.get_discipline(conn, data.discipline_id) is None:
            raise ProgressionError("Disciplina inexistente.")
        template_id = prepo.insert_template(
            conn, code=code, kind=data.kind, title=title, description=description, context="", objective="",
            difficulty=data.difficulty, discipline_id=data.discipline_id, steps=steps,
            completion="Etapas marcadas por você." if steps else "Confirmação sua.",
            reward_rule=rules.DEFAULT_REWARD[data.kind], origin="user", created_at=iso_now(),
        )
        audit.append_event(conn, event_type="mission.created", origin="user", payload={"template": code, "kind": data.kind})
        if data.kind != "daily":
            prepo.insert_mission(conn, mission_uuid=str(uuid.uuid4()), template_id=template_id, cycle="",
                                 state="accepted", at=iso_now(), discovered_reason=None)
    return code


# ---------------------------------------------------------------------------- projetos
def _project_views(conn: sqlite3.Connection) -> list[ProjectView]:
    skills = {s.id: s for s in lrepo.list_skills(conn)}
    return [
        ProjectView(
            p, tuple(prepo.project_steps(conn, p.id)),
            tuple(skills[i] for i in prepo.project_skill_ids(conn, p.id) if i in skills),
            tuple(prepo.attachments_for(conn, "project", p.uuid)),
        )
        for p in prepo.list_projects(conn)
    ]


def _project_values(data: ProjectInput) -> dict[str, str]:
    return {
        "name": _clean(data.name, "nome do projeto", max_len=120),
        "description": _clean(data.description, "descrição", max_len=4000, required=False),
        "technologies": _clean(data.technologies, "tecnologias", max_len=500, required=False),
        "objectives": _clean(data.objectives, "objetivos", max_len=2000, required=False),
        "competencies": _clean(data.competencies, "competências", max_len=1000, required=False),
        "repository": _clean_link(data.repository),
        "documentation": _clean_link(data.documentation),
    }


def _save_project(conn: sqlite3.Connection, data: ProjectInput) -> str:
    _require_awakened(conn)
    values = _project_values(data)
    steps = [_clean(s, "etapa", max_len=200) for s in data.steps if s.strip()]
    with transaction(conn):
        known = {s.id for s in lrepo.list_skills(conn)}
        if any(i not in known for i in data.skill_ids):
            raise ProgressionError("Habilidade inexistente.")
        now = iso_now()
        if data.project_uuid is None:
            if prepo.project_name_taken(conn, values["name"]):
                raise ProgressionError("Já existe um projeto com esse nome.")
            project_uuid = str(uuid.uuid4())
            pid = prepo.insert_project(conn, project_uuid, values, "planned", None, now)
            audit.append_event(conn, event_type="project.created", origin="user", payload={"project": project_uuid})
        else:
            p = prepo.project_by_uuid(conn, data.project_uuid)
            if p is None:
                raise ProgressionError("Projeto não encontrado.")
            if prepo.project_name_taken(conn, values["name"], exclude_id=p.id):
                raise ProgressionError("Já existe um projeto com esse nome.")
            project_uuid, pid = p.uuid, p.id
            prepo.update_project(conn, pid, values, now)
            audit.append_event(conn, event_type="project.updated", origin="user", payload={"project": project_uuid})
        for s in steps:
            prepo.insert_project_step(conn, pid, s)
        prepo.set_project_skills(conn, pid, list(data.skill_ids))
    return project_uuid


def _toggle_step(conn: sqlite3.Connection, project_uuid: str, step_id: int, done: bool) -> bool:
    with transaction(conn):
        p = prepo.project_by_uuid(conn, project_uuid)
        if p is None:
            raise ProgressionError("Projeto não encontrado.")
        if p.state in ("completed", "archived"):
            raise ProgressionError("Projeto encerrado: as etapas não mudam mais.")
        return prepo.set_project_step_done(conn, step_id, p.id, iso_now() if done else None)


def _project_state(conn: sqlite3.Connection, project_uuid: str, state: str, today: date) -> bool:
    allowed = {"planned": {"active", "archived"}, "active": {"planned", "archived"}, "completed": {"archived"}, "archived": set()}
    with transaction(conn):
        p = prepo.project_by_uuid(conn, project_uuid)
        if p is None:
            raise ProgressionError("Projeto não encontrado.")
        if state == p.state:
            return False
        if state not in allowed.get(p.state, set()):
            raise ProgressionError("Mudança de estado do projeto não permitida (use Concluir para encerrar).")
        prepo.set_project_state(conn, p.id, state, iso_now(), started_on=today.isoformat() if state == "active" else None)
        audit.append_event(conn, event_type="project.state_changed", origin="user",
                           payload={"project": p.uuid, "from": p.state, "to": state})
        return True


def _complete_project(conn: sqlite3.Connection, paths: AppPaths, project_uuid: str, summary: str,
                      attachments: tuple[Path, ...], today: date) -> PracticeResult:
    _require_awakened(conn)
    text = _clean(summary, "resumo da entrega", max_len=2000)
    if len(text) < rules.REPORT_MIN_CHARS:
        raise ProgressionError(f"Descreva a entrega (mínimo de {rules.REPORT_MIN_CHARS} caracteres).")
    with transaction(conn):
        p = prepo.project_by_uuid(conn, project_uuid)
        if p is None:
            raise ProgressionError("Projeto não encontrado.")
        if p.state == "completed":
            return PracticeResult(duplicate=True)
        if p.state not in ("planned", "active"):
            raise ProgressionError("Este projeto não pode mais ser concluído.")
        open_steps = [s.title for s in prepo.project_steps(conn, p.id) if s.done_at is None]
        if open_steps:
            raise ProgressionError("Conclua as etapas antes: " + "; ".join(open_steps))
        _store_files(conn, paths, "project", p.uuid, attachments)
        before = skill_states.compute_states(conn)
        prepo.set_project_state(conn, p.id, "completed", iso_now(), started_on=today.isoformat(), finished_on=today.isoformat())
        activity = award_activity(
            conn, ActivityInput(stable_id("project", p.uuid), "project", f"Projeto concluído: {p.name}"[:200], today),
            today, origin="user",
        )
        audit.append_event(conn, event_type="project.completed", origin="user", payload={"project": p.uuid})
        done, skipped = _add_evidence(conn, prepo.project_skill_ids(conn, p.id), "project", f"{p.name}: {text}",
                                      p.repository, f"project:{p.uuid}", today)
        changes, attributes = _skill_wrapup(conn, before)
        notices = _grant_collection(conn, global_facts(conn, today))
    return PracticeResult(activity, tuple(changes), attributes, tuple(notices), tuple(done), tuple(skipped))


# ---------------------------------------------------------------------------- cursos
def _course_views(conn: sqlite3.Connection) -> list[CourseView]:
    skills = {s.id: s for s in lrepo.list_skills(conn)}
    return [
        CourseView(c, tuple(skills[i] for i in prepo.course_skill_ids(conn, c.id) if i in skills),
                   tuple(prepo.attachments_for(conn, "course", c.uuid)))
        for c in prepo.list_courses(conn)
    ]


def _save_course(conn: sqlite3.Connection, data: CourseInput, today: date) -> PracticeResult:
    _require_awakened(conn)
    if data.kind not in rules.COURSE_KINDS:
        raise ProgressionError("Tipo de curso inválido.")
    if data.state not in rules.COURSE_STATES:
        raise ProgressionError("Situação do curso inválida.")
    if data.hours is not None and not 1 <= data.hours <= 5000:
        raise ProgressionError("A carga horária deve ficar entre 1 e 5000 horas.")
    if data.started_on and data.finished_on and data.finished_on < data.started_on:
        raise ProgressionError("A conclusão não pode ser antes do início.")
    if data.finished_on and data.finished_on > today:
        raise ProgressionError("A data de conclusão não pode estar no futuro.")
    if data.state == "completed" and data.finished_on is None:
        raise ProgressionError("Informe a data de conclusão.")
    values = {
        "name": _clean(data.name, "nome", max_len=160),
        "institution": _clean(data.institution, "instituição", max_len=160, required=False),
        "platform": _clean(data.platform, "plataforma", max_len=120, required=False),
        "kind": data.kind,
        "discipline_id": data.discipline_id,
        "started_on": data.started_on.isoformat() if data.started_on else None,
        "finished_on": data.finished_on.isoformat() if data.finished_on else None,
        "hours": data.hours,
        "state": data.state,
        "link": _clean_link(data.link),
        "description": _clean(data.description, "descrição", max_len=2000, required=False),
    }
    with transaction(conn):
        if data.discipline_id is not None and repo.get_discipline(conn, data.discipline_id) is None:
            raise ProgressionError("Disciplina inexistente.")
        now = iso_now()
        if data.course_uuid is None:
            course_uuid = str(uuid.uuid4())
            cid = prepo.insert_course(conn, course_uuid, values, now)
            audit.append_event(conn, event_type="course.created", origin="user", payload={"course": course_uuid, "kind": data.kind})
        else:
            c = prepo.course_by_uuid(conn, data.course_uuid)
            if c is None:
                raise ProgressionError("Curso não encontrado.")
            if c.state == "completed" and data.state != "completed":
                raise ProgressionError("Um curso concluído não volta para outra situação.")
            course_uuid, cid = c.uuid, c.id
            prepo.update_course(conn, cid, values, now)
            audit.append_event(conn, event_type="course.updated", origin="user", payload={"course": course_uuid})
        prepo.set_course_skills(conn, cid, list(data.skill_ids))
        activity = None
        notices: list[Notice] = []
        if data.state == "completed":
            # XP de estudo uma única vez por curso (o ID determinístico evita duplicar).
            activity = award_activity(
                conn, ActivityInput(stable_id("course", course_uuid), "study_module",
                                    f"Curso concluído: {values['name']}"[:200], today, data.discipline_id),
                today, origin="user",
            )
            notices = _grant_collection(conn, global_facts(conn, today))
    return PracticeResult(activity if activity and not activity.duplicate else None, notices=tuple(notices))


# ---------------------------------------------------------------------------- coleção
def _crit_lines(criteria: tuple[tuple[str, int], ...], facts: dict[str, int], names: dict[str, str]) -> tuple[str, ...]:
    return tuple(rules.describe([{"fact": f, "min": n} for f, n in criteria], facts, names))


def _collection(conn: sqlite3.Connection, today: date) -> Collection:
    facts = global_facts(conn, today)
    names = _names(conn)
    loadout = prepo.loadout(conn)
    ach = {u.code: u.at for u in prepo.unlocked(conn, "achievement_unlock")}
    tit = {u.code: u.at for u in prepo.unlocked(conn, "title_unlock")}
    owned = {code: at for code, at, _ in prepo.inventory(conn)}
    achievements = tuple(
        CollectionEntry(a.code, a.name, a.description, "Conquista", ach.get(a.code), _crit_lines(a.criteria, facts, names),
                        ITEMS[a.item].name if a.item else "")
        for a in seed.ACHIEVEMENTS
    )
    titles = tuple(
        CollectionEntry(t.code, t.name, t.description, t.category, tit.get(t.code), _crit_lines(t.criteria, facts, names),
                        t.effect, loadout.get("title") == t.code)
        for t in seed.TITLES
    )
    equipped = set(v for v in loadout.values() if v)
    items = tuple(
        CollectionEntry(i.code, i.name, i.description, i.category, owned.get(i.code), (), i.rarity, i.code in equipped)
        for i in seed.ITEMS
    )
    return Collection(achievements, titles, items, loadout)


SLOT_CATEGORIES = {"frame": ("frame",), "badge": ("badge", "emblem"), "theme": ("theme",)}


def _equip(conn: sqlite3.Connection, slot: str, code: str | None) -> bool:
    if slot not in rules.SLOTS:
        raise ProgressionError("Espaço de equipamento inválido.")
    with transaction(conn):
        if code is not None:
            if slot == "title":
                if code not in {u.code for u in prepo.unlocked(conn, "title_unlock")}:
                    raise ProgressionError("Você ainda não obteve esse título.")
            else:
                item = ITEMS.get(code)
                if item is None or item.category not in SLOT_CATEGORIES[slot]:
                    raise ProgressionError("Esse item não pode ser equipado nesse espaço.")
                if code not in {c for c, _, _ in prepo.inventory(conn)}:
                    raise ProgressionError("Você ainda não tem esse item.")
        if prepo.loadout(conn).get(slot) == code:
            return False
        prepo.set_loadout(conn, slot, code, iso_now())
        audit.append_event(conn, event_type="inventory.equipped", origin="user", payload={"slot": slot, "code": code})
        return True


def _profile(conn: sqlite3.Connection) -> Profile:
    lo = prepo.loadout(conn)
    title = TITLES[lo["title"]].name if lo.get("title") in TITLES else None
    frame = ITEMS[lo["frame"]].value if lo.get("frame") in ITEMS else None
    badge = ITEMS[lo["badge"]].name if lo.get("badge") in ITEMS else None
    theme = ITEMS[lo["theme"]].value if lo.get("theme") in ITEMS else None
    return Profile(title, frame, badge, theme)


# ---------------------------------------------------------------------------- eventos
def _event_view(conn: sqlite3.Connection, ev: prepo.EventRow, names: dict[str, str]) -> EventView | None:
    t = EVENTS.get(ev.code)
    if t is None:
        return None
    facts = period_facts(conn, date.fromisoformat(ev.starts_on), date.fromisoformat(ev.ends_on))
    crit = [{"fact": f, "min": n} for f, n in t.objectives]
    return EventView(ev, t, tuple(rules.describe(crit, facts, names)),
                     ev.state == "active" and rules.criteria_met(crit, facts), _rule_xp(conn, t.reward))


def _events(conn: sqlite3.Connection, today: date) -> EventsOverview:
    names = _names(conn)
    views = [v for v in (_event_view(conn, e, names) for e in prepo.list_events(conn)) if v is not None]
    current = next(
        (v for v in views if date.fromisoformat(v.event.starts_on) <= today <= date.fromisoformat(v.event.ends_on)), None
    )
    history = tuple(v for v in views if v is not current)
    return EventsOverview(current, history, _settings(conn).events_frequency)


def _complete_event(conn: sqlite3.Connection, event_uuid: str, today: date) -> PracticeResult:
    _require_awakened(conn)
    with transaction(conn):
        ev = prepo.event_by_uuid(conn, event_uuid)
        if ev is None:
            raise ProgressionError("Evento não encontrado.")
        if ev.state == "completed":
            return PracticeResult(duplicate=True)
        if ev.state != "active" or date.fromisoformat(ev.ends_on) < today:
            raise ProgressionError("Este evento já terminou.")
        view = _event_view(conn, ev, _names(conn))
        if view is None or not view.complete_ready:
            raise ProgressionError("Os objetivos do evento ainda não foram cumpridos.")
        activity_uuid = stable_id("event", ev.uuid)
        prepo.close_event(conn, ev.id, "completed", iso_now(), activity_uuid)
        activity = award_activity(
            conn, ActivityInput(activity_uuid, view.template.reward, f"Evento concluído: {view.template.name}"[:200], today),
            today, origin="user",
        )
        audit.append_event(conn, event_type="event.completed", origin="user", payload={"event": ev.code})
        notices: list[Notice] = []
        for code in view.template.items:
            _grant_item(conn, code, f"Evento: {view.template.name}", notices)
        notices += _grant_collection(conn, global_facts(conn, today))
    return PracticeResult(activity, notices=tuple(notices))


def notices_payload(notices: tuple[Notice, ...]) -> str:
    return json.dumps([n.__dict__ for n in notices], ensure_ascii=False)
