"""Agente de IA opcional (Fase 6): configuração, política de segurança e validação das respostas.

Regras puras (sem rede, sem banco, sem Qt):
- a IA começa **desligada**; o app funciona inteiro sem ela;
- endpoint fora desta máquina exige consentimento explícito para aquele endereço;
- a resposta da IA é só texto/JSON: é validada aqui e vira, no máximo, uma *sugestão* que o
  usuário revisa; quem grava qualquer coisa é sempre o serviço de regras de negócio.
"""

from __future__ import annotations

import ipaddress
import json
import re
from dataclasses import dataclass, field, replace
from typing import Any
from urllib.parse import urlparse

PROVIDERS: tuple[str, ...] = ("off", "lmstudio", "ollama", "openai_compat")
TASKS: tuple[str, ...] = ("explain", "exercise", "quiz", "evaluate", "recommend", "interview")
CONNECTION_MODES: tuple[str, ...] = ("on_demand", "keep_session")

PRESETS: dict[str, tuple[str, str]] = {
    "lmstudio": ("http://localhost:1234/v1", "qwen/qwen3-4b-2507"),
    "ollama": ("http://localhost:11434/v1", "qwen3:4b"),
    "openai_compat": ("https://api.openai.com/v1", ""),
}

LIMITS = {
    "timeout_s": (5, 600),
    "max_tokens": (64, 8192),
    "daily_requests": (1, 1000),
    "max_input_chars": (200, 20000),
    "unload_after_s": (0, 3600),
}


@dataclass(frozen=True)
class AIConfig:
    provider: str = "off"
    endpoint: str = ""
    model: str = ""
    timeout_s: int = 120
    max_tokens: int = 1200
    temperature: float = 0.4
    daily_requests: int = 50
    max_input_chars: int = 4000
    # Comportamento de conexão: "on_demand" conecta só ao pedir; "keep_session" deixa o app
    # considerar o provedor conectado até você desconectar.
    connection: str = "on_demand"
    # Pede ao servidor local para descarregar o modelo após N s sem uso (0 = padrão do servidor).
    unload_after_s: int = 300
    # Endereços externos com consentimento (host:porta). Locais não precisam.
    consented_hosts: tuple[str, ...] = field(default_factory=tuple)

    @property
    def enabled(self) -> bool:
        return self.provider != "off"

    def problems(self) -> list[str]:
        found: list[str] = []
        if self.provider not in PROVIDERS:
            found.append("Provedor de IA inválido.")
        if self.connection not in CONNECTION_MODES:
            found.append("Comportamento de conexão inválido.")
        for name, (lo, hi) in LIMITS.items():
            value = getattr(self, name)
            if type(value) is not int or not lo <= value <= hi:
                found.append(f"'{name}' deve ficar entre {lo} e {hi}.")
        if not isinstance(self.temperature, (int, float)) or not 0 <= self.temperature <= 1.5:
            found.append("A temperatura deve ficar entre 0 e 1,5.")
        if self.enabled:
            if endpoint_problem(self.endpoint):
                found.append(endpoint_problem(self.endpoint) or "")
            if not self.model.strip():
                found.append("Informe o modelo.")
        return found

    def validated(self) -> AIConfig:
        found = self.problems()
        if found:
            raise ValueError(" ".join(found))
        return self


def preset(provider: str, base: AIConfig | None = None) -> AIConfig:
    base = base or AIConfig()
    if provider not in PROVIDERS:
        raise ValueError("Provedor de IA inválido.")
    endpoint, model = PRESETS.get(provider, ("", ""))
    return replace(base, provider=provider, endpoint=endpoint, model=model)


def endpoint_problem(endpoint: str) -> str | None:
    try:
        parts = urlparse(endpoint.strip())
    except ValueError:
        return "Endereço inválido."
    if parts.scheme not in ("http", "https") or not parts.hostname:
        return "O endereço deve começar com http:// ou https:// e ter um servidor."
    if parts.username or parts.password:
        return "Não coloque usuário ou senha no endereço; use o campo de chave (Gerenciador de Credenciais)."
    if parts.query or parts.fragment:
        return "O endereço não pode ter parâmetros (?…) nem âncora (#…)."
    if parts.scheme == "http" and not is_local(endpoint):
        return "Endereços externos precisam de https://."
    return None


def host_key(endpoint: str) -> str:
    parts = urlparse(endpoint.strip())
    port = parts.port or (443 if parts.scheme == "https" else 80)
    return f"{(parts.hostname or '').lower()}:{port}"


def is_local(endpoint: str) -> bool:
    """Só esta máquina conta como local (localhost, 127.0.0.0/8, ::1)."""
    host = (urlparse(endpoint.strip()).hostname or "").lower()
    if host == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def needs_consent(config: AIConfig) -> bool:
    """Endpoint externo sem consentimento registrado para aquele host."""
    return config.enabled and not is_local(config.endpoint) and host_key(config.endpoint) not in config.consented_hosts


# ------------------------------------------------------------------ respostas
_THINK = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)
_FENCE = re.compile(r"```(?:json)?\s*(.*?)```", re.DOTALL | re.IGNORECASE)


class InvalidAIOutput(ValueError):
    """A resposta da IA não segue o formato pedido; é descartada."""


def clean_text(text: str) -> str:
    return _THINK.sub("", text or "").strip()


def extract_json(text: str) -> Any:
    """Acha o objeto JSON na resposta (aceita bloco ```json``` e texto em volta)."""
    text = clean_text(text)
    candidates = [m.group(1) for m in _FENCE.finditer(text)] + [text]
    for candidate in candidates:
        start, end = candidate.find("{"), candidate.rfind("}")
        if start >= 0 and end > start:
            try:
                return json.loads(candidate[start:end + 1])
            except json.JSONDecodeError:
                continue
    raise InvalidAIOutput("A resposta da IA não trouxe um JSON válido.")


def _text(value: Any, name: str, max_len: int = 2000, *, required: bool = True) -> str:
    if not isinstance(value, str) or (required and not value.strip()):
        raise InvalidAIOutput(f"Campo '{name}' ausente ou inválido.")
    return value.strip()[:max_len]


def _texts(value: Any, name: str, max_items: int = 10, max_len: int = 500) -> list[str]:
    if value is None:
        return []
    if not isinstance(value, list) or not all(isinstance(x, str) for x in value):
        raise InvalidAIOutput(f"Campo '{name}' deveria ser uma lista de textos.")
    return [x.strip()[:max_len] for x in value if x.strip()][:max_items]


def validate_exercise(data: Any) -> dict[str, Any]:
    if not isinstance(data, dict):
        raise InvalidAIOutput("Formato inesperado.")
    return {
        "title": _text(data.get("title"), "title", 120),
        "statement": _text(data.get("statement"), "statement", 3000),
        "hints": _texts(data.get("hints"), "hints", 5),
        "expected": _text(data.get("expected", ""), "expected", 1500, required=False),
    }


def validate_quiz(data: Any, max_questions: int = 10) -> dict[str, Any]:
    if not isinstance(data, dict) or not isinstance(data.get("questions"), list) or not data["questions"]:
        raise InvalidAIOutput("O questionário veio sem perguntas.")
    questions = []
    for i, q in enumerate(data["questions"][:max_questions], start=1):
        if not isinstance(q, dict):
            raise InvalidAIOutput(f"Pergunta {i} em formato inesperado.")
        options = _texts(q.get("options"), f"options[{i}]", 6, 300)
        if len(options) < 2:
            raise InvalidAIOutput(f"A pergunta {i} precisa de 2 a 6 opções.")
        if len(set(o.lower() for o in options)) != len(options):
            raise InvalidAIOutput(f"A pergunta {i} tem opções repetidas.")
        index = q.get("correct_index")
        if type(index) is not int or not 0 <= index < len(options):
            raise InvalidAIOutput(f"A pergunta {i} tem índice de resposta correta inválido.")
        questions.append({
            "prompt": _text(q.get("prompt"), f"prompt[{i}]", 500),
            "options": options,
            "correct_index": index,
            "explanation": _text(q.get("explanation", ""), f"explanation[{i}]", 800, required=False),
        })
    return {"questions": questions}


def validate_evaluation(data: Any) -> dict[str, Any]:
    if not isinstance(data, dict):
        raise InvalidAIOutput("Formato inesperado.")
    level = data.get("suggested_level")
    if type(level) is not int or not 0 <= level <= 3:
        raise InvalidAIOutput("Nível sugerido deve ser um inteiro de 0 a 3.")
    return {
        "summary": _text(data.get("summary"), "summary", 2000),
        "strengths": _texts(data.get("strengths"), "strengths"),
        "gaps": _texts(data.get("gaps"), "gaps"),
        "suggested_level": level,
    }


def validate_recommendations(data: Any) -> dict[str, Any]:
    if not isinstance(data, dict) or not isinstance(data.get("items"), list) or not data["items"]:
        raise InvalidAIOutput("Nenhuma recomendação na resposta.")
    items = []
    for i, it in enumerate(data["items"][:8], start=1):
        if not isinstance(it, dict):
            raise InvalidAIOutput(f"Recomendação {i} em formato inesperado.")
        items.append({"title": _text(it.get("title"), f"title[{i}]", 160),
                      "reason": _text(it.get("reason", ""), f"reason[{i}]", 600, required=False)})
    return {"items": items}


VALIDATORS = {
    "exercise": validate_exercise,
    "quiz": validate_quiz,
    "evaluate": validate_evaluation,
    "recommend": validate_recommendations,
    "interview": validate_recommendations,
}
