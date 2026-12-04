"""Agente de IA opcional (Fase 6, ADR-0008).

Fluxo de um pedido:
1. confere: IA ligada, consentimento para endpoint externo, limite diário, tamanho do texto;
2. monta um contexto **mínimo** (habilidade/disciplina ou números agregados — nunca nome, metas,
   anexos ou caminhos de arquivo);
3. chama o provedor numa thread própria (nunca na thread do banco nem na da interface);
4. valida a resposta (JSON por esquema); inválida → descartada com explicação;
5. registra a interação (local) e, se estruturada, cria uma *sugestão pendente*.

A IA não grava nada por conta própria: aceitar uma sugestão (ex.: importar perguntas) é uma ação
do usuário que passa pelo serviço de aprendizagem, com as validações de sempre. Avaliações da IA
são opinião rotulada "avaliada por IA" — não registram evidência, XP, estado ou rank.
"""

from __future__ import annotations

import json
import logging
import os
import sqlite3
import time
import uuid
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import asdict, dataclass, replace
from datetime import date, datetime
from pathlib import Path
from typing import Any

from hunter_system.ai import prompts
from hunter_system.ai.providers import AIProvider, AIProviderError, NullProvider, OpenAICompatibleProvider
from hunter_system.bootstrap.credentials import CredentialError, CredentialStore
from hunter_system.clock import iso_now
from hunter_system.domain import ai as rules
from hunter_system.persistence import audit
from hunter_system.persistence import learning_repo as lrepo
from hunter_system.persistence.db import transaction
from hunter_system.persistence.gateway import DatabaseGateway
from hunter_system.services.learning_service import QuestionInput, _add_question
from hunter_system.services.practice_service import global_facts
from hunter_system.services.progression_service import ProgressionError

log = logging.getLogger(__name__)

AI_CONFIG_FILE = "ai.json"
STORED_PROMPT_CHARS = 8000
STORED_RESPONSE_CHARS = 20000
FACT_KEYS = ("rank_level", "skills_unlocked", "skills_mastered", "quizzes_passed", "reviews", "missions_completed",
             "dungeons", "bosses", "projects_completed", "study_days", "labs")


# ---------------------------------------------------------------------------- configuração (ai.json)
class AIConfigStore:
    """Preferências da IA em <dados>\\settings\\ai.json (sem segredos). Arquivo inválido → IA desligada."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self._current = rules.AIConfig()
        self.warning: str | None = None

    @property
    def current(self) -> rules.AIConfig:
        return self._current

    def load(self) -> rules.AIConfig:
        self.warning = None
        if not self.path.exists():
            self._current = rules.AIConfig()
            return self._current
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            raw.pop("format", None)
            raw["consented_hosts"] = tuple(raw.get("consented_hosts", ()))
            known = {k: v for k, v in raw.items() if k in rules.AIConfig.__dataclass_fields__}
            self._current = rules.AIConfig(**known).validated()
        except (OSError, ValueError, TypeError, AttributeError) as exc:
            log.warning("ai.json inválido (%s); IA desligada", exc.__class__.__name__)
            self.warning = "Configuração da IA inválida; a IA foi desligada até você salvar de novo."
            self._current = rules.AIConfig()
        return self._current

    def save(self, config: rules.AIConfig) -> None:
        config.validated()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        data = {"format": 1, **asdict(config)}
        data["consented_hosts"] = list(config.consented_hosts)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, self.path)
        self._current = config


# ---------------------------------------------------------------------------- entradas/saídas
@dataclass(frozen=True)
class AIRequest:
    task: str
    text: str = ""
    skill_id: int | None = None
    questions: int = 3


@dataclass(frozen=True)
class AIAnswer:
    task: str
    text: str  # texto para exibir (explicação ou resumo legível)
    data: dict[str, Any] | None
    suggestion_uuid: str | None
    model: str
    duration_ms: int
    external: bool


@dataclass(frozen=True)
class AISuggestion:
    uuid: str
    task: str
    skill_id: int | None
    skill_name: str | None
    payload: dict[str, Any]
    state: str
    created_at: str


@dataclass(frozen=True)
class AIStatus:
    config: rules.AIConfig
    needs_consent: bool
    has_key: bool
    used_today: int
    connected_models: tuple[str, ...] | None  # None = ainda não testado nesta sessão
    config_warning: str | None


def _local_today() -> date:
    return date.today()


def _summary(task: str, data: dict[str, Any]) -> str:
    """Versão legível da resposta estruturada (para exibir e guardar)."""
    if task == "exercise":
        hints = "\n".join(f"• {h}" for h in data["hints"])
        return f"{data['title']}\n\n{data['statement']}" + (f"\n\nDicas:\n{hints}" if hints else "") + (
            f"\n\nResultado esperado: {data['expected']}" if data["expected"] else "")
    if task == "quiz":
        out = []
        for i, q in enumerate(data["questions"], start=1):
            opts = "\n".join(f"   {'✔' if j == q['correct_index'] else '○'} {o}" for j, o in enumerate(q["options"]))
            out.append(f"{i}. {q['prompt']}\n{opts}" + (f"\n   {q['explanation']}" if q["explanation"] else ""))
        return "\n\n".join(out)
    if task == "evaluate":
        parts = [data["summary"]]
        if data["strengths"]:
            parts.append("Pontos fortes:\n" + "\n".join(f"• {s}" for s in data["strengths"]))
        if data["gaps"]:
            parts.append("A melhorar:\n" + "\n".join(f"• {s}" for s in data["gaps"]))
        parts.append(f"Nível sugerido (opinião da IA, não é validação): {data['suggested_level']}")
        return "\n\n".join(parts)
    return "\n".join(f"• {it['title']}" + (f" — {it['reason']}" if it["reason"] else "") for it in data["items"])


class AIService:
    def __init__(
        self,
        gateway: DatabaseGateway,
        config_store: AIConfigStore,
        credentials: CredentialStore,
        *,
        provider_factory: Callable[[rules.AIConfig, str | None], AIProvider] | None = None,
        today: Callable[[], date] = _local_today,
    ) -> None:
        self._gateway = gateway
        self._store = config_store
        self._credentials = credentials
        self._factory = provider_factory or self._default_provider
        self._today = today
        # Uma thread só para IA: chamadas lentas nunca seguram o banco nem a interface.
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="hunter-ai")
        self._models: tuple[str, ...] | None = None

    def shutdown(self) -> None:
        self._executor.shutdown(wait=False, cancel_futures=True)

    @staticmethod
    def _default_provider(config: rules.AIConfig, key: str | None) -> AIProvider:
        if not config.enabled:
            return NullProvider()
        return OpenAICompatibleProvider(config.endpoint, config.model, api_key=key, timeout_s=config.timeout_s,
                                        flavor=config.provider, unload_after_s=config.unload_after_s)

    def _provider(self) -> AIProvider:
        config = self._store.current
        key = self._key(config.provider) if config.enabled else None
        return self._factory(config, key)

    def _key(self, provider: str) -> str | None:
        try:
            return self._credentials.get(provider)
        except CredentialError as exc:
            log.warning("Credencial indisponível: %s", exc)
            return None

    # ------------------------------------------------------------------ configuração
    def config(self) -> rules.AIConfig:
        return self._store.current

    def status(self) -> Future[AIStatus]:
        config = self._store.current

        def build(conn: sqlite3.Connection) -> AIStatus:
            return AIStatus(config, rules.needs_consent(config), self._key(config.provider) is not None
                            if config.enabled else False, _used_today(conn, self._today()), self._models,
                            self._store.warning)

        return self._gateway.submit(build)

    def save_config(self, config: rules.AIConfig) -> Future[rules.AIConfig]:
        old = self._store.current

        def save(conn: sqlite3.Connection) -> rules.AIConfig:
            config.validated()
            # Consentimento é por endereço: mudar o endereço externo não herda consentimento.
            kept = tuple(h for h in config.consented_hosts if h in old.consented_hosts or h in config.consented_hosts)
            final = replace(config, consented_hosts=kept)
            self._store.save(final)
            self._models = None
            with transaction(conn):
                audit.append_event(conn, event_type="ai.config_changed", origin="user", payload={
                    "provider": final.provider, "model": final.model, "external": not rules.is_local(final.endpoint)
                    if final.enabled else False, "host": rules.host_key(final.endpoint) if final.enabled else "",
                })
            return final

        return self._gateway.submit(save)

    def set_consent(self, granted: bool) -> Future[rules.AIConfig]:
        config = self._store.current
        if not config.enabled or rules.is_local(config.endpoint):
            raise ProgressionError("Consentimento só é necessário para endereços externos.")
        host = rules.host_key(config.endpoint)
        hosts = set(config.consented_hosts)
        hosts.add(host) if granted else hosts.discard(host)

        def save(conn: sqlite3.Connection) -> rules.AIConfig:
            final = replace(config, consented_hosts=tuple(sorted(hosts)))
            self._store.save(final)
            with transaction(conn):
                audit.append_event(conn, event_type="ai.consent_granted" if granted else "ai.consent_revoked",
                                   origin="user", payload={"host": host})
            return final

        return self._gateway.submit(save)

    def set_api_key(self, provider: str, key: str | None) -> Future[bool]:
        """Grava/remove a chave no Gerenciador de Credenciais; o banco só registra que mudou."""
        if provider not in rules.PROVIDERS or provider == "off":
            raise ProgressionError("Provedor inválido.")

        def save(conn: sqlite3.Connection) -> bool:
            if key:
                self._credentials.set(provider, key.strip())
            else:
                self._credentials.delete(provider)
            with transaction(conn):
                audit.append_event(conn, event_type="ai.key_changed", origin="user",
                                   payload={"provider": provider, "stored": bool(key)})
            return bool(key)

        return self._gateway.submit(save)

    def stored_keys(self) -> list[str]:
        """Provedores com chave salva no Gerenciador de Credenciais (sem ler o valor para fora daqui)."""
        return [p for p in rules.PROVIDERS if p != "off" and self._key(p) is not None]

    def revoke_consent(self, host: str) -> Future[rules.AIConfig]:
        """Revoga o consentimento de um endereço externo (revisão de permissões)."""
        config = self._store.current
        if host not in config.consented_hosts:
            raise ProgressionError("Este endereço não tem consentimento registrado.")

        def save(conn: sqlite3.Connection) -> rules.AIConfig:
            final = replace(config, consented_hosts=tuple(h for h in config.consented_hosts if h != host))
            self._store.save(final)
            with transaction(conn):
                audit.append_event(conn, event_type="ai.consent_revoked", origin="user", payload={"host": host})
            return final

        return self._gateway.submit(save)

    # ------------------------------------------------------------------ conexão
    def test_connection(self) -> Future[list[str]]:
        config = self._store.current

        def work() -> list[str]:
            self._check_allowed(config)
            started = time.monotonic()
            try:
                models = self._provider().list_models()
            except AIProviderError as exc:
                self._record(config, "connection", "", "", "error", str(exc), started)
                raise
            self._models = tuple(models)
            self._record(config, "connection", "GET /models", "\n".join(models), "ok", None, started)
            if config.model and models and config.model not in models:
                log.info("Modelo configurado não está na lista do provedor (pode ser carregado sob demanda)")
            return models

        return self._executor.submit(work)

    def disconnect(self) -> Future[str]:
        config = self._store.current

        def work() -> str:
            self._models = None
            if not config.enabled:
                return "A IA está desligada."
            return self._provider().unload()

        return self._executor.submit(work)

    # ------------------------------------------------------------------ pedidos
    def ask(self, request: AIRequest) -> Future[AIAnswer]:
        config = self._store.current
        return self._executor.submit(lambda: self._ask(config, request))

    def _check_allowed(self, config: rules.AIConfig) -> None:
        if not config.enabled:
            raise ProgressionError("A IA está desligada. Ative-a em Agente de IA → Configurar.")
        if rules.needs_consent(config):
            raise ProgressionError(
                "Este endereço fica fora do seu computador. Dê o consentimento de envio antes de usar.")

    def _ask(self, config: rules.AIConfig, request: AIRequest) -> AIAnswer:
        if request.task not in rules.TASKS:
            raise ProgressionError("Tarefa de IA inválida.")
        self._check_allowed(config)
        text = (request.text or "").strip()
        if len(text) > config.max_input_chars:
            raise ProgressionError(f"Texto longo demais para a IA (máximo {config.max_input_chars} caracteres).")
        if request.task in ("explain", "evaluate") and len(text) < 3:
            raise ProgressionError("Escreva o que você quer que a IA explique ou avalie.")
        if not 1 <= request.questions <= 10:
            raise ProgressionError("Peça de 1 a 10 perguntas.")
        skill, facts, used = self._gateway.submit(lambda c: self._context(c, request)).result()
        if used >= config.daily_requests:
            raise ProgressionError(f"Limite diário de {config.daily_requests} pedidos à IA atingido.")
        if request.task in ("exercise", "quiz", "interview") and skill is None:
            raise ProgressionError("Escolha uma habilidade para esta tarefa.")
        messages = prompts.build(request.task, text, skill, facts, request.questions)
        prompt_text = "\n\n".join(m["content"] for m in messages)
        started = time.monotonic()
        try:
            reply = self._provider().chat(messages, max_tokens=config.max_tokens, temperature=config.temperature)
        except AIProviderError as exc:
            self._record(config, request.task, prompt_text, "", "error", str(exc), started)
            raise
        data: dict[str, Any] | None = None
        validator = rules.VALIDATORS.get(request.task)
        try:
            if validator is not None:
                data = validator(rules.extract_json(reply.text))
                display = _summary(request.task, data)
            else:
                display = rules.clean_text(reply.text)
                if not display:
                    raise rules.InvalidAIOutput("A IA devolveu uma resposta vazia.")
        except rules.InvalidAIOutput as exc:
            self._record(config, request.task, prompt_text, reply.text, "invalid", str(exc), started, reply)
            raise ProgressionError(f"A resposta da IA foi descartada: {exc}") from None
        suggestion = self._record(config, request.task, prompt_text, reply.text, "ok", None, started, reply,
                                  data=data, skill_id=request.skill_id)
        return AIAnswer(request.task, display, data, suggestion, reply.model, reply.duration_ms,
                        not rules.is_local(config.endpoint))

    def _context(self, conn: sqlite3.Connection, request: AIRequest) -> tuple[dict[str, str] | None, dict | None, int]:
        skill = None
        if request.skill_id is not None:
            row = lrepo.get_skill(conn, request.skill_id)
            if row is None:
                raise ProgressionError("Habilidade inexistente.")
            skill = {"name": row.name, "discipline": row.discipline_name, "description": row.description}
        facts = None
        if request.task == "recommend":
            all_facts = global_facts(conn, self._today())
            facts = {k: all_facts.get(k, 0) for k in FACT_KEYS}
            gaps = conn.execute("SELECT COUNT(*) FROM gap_note WHERE closed_at IS NULL").fetchone()[0]
            facts["lacunas_abertas"] = gaps
        return skill, facts, _used_today(conn, self._today())

    def _record(self, config: rules.AIConfig, task: str, prompt: str, response: str, status: str, error: str | None,
                started: float, reply=None, *, data: dict | None = None, skill_id: int | None = None) -> str | None:  # noqa: ANN001
        duration = int((time.monotonic() - started) * 1000)

        def write(conn: sqlite3.Connection) -> str | None:
            with transaction(conn):
                now = iso_now()
                cur = conn.execute(
                    "INSERT INTO ai_interaction (uuid, task, provider, model, endpoint_host, external, status, error,"
                    " prompt, response, prompt_tokens, completion_tokens, duration_ms, created_at)"
                    " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (str(uuid.uuid4()), task, config.provider, config.model, rules.host_key(config.endpoint),
                     int(not rules.is_local(config.endpoint)), status, error, prompt[:STORED_PROMPT_CHARS],
                     (response or "")[:STORED_RESPONSE_CHARS], getattr(reply, "prompt_tokens", None),
                     getattr(reply, "completion_tokens", None), duration, now),
                )
                # A auditoria registra o fato, não o conteúdo.
                audit.append_event(conn, event_type="ai.request", origin="ai", payload={
                    "task": task, "provider": config.provider, "status": status,
                    "external": not rules.is_local(config.endpoint)})
                if data is None or task not in rules.VALIDATORS:
                    return None
                suggestion = str(uuid.uuid4())
                conn.execute(
                    "INSERT INTO ai_suggestion (uuid, interaction_id, task, skill_id, payload, created_at)"
                    " VALUES (?, ?, ?, ?, ?, ?)",
                    (suggestion, cur.lastrowid, task, skill_id, json.dumps(data, ensure_ascii=False), now))
                return suggestion

        return self._gateway.submit(write).result()

    # ------------------------------------------------------------------ sugestões
    def suggestions(self, state: str | None = "pending", limit: int = 50) -> Future[list[AISuggestion]]:
        def load(conn: sqlite3.Connection) -> list[AISuggestion]:
            where = "WHERE s.state = ?" if state else ""
            args: tuple = (state, limit) if state else (limit,)
            rows = conn.execute(
                "SELECT s.*, k.name AS skill_name FROM ai_suggestion s LEFT JOIN skill k ON k.id = s.skill_id "
                f"{where} ORDER BY s.id DESC LIMIT ?", args)
            return [AISuggestion(r["uuid"], r["task"], r["skill_id"], r["skill_name"], json.loads(r["payload"]),
                                 r["state"], r["created_at"]) for r in rows]

        return self._gateway.submit(load)

    def dismiss(self, suggestion_uuid: str) -> Future[bool]:
        return self._gateway.submit(lambda c: _decide(c, suggestion_uuid, "dismissed"))

    def accept_quiz(self, suggestion_uuid: str, skill_id: int | None = None) -> Future[int]:
        """Importa as perguntas sugeridas: cada uma passa pelas validações do serviço de aprendizagem."""

        def work(conn: sqlite3.Connection) -> int:
            row = conn.execute("SELECT * FROM ai_suggestion WHERE uuid = ?", (suggestion_uuid,)).fetchone()
            if row is None or row["task"] != "quiz":
                raise ProgressionError("Sugestão de questionário não encontrada.")
            if row["state"] != "pending":
                raise ProgressionError("Esta sugestão já foi decidida.")
            target = skill_id or row["skill_id"]
            if target is None:
                raise ProgressionError("Escolha a habilidade que receberá as perguntas.")
            data = rules.validate_quiz(json.loads(row["payload"]))
            count = 0
            for q in data["questions"]:
                explanation = ("[Gerada por IA e revisada por você] " + q["explanation"]).strip()
                _add_question(conn, QuestionInput(target, q["prompt"], tuple(q["options"]), q["correct_index"],
                                                  explanation[:2000]))
                count += 1
            _decide(conn, suggestion_uuid, "accepted")
            return count

        return self._gateway.submit(work)

    def interactions_today(self) -> Future[int]:
        return self._gateway.submit(lambda c: _used_today(c, self._today()))


def _decide(conn: sqlite3.Connection, suggestion_uuid: str, state: str) -> bool:
    with transaction(conn):
        cur = conn.execute("UPDATE ai_suggestion SET state = ?, decided_at = ? WHERE uuid = ? AND state = 'pending'",
                           (state, iso_now(), suggestion_uuid))
        if cur.rowcount:
            audit.append_event(conn, event_type=f"ai.suggestion_{state}", origin="user",
                               payload={"suggestion": suggestion_uuid})
        return bool(cur.rowcount)


def _used_today(conn: sqlite3.Connection, today: date) -> int:
    count = 0
    for (created,) in conn.execute(
            "SELECT created_at FROM ai_interaction WHERE status <> 'blocked' AND task <> 'connection'"
            " ORDER BY id DESC LIMIT 2000"):
        if datetime.fromisoformat(created).astimezone().date() == today:
            count += 1
    return count
