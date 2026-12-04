"""Adaptadores de provedores de IA (ADR-0008).

Um único adaptador cobre LM Studio, Ollama (rota /v1) e APIs externas compatíveis com OpenAI,
usando só a biblioteca padrão (`urllib`). Regras de segurança do cliente HTTP:
- sem redirecionamentos (a chave nunca é reenviada para outro servidor);
- resposta limitada a 2 MB;
- timeout sempre definido;
- a chave só vai no cabeçalho Authorization e nunca aparece em mensagens de erro ou log.
"""

from __future__ import annotations

import json
import socket
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Protocol
from urllib.parse import urlparse

MAX_RESPONSE_BYTES = 2 * 1024 * 1024


class AIProviderError(RuntimeError):
    """Falha de comunicação com o provedor, com mensagem compreensível."""


@dataclass(frozen=True)
class ChatReply:
    text: str
    model: str
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    duration_ms: int = 0
    raw_finish: str | None = None
    extra: dict[str, Any] = field(default_factory=dict)


class AIProvider(Protocol):
    def list_models(self) -> list[str]: ...
    def chat(self, messages: list[dict[str, str]], *, max_tokens: int, temperature: float) -> ChatReply: ...
    def unload(self) -> str: ...


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: ANN001, ANN201, PLR0913
        raise AIProviderError("O servidor de IA tentou redirecionar a requisição; por segurança ela foi bloqueada.")


_OPENER = urllib.request.build_opener(_NoRedirect)


class OpenAICompatibleProvider:
    def __init__(self, endpoint: str, model: str, *, api_key: str | None = None, timeout_s: int = 120,
                 flavor: str = "openai_compat", unload_after_s: int = 0) -> None:
        self.endpoint = endpoint.rstrip("/")
        self.model = model
        self._api_key = api_key
        self.timeout_s = timeout_s
        self.flavor = flavor
        self.unload_after_s = unload_after_s

    # ------------------------------------------------------------------ HTTP
    def _request(self, method: str, url: str, body: dict[str, Any] | None = None) -> Any:
        data = json.dumps(body).encode("utf-8") if body is not None else None
        req = urllib.request.Request(url, data=data, method=method)
        req.add_header("Accept", "application/json")
        if data is not None:
            req.add_header("Content-Type", "application/json")
        if self._api_key:
            req.add_header("Authorization", f"Bearer {self._api_key}")
        try:
            with _OPENER.open(req, timeout=self.timeout_s) as resp:
                raw = resp.read(MAX_RESPONSE_BYTES + 1)
        except AIProviderError:
            raise
        except urllib.error.HTTPError as exc:
            if exc.code in (401, 403):
                raise AIProviderError("O provedor recusou a chave de acesso (401/403). Confira a chave salva.") from None
            if exc.code == 404:
                raise AIProviderError("Endereço ou modelo não encontrado no provedor (404).") from None
            if exc.code == 429:
                raise AIProviderError("O provedor limitou as requisições (429). Tente mais tarde.") from None
            raise AIProviderError(f"O provedor respondeu com erro HTTP {exc.code}.") from None
        except (TimeoutError, socket.timeout):
            raise AIProviderError(f"O provedor não respondeu em {self.timeout_s} s (tempo limite).") from None
        except urllib.error.URLError as exc:
            reason = exc.reason
            if isinstance(reason, (TimeoutError, socket.timeout)):
                raise AIProviderError(f"O provedor não respondeu em {self.timeout_s} s (tempo limite).") from None
            host = urlparse(url).netloc
            raise AIProviderError(
                f"Não foi possível conectar a {host}. O servidor de IA está aberto (ex.: LM Studio com o servidor "
                "local ligado)?") from None
        except OSError as exc:
            raise AIProviderError(f"Falha de rede ao falar com o provedor: {exc.__class__.__name__}.") from None
        if len(raw) > MAX_RESPONSE_BYTES:
            raise AIProviderError("A resposta do provedor passou do limite de 2 MB e foi descartada.")
        try:
            return json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise AIProviderError("O provedor devolveu algo que não é JSON.") from None

    # ------------------------------------------------------------------ API
    def list_models(self) -> list[str]:
        data = self._request("GET", f"{self.endpoint}/models")
        items = data.get("data") if isinstance(data, dict) else None
        if not isinstance(items, list):
            raise AIProviderError("Resposta inesperada ao listar modelos.")
        return [str(m.get("id")) for m in items if isinstance(m, dict) and m.get("id")]

    def chat(self, messages: list[dict[str, str]], *, max_tokens: int, temperature: float) -> ChatReply:
        body: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "stream": False,
        }
        if self.flavor == "lmstudio" and self.unload_after_s > 0:
            body["ttl"] = self.unload_after_s  # LM Studio: descarrega o modelo após N s ocioso (JIT)
        started = time.monotonic()
        data = self._request("POST", f"{self.endpoint}/chat/completions", body)
        elapsed = int((time.monotonic() - started) * 1000)
        try:
            choice = data["choices"][0]
            text = choice["message"]["content"]
        except (KeyError, IndexError, TypeError):
            raise AIProviderError("Resposta inesperada do provedor (sem 'choices').") from None
        if not isinstance(text, str):
            raise AIProviderError("O provedor devolveu uma resposta vazia.")
        usage = data.get("usage") if isinstance(data.get("usage"), dict) else {}
        return ChatReply(text, str(data.get("model") or self.model), usage.get("prompt_tokens"),
                         usage.get("completion_tokens"), elapsed, choice.get("finish_reason"))

    def unload(self) -> str:
        """Pede para liberar a memória da GPU, quando o provedor oferece isso por HTTP."""
        if self.flavor == "ollama":
            root = self.endpoint[: -len("/v1")] if self.endpoint.endswith("/v1") else self.endpoint
            self._request("POST", f"{root}/api/generate", {"model": self.model, "keep_alive": 0})
            return "Pedido de descarga enviado ao Ollama (keep_alive=0)."
        if self.flavor == "lmstudio":
            return ("O LM Studio descarrega o modelo sozinho após o tempo ocioso configurado (TTL). "
                    "Para liberar já, use 'Eject' no LM Studio ou 'lms unload'.")
        return "Provedor remoto: nada fica carregado nesta máquina."


class NullProvider:
    """IA desligada: qualquer uso é um erro explicado (o app nunca depende da IA)."""

    def list_models(self) -> list[str]:
        raise AIProviderError("A IA está desligada nas configurações.")

    def chat(self, messages: list[dict[str, str]], *, max_tokens: int, temperature: float) -> ChatReply:
        raise AIProviderError("A IA está desligada nas configurações.")

    def unload(self) -> str:
        return "A IA está desligada."
