"""Histórico de auditoria append-only com hash encadeado (ADR-0007).

Cada registro guarda o hash do registro anterior. Alterar ou remover um registro
antigo quebra a cadeia e é detectado por `verify_chain`.

Limite honesto: isto DETECTA alterações acidentais ou ingênuas. Quem controla o
computador pode reescrever o arquivo e recalcular toda a cadeia.
"""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import uuid
from dataclasses import dataclass
from typing import Any

from hunter_system.clock import iso_now

GENESIS_HASH = "0" * 64
_EVENT_TYPE = re.compile(r"^[a-z][a-z_]*(\.[a-z][a-z_]*)+$")


@dataclass(frozen=True)
class AuditEntry:
    id: int
    uuid: str
    occurred_at: str
    event_type: str
    origin: str
    payload: dict[str, Any]
    prev_hash: str
    hash: str


def canonical_json(payload: dict[str, Any]) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def compute_hash(
    prev_hash: str, entry_uuid: str, occurred_at: str, event_type: str, origin: str, payload_json: str
) -> str:
    material = json.dumps(
        [prev_hash, entry_uuid, occurred_at, event_type, origin, payload_json],
        separators=(",", ":"),
        ensure_ascii=False,
    )
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


def append_event(
    conn: sqlite3.Connection,
    *,
    event_type: str,
    origin: str,
    payload: dict[str, Any] | None = None,
) -> AuditEntry:
    """Acrescenta um registro. Deve ser chamado dentro de `transaction(conn)`."""
    if not conn.in_transaction:
        raise RuntimeError("append_event deve ser chamado dentro de uma transação.")
    if not _EVENT_TYPE.match(event_type):
        raise ValueError(f"Tipo de evento inválido: {event_type!r} (use 'area.acao').")
    if not origin or len(origin) > 64:
        raise ValueError("Origem do evento é obrigatória (até 64 caracteres).")

    payload_json = canonical_json(payload or {})
    row = conn.execute("SELECT hash FROM audit_log ORDER BY id DESC LIMIT 1").fetchone()
    prev_hash = row[0] if row else GENESIS_HASH
    entry_uuid = str(uuid.uuid4())
    occurred_at = iso_now()
    digest = compute_hash(prev_hash, entry_uuid, occurred_at, event_type, origin, payload_json)
    cur = conn.execute(
        "INSERT INTO audit_log (uuid, occurred_at, event_type, origin, payload, prev_hash, hash) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        (entry_uuid, occurred_at, event_type, origin, payload_json, prev_hash, digest),
    )
    return AuditEntry(
        id=int(cur.lastrowid or 0),
        uuid=entry_uuid,
        occurred_at=occurred_at,
        event_type=event_type,
        origin=origin,
        payload=json.loads(payload_json),
        prev_hash=prev_hash,
        hash=digest,
    )


def verify_chain(conn: sqlite3.Connection) -> list[str]:
    """Recalcula a cadeia inteira. Lista vazia = nenhuma inconsistência encontrada."""
    problems: list[str] = []
    expected_prev = GENESIS_HASH
    for row in conn.execute(
        "SELECT id, uuid, occurred_at, event_type, origin, payload, prev_hash, hash "
        "FROM audit_log ORDER BY id"
    ):
        if row["prev_hash"] != expected_prev:
            problems.append(f"Registro {row['id']}: o elo com o registro anterior não confere.")
        recomputed = compute_hash(
            row["prev_hash"], row["uuid"], row["occurred_at"], row["event_type"], row["origin"], row["payload"]
        )
        if recomputed != row["hash"]:
            problems.append(f"Registro {row['id']}: o conteúdo não corresponde ao hash gravado.")
        expected_prev = row["hash"]
    return problems


def count_events(conn: sqlite3.Connection) -> int:
    return int(conn.execute("SELECT COUNT(*) FROM audit_log").fetchone()[0])


def recent_events(conn: sqlite3.Connection, limit: int = 50) -> list[AuditEntry]:
    rows = conn.execute(
        "SELECT id, uuid, occurred_at, event_type, origin, payload, prev_hash, hash "
        "FROM audit_log ORDER BY id DESC LIMIT ?",
        (limit,),
    ).fetchall()
    return [
        AuditEntry(
            id=r["id"],
            uuid=r["uuid"],
            occurred_at=r["occurred_at"],
            event_type=r["event_type"],
            origin=r["origin"],
            payload=json.loads(r["payload"]),
            prev_hash=r["prev_hash"],
            hash=r["hash"],
        )
        for r in rows
    ]


def find_events(conn: sqlite3.Connection, query: str, limit: int = 300) -> list[AuditEntry]:
    """Registros cujo tipo, origem ou conteúdo contém `query` (sem diferenciar maiúsculas)."""
    like = f"%{query.strip().lower()}%"
    rows = conn.execute(
        "SELECT id, uuid, occurred_at, event_type, origin, payload, prev_hash, hash FROM audit_log"
        " WHERE lower(event_type) LIKE ? OR lower(origin) LIKE ? OR lower(payload) LIKE ?"
        " ORDER BY id DESC LIMIT ?",
        (like, like, like, limit),
    ).fetchall()
    return [AuditEntry(r["id"], r["uuid"], r["occurred_at"], r["event_type"], r["origin"], json.loads(r["payload"]),
                       r["prev_hash"], r["hash"]) for r in rows]
