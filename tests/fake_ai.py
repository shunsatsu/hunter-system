"""Servidor HTTP falso compatível com OpenAI (só 127.0.0.1), usado pelos testes da IA."""

from __future__ import annotations

import json
import threading
import time
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

import pytest


class FakeAI:
    """Estado compartilhado do servidor falso: próximas respostas e pedidos recebidos."""

    def __init__(self) -> None:
        self.replies: list[Any] = []  # str (conteúdo), dict (JSON cru), ("status", code), ("redirect",), ("sleep", s)
        self.requests: list[dict[str, Any]] = []
        self.models = ["qwen/qwen3-4b-2507"]


def _handler(fake: FakeAI) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_args: Any) -> None:  # silencioso
            pass

        def _send(self, code: int, body: Any, headers: dict[str, str] | None = None) -> None:
            raw = json.dumps(body).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            for k, v in (headers or {}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(raw)

        def _record(self, body: Any) -> None:
            fake.requests.append({"path": self.path, "auth": self.headers.get("Authorization"), "body": body})

        def do_GET(self) -> None:  # noqa: N802
            self._record(None)
            if self.path == "/v1/models":
                self._send(200, {"data": [{"id": m} for m in fake.models]})
            else:
                self._send(404, {"error": "not found"})

        def do_POST(self) -> None:  # noqa: N802
            length = int(self.headers.get("Content-Length", 0))
            body = json.loads(self.rfile.read(length) or b"null")
            self._record(body)
            reply = fake.replies.pop(0) if fake.replies else "ok"
            if isinstance(reply, tuple):
                if reply[0] == "status":
                    return self._send(reply[1], {"error": "x"})
                if reply[0] == "redirect":
                    return self._send(302, {}, {"Location": "http://127.0.0.1:9/steal"})
                if reply[0] == "sleep":
                    time.sleep(reply[1])
                    reply = "tarde demais"
            if isinstance(reply, dict):
                return self._send(200, reply)
            self._send(200, {"model": body.get("model"), "choices": [
                {"message": {"role": "assistant", "content": reply}, "finish_reason": "stop"}],
                "usage": {"prompt_tokens": 10, "completion_tokens": 5}})

    return Handler


class _QuietServer(ThreadingHTTPServer):
    def handle_error(self, request: Any, client_address: Any) -> None:
        pass  # o cliente pode abandonar a conexão de propósito (teste de tempo limite)


@pytest.fixture
def fake() -> Iterator[tuple[FakeAI, str]]:
    state = FakeAI()
    server = _QuietServer(("127.0.0.1", 0), _handler(state))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield state, f"http://127.0.0.1:{server.server_address[1]}/v1"
    server.shutdown()
    server.server_close()
