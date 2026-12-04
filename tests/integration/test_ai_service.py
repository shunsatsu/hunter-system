"""AIService contra um servidor HTTP falso (compatível com OpenAI) nesta máquina.

Não há LM Studio/Ollama nos testes: o servidor falso imita /v1/models e /v1/chat/completions,
o que verifica o protocolo, as validações e os registros — não a qualidade de um modelo real.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator
from dataclasses import replace
from datetime import date
from typing import Any

import pytest

from hunter_system.ai.providers import AIProviderError, OpenAICompatibleProvider
from hunter_system.bootstrap.credentials import MemoryCredentialStore
from hunter_system.bootstrap.paths import AppPaths
from hunter_system.domain import ai as rules
from hunter_system.persistence.db import open_connection
from hunter_system.persistence.gateway import DatabaseGateway
from hunter_system.persistence.migrations.runner import migrate
from hunter_system.services.ai_service import AIConfigStore, AIRequest, AIService
from hunter_system.services.progression_service import ProgressionError

from fake_ai import FakeAI

QUIZ = {"questions": [
    {"prompt": "Qual estrutura é imutável?", "options": ["list", "tuple", "dict"], "correct_index": 1,
     "explanation": "tuple não muda depois de criada."},
    {"prompt": "len([1, 2]) vale?", "options": ["1", "2"], "correct_index": 1, "explanation": ""},
]}


class Env:
    def __init__(self, paths: AppPaths, endpoint: str) -> None:
        conn = open_connection(paths.db)
        migrate(conn)
        conn.close()
        self.gw = DatabaseGateway(paths.db)
        self.store = AIConfigStore(paths.settings_dir / "ai.json")
        self.store.load()
        self.credentials = MemoryCredentialStore()
        self.svc = AIService(self.gw, self.store, self.credentials, today=date.today)
        self.endpoint = endpoint
        self.db = open_connection(paths.db)

    def enable(self, **changes: Any) -> rules.AIConfig:
        config = replace(rules.preset("lmstudio"), endpoint=self.endpoint, timeout_s=5, **changes)
        return self.svc.save_config(config).result()

    def skill_id(self, name: str = "Sintaxe e variáveis") -> int:
        return self.db.execute("SELECT id FROM skill WHERE name = ?", (name,)).fetchone()[0]

    def count(self, sql: str, *args: Any) -> int:
        return self.db.execute(sql, args).fetchone()[0]


@pytest.fixture
def env(app_paths: AppPaths, fake: tuple[FakeAI, str]) -> Iterator[Env]:
    e = Env(app_paths, fake[1])
    yield e
    e.db.close()
    e.svc.shutdown()
    e.gw.shutdown()


# ------------------------------------------------------------------ desligada / configuração
def test_off_by_default_and_app_never_calls_out(env: Env, fake: tuple[FakeAI, str]) -> None:
    status = env.svc.status().result()
    assert not status.config.enabled and status.used_today == 0
    with pytest.raises(ProgressionError, match="desligada"):
        env.svc.ask(AIRequest("explain", "O que é uma lista?")).result()
    assert fake[0].requests == []
    assert env.count("SELECT COUNT(*) FROM ai_interaction") == 0


def test_config_is_saved_without_secrets_and_audited(env: Env, app_paths: AppPaths) -> None:
    env.enable()
    env.svc.set_api_key("lmstudio", "sk-segredo-123").result()
    raw = (app_paths.settings_dir / "ai.json").read_text(encoding="utf-8")
    assert "sk-segredo" not in raw and json.loads(raw)["provider"] == "lmstudio"
    db_dump = "\n".join(env.db.iterdump())
    assert "sk-segredo" not in db_dump
    events = [r[0] for r in env.db.execute("SELECT event_type FROM audit_log ORDER BY id")]
    assert "ai.config_changed" in events and "ai.key_changed" in events
    assert env.svc.status().result().has_key


def test_invalid_config_file_turns_ai_off(app_paths: AppPaths) -> None:
    path = app_paths.settings_dir / "ai.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('{"provider": "lmstudio", "endpoint": "http://evil.example.com/v1", "model": "m"}', "utf-8")
    store = AIConfigStore(path)
    assert not store.load().enabled and store.warning


# ------------------------------------------------------------------ pedidos
def test_explain_records_interaction_and_sends_key_only_in_header(env: Env, fake: tuple[FakeAI, str]) -> None:
    env.enable()
    env.svc.set_api_key("lmstudio", "sk-local").result()
    fake[0].replies.append("<think>pensando</think>Uma lista é uma coleção ordenada e mutável.")
    answer = env.svc.ask(AIRequest("explain", "O que é uma lista?", env.skill_id())).result()
    assert answer.text == "Uma lista é uma coleção ordenada e mutável." and not answer.external
    assert answer.suggestion_uuid is None  # explicação não vira sugestão
    req = fake[0].requests[-1]
    assert req["path"] == "/v1/chat/completions" and req["auth"] == "Bearer sk-local"
    assert req["body"]["model"] == "qwen/qwen3-4b-2507" and req["body"]["ttl"] == 300
    assert "Sintaxe e variáveis" in req["body"]["messages"][1]["content"]
    row = env.db.execute("SELECT * FROM ai_interaction").fetchone()
    assert row["status"] == "ok" and row["external"] == 0 and row["prompt_tokens"] == 10
    assert "sk-local" not in row["prompt"] + row["response"]
    assert env.svc.status().result().used_today == 1


def test_quiz_creates_pending_suggestion_and_import_goes_through_learning(env: Env, fake: tuple[FakeAI, str]) -> None:
    env.enable()
    skill = env.skill_id()
    before_q = env.count("SELECT COUNT(*) FROM question WHERE skill_id = ?", skill)
    before_xp = env.count("SELECT COUNT(*) FROM activity")
    fake[0].replies.append("```json\n" + json.dumps(QUIZ) + "\n```")
    answer = env.svc.ask(AIRequest("quiz", "", skill, questions=2)).result()
    assert answer.suggestion_uuid and "✔ tuple" in answer.text
    pending = env.svc.suggestions().result()
    assert [s.task for s in pending] == ["quiz"] and pending[0].skill_name == "Sintaxe e variáveis"
    assert env.svc.accept_quiz(answer.suggestion_uuid).result() == 2
    assert env.count("SELECT COUNT(*) FROM question WHERE skill_id = ?", skill) == before_q + 2
    assert env.count("SELECT COUNT(*) FROM activity") == before_xp  # importar não concede XP
    explanation = env.db.execute("SELECT explanation FROM question ORDER BY id DESC LIMIT 1").fetchone()[0]
    assert explanation.startswith("[Gerada por IA")
    assert env.svc.suggestions().result() == []
    with pytest.raises(ProgressionError, match="decidida"):
        env.svc.accept_quiz(answer.suggestion_uuid).result()


def test_invalid_output_is_discarded_and_logged(env: Env, fake: tuple[FakeAI, str]) -> None:
    env.enable()
    fake[0].replies.append('{"questions": [{"prompt": "x", "options": ["a"], "correct_index": 0}]}')
    with pytest.raises(ProgressionError, match="descartada"):
        env.svc.ask(AIRequest("quiz", "", env.skill_id())).result()
    assert env.svc.suggestions().result() == []
    assert env.db.execute("SELECT status FROM ai_interaction").fetchone()[0] == "invalid"


def test_evaluation_is_opinion_only(env: Env, fake: tuple[FakeAI, str]) -> None:
    env.enable()
    skill = env.skill_id()
    state_before = env.db.execute("SELECT * FROM skill WHERE id = ?", (skill,)).fetchall()
    fake[0].replies.append(json.dumps({"summary": "Bom", "strengths": ["clareza"], "gaps": [], "suggested_level": 3}))
    answer = env.svc.ask(AIRequest("evaluate", "Variáveis guardam valores.", skill)).result()
    assert "opinião da IA" in answer.text
    assert env.db.execute("SELECT * FROM skill WHERE id = ?", (skill,)).fetchall() == state_before
    assert env.count("SELECT COUNT(*) FROM evidence") == 0
    assert env.svc.dismiss(answer.suggestion_uuid).result() is True
    assert env.svc.dismiss(answer.suggestion_uuid).result() is False


def test_recommend_sends_only_aggregate_numbers(env: Env, fake: tuple[FakeAI, str]) -> None:
    env.enable()
    fake[0].replies.append(json.dumps({"items": [{"title": "Revisar listas", "reason": "base"}]}))
    env.svc.ask(AIRequest("recommend")).result()
    content = fake[0].requests[-1]["body"]["messages"][1]["content"]
    assert "rank_level" in content and "lacunas_abertas" in content


def test_skill_required_and_limits(env: Env) -> None:
    env.enable(daily_requests=1, max_input_chars=200)
    with pytest.raises(ProgressionError, match="habilidade"):
        env.svc.ask(AIRequest("exercise")).result()
    with pytest.raises(ProgressionError, match="longo"):
        env.svc.ask(AIRequest("explain", "x" * 201)).result()
    env.svc.ask(AIRequest("explain", "O que é Python?")).result()
    with pytest.raises(ProgressionError, match="Limite diário"):
        env.svc.ask(AIRequest("explain", "De novo?")).result()


# ------------------------------------------------------------------ segurança de rede
def test_external_endpoint_needs_consent_before_any_request(env: Env, fake: tuple[FakeAI, str]) -> None:
    external = replace(rules.preset("openai_compat"), endpoint="https://api.example.invalid/v1", model="m")
    env.svc.save_config(external).result()
    assert env.svc.status().result().needs_consent
    with pytest.raises(ProgressionError, match="consentimento"):
        env.svc.ask(AIRequest("explain", "Oi tudo bem?")).result()
    with pytest.raises(ProgressionError, match="consentimento"):
        env.svc.test_connection().result()
    assert fake[0].requests == []
    granted = env.svc.set_consent(True).result()
    assert not rules.needs_consent(granted)
    assert "ai.consent_granted" in [r[0] for r in env.db.execute("SELECT event_type FROM audit_log")]


def test_redirect_is_blocked(env: Env, fake: tuple[FakeAI, str]) -> None:
    env.enable()
    fake[0].replies.append(("redirect",))
    with pytest.raises(AIProviderError, match="redirecionar"):
        env.svc.ask(AIRequest("explain", "Explique redes")).result()
    assert [r["path"] for r in fake[0].requests] == ["/v1/chat/completions"]  # não seguiu o Location
    assert env.db.execute("SELECT status FROM ai_interaction").fetchone()[0] == "error"


def test_http_errors_become_friendly_messages(fake: tuple[FakeAI, str]) -> None:
    provider = OpenAICompatibleProvider(fake[1], "m", api_key="sk-nao-vaza", timeout_s=5)
    fake[0].replies.append(("status", 401))
    with pytest.raises(AIProviderError, match="recusou a chave") as info:
        provider.chat([], max_tokens=10, temperature=0)
    assert "sk-nao-vaza" not in str(info.value)
    fake[0].replies.append(("status", 500))
    with pytest.raises(AIProviderError, match="HTTP 500"):
        provider.chat([], max_tokens=10, temperature=0)


def test_timeout(fake: tuple[FakeAI, str]) -> None:
    provider = OpenAICompatibleProvider(fake[1], "m", timeout_s=1)
    fake[0].replies.append(("sleep", 2.5))
    with pytest.raises(AIProviderError, match="tempo limite"):
        provider.chat([], max_tokens=10, temperature=0)


def test_unreachable_server_is_explained() -> None:
    provider = OpenAICompatibleProvider("http://127.0.0.1:9/v1", "m", timeout_s=15)
    with pytest.raises(AIProviderError, match="Não foi possível conectar"):
        provider.list_models()


def test_connection_test_and_disconnect(env: Env, fake: tuple[FakeAI, str]) -> None:
    env.enable()
    assert env.svc.test_connection().result() == ["qwen/qwen3-4b-2507"]
    assert env.svc.status().result().connected_models == ("qwen/qwen3-4b-2507",)
    assert "LM Studio" in env.svc.disconnect().result()
    assert env.svc.status().result().connected_models is None
    # Teste de conexão não conta no limite diário.
    assert env.svc.status().result().used_today == 0


def test_ollama_disconnect_asks_to_unload(app_paths: AppPaths, fake: tuple[FakeAI, str]) -> None:
    provider = OpenAICompatibleProvider(fake[1], "qwen3:4b", flavor="ollama")
    fake[0].replies.append({"done": True})
    assert "keep_alive" in provider.unload()
    assert fake[0].requests[-1]["path"] == "/api/generate" and fake[0].requests[-1]["body"]["keep_alive"] == 0


def test_ai_tables_are_append_only(env: Env, fake: tuple[FakeAI, str]) -> None:
    env.enable()
    env.svc.ask(AIRequest("explain", "O que é um loop?")).result()
    with pytest.raises(sqlite3.DatabaseError):
        env.db.execute("DELETE FROM ai_interaction")
    with pytest.raises(sqlite3.DatabaseError):
        env.db.execute("UPDATE ai_interaction SET response = 'x'")
