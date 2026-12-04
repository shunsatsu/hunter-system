"""Migração 6: agente de IA opcional (Fase 6).

- `ai_interaction`: registro append-only de cada pedido (tarefa, provedor, modelo, se saiu desta
  máquina, tamanho, situação, duração e o texto trocado — que fica só aqui, localmente).
- `ai_suggestion`: o que a IA propôs (exercício, questionário, avaliação, recomendações). Começa
  "pending"; só o usuário aceita ou descarta, uma única vez. Aceitar um questionário cria as
  perguntas pelo serviço de aprendizagem (validações normais), nunca direto pela IA.
Configuração e chaves NÃO ficam no banco (ai.json e Gerenciador de Credenciais).
"""

from __future__ import annotations

import sqlite3

from hunter_system.domain import ai as rules
from hunter_system.persistence.migrations.base import Migration

_TASKS = ", ".join(f"'{t}'" for t in rules.TASKS)
_PROVIDERS = ", ".join(f"'{p}'" for p in rules.PROVIDERS)

SQL = f"""
CREATE TABLE ai_interaction (
    id              INTEGER PRIMARY KEY,
    uuid            TEXT    NOT NULL UNIQUE,
    task            TEXT    NOT NULL CHECK (task IN ({_TASKS}, 'connection')),
    provider        TEXT    NOT NULL CHECK (provider IN ({_PROVIDERS})),
    model           TEXT    NOT NULL,
    endpoint_host   TEXT    NOT NULL,
    external        INTEGER NOT NULL CHECK (external IN (0, 1)),
    status          TEXT    NOT NULL CHECK (status IN ('ok', 'invalid', 'error', 'blocked')),
    error           TEXT,
    prompt          TEXT    NOT NULL,
    response        TEXT    NOT NULL,
    prompt_tokens   INTEGER,
    completion_tokens INTEGER,
    duration_ms     INTEGER NOT NULL CHECK (duration_ms >= 0),
    created_at      TEXT    NOT NULL
) STRICT;
CREATE INDEX ai_interaction_created ON ai_interaction (created_at);

CREATE TABLE ai_suggestion (
    id              INTEGER PRIMARY KEY,
    uuid            TEXT    NOT NULL UNIQUE,
    interaction_id  INTEGER NOT NULL REFERENCES ai_interaction (id),
    task            TEXT    NOT NULL CHECK (task IN ({_TASKS})),
    skill_id        INTEGER REFERENCES skill (id),
    payload         TEXT    NOT NULL CHECK (json_valid(payload)),
    state           TEXT    NOT NULL DEFAULT 'pending' CHECK (state IN ('pending', 'accepted', 'dismissed')),
    created_at      TEXT    NOT NULL,
    decided_at      TEXT
) STRICT;
"""


def up(conn: sqlite3.Connection) -> None:
    conn.executescript(SQL)
    conn.executescript(
        """
        CREATE TRIGGER ai_interaction_no_update BEFORE UPDATE ON ai_interaction
        BEGIN SELECT RAISE(ABORT, 'ai_interaction is append-only'); END;
        CREATE TRIGGER ai_interaction_no_delete BEFORE DELETE ON ai_interaction
        BEGIN SELECT RAISE(ABORT, 'ai_interaction is append-only'); END;
        CREATE TRIGGER ai_suggestion_no_delete BEFORE DELETE ON ai_suggestion
        BEGIN SELECT RAISE(ABORT, 'ai_suggestion is never deleted'); END;
        CREATE TRIGGER ai_suggestion_decide_once BEFORE UPDATE ON ai_suggestion
        WHEN OLD.state <> 'pending' OR NEW.state = 'pending' OR NEW.decided_at IS NULL
          OR NEW.payload IS NOT OLD.payload OR NEW.task IS NOT OLD.task OR NEW.uuid IS NOT OLD.uuid
          OR NEW.interaction_id IS NOT OLD.interaction_id OR NEW.skill_id IS NOT OLD.skill_id
          OR NEW.created_at IS NOT OLD.created_at
        BEGIN SELECT RAISE(ABORT, 'a suggestion is decided only once'); END;
        """
    )


MIGRATION = Migration(version=6, name="ai", up=up)
