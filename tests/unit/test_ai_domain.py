from dataclasses import replace

import pytest

from hunter_system.ai import prompts
from hunter_system.bootstrap.credentials import CredentialError, MemoryCredentialStore
from hunter_system.domain import ai as rules


# ------------------------------------------------------------------ configuração e endereço
def test_default_config_is_off_and_valid() -> None:
    config = rules.AIConfig()
    assert not config.enabled and config.problems() == []


def test_presets_are_valid_and_local() -> None:
    for provider in ("lmstudio", "ollama"):
        config = rules.preset(provider)
        assert config.problems() == [] and rules.is_local(config.endpoint) and not rules.needs_consent(config)
    assert rules.preset("lmstudio").model == "qwen/qwen3-4b-2507"
    assert rules.preset("lmstudio").endpoint == "http://localhost:1234/v1"


@pytest.mark.parametrize("endpoint, ok", [
    ("http://localhost:1234/v1", True),
    ("http://127.0.0.1:11434/v1", True),
    ("http://[::1]:8080/v1", True),
    ("https://api.example.com/v1", True),
    ("http://api.example.com/v1", False),  # externo sem TLS
    ("http://192.168.0.10:1234/v1", False),  # rede local não é "esta máquina"
    ("https://user:pass@api.example.com/v1", False),  # credencial na URL
    ("https://api.example.com/v1?key=abc", False),  # chave na query
    ("ftp://localhost/v1", False),
    ("localhost:1234", False),
])
def test_endpoint_policy(endpoint: str, ok: bool) -> None:
    assert (rules.endpoint_problem(endpoint) is None) is ok


def test_external_endpoint_needs_consent_per_host() -> None:
    config = replace(rules.preset("openai_compat"), model="gpt-x")
    assert rules.needs_consent(config)
    granted = replace(config, consented_hosts=(rules.host_key(config.endpoint),))
    assert rules.host_key(config.endpoint) == "api.openai.com:443" and not rules.needs_consent(granted)
    moved = replace(granted, endpoint="https://outro.example.com/v1")
    assert rules.needs_consent(moved)  # consentimento não migra para outro endereço


def test_limits_are_enforced() -> None:
    base = rules.preset("lmstudio")
    assert replace(base, timeout_s=1).problems()
    assert replace(base, daily_requests=0).problems()
    assert replace(base, temperature=3.0).problems()
    assert replace(base, connection="always").problems()
    assert replace(base, model=" ").problems()
    assert replace(base, provider="skynet").problems()
    with pytest.raises(ValueError):
        replace(base, max_tokens=10).validated()


# ------------------------------------------------------------------ respostas
def test_extract_json_handles_think_blocks_and_fences() -> None:
    text = '<think>raciocínio {"x": 0}</think>\nAqui está:\n```json\n{"items": [{"title": "A"}]}\n```\nfim'
    assert rules.extract_json(text) == {"items": [{"title": "A"}]}
    assert rules.extract_json('prefixo {"a": 1} sufixo') == {"a": 1}
    with pytest.raises(rules.InvalidAIOutput):
        rules.extract_json("sem json nenhum")
    with pytest.raises(rules.InvalidAIOutput):
        rules.extract_json("{quebrado: }")


def test_validate_quiz() -> None:
    good = {"questions": [{"prompt": "2+2?", "options": ["3", "4"], "correct_index": 1, "explanation": "soma"}]}
    assert rules.validate_quiz(good)["questions"][0]["correct_index"] == 1
    for bad in (
        {"questions": []},
        {"questions": [{"prompt": "x", "options": ["só uma"], "correct_index": 0}]},
        {"questions": [{"prompt": "x", "options": ["a", "A"], "correct_index": 0}]},
        {"questions": [{"prompt": "x", "options": ["a", "b"], "correct_index": 2}]},
        {"questions": [{"prompt": "x", "options": ["a", "b"], "correct_index": True}]},
        {"questions": [{"prompt": "", "options": ["a", "b"], "correct_index": 0}]},
        [],
    ):
        with pytest.raises(rules.InvalidAIOutput):
            rules.validate_quiz(bad)


def test_validate_other_formats() -> None:
    ex = rules.validate_exercise({"title": "T", "statement": "Faça", "hints": ["h1", " "], "expected": ""})
    assert ex["hints"] == ["h1"]
    ev = rules.validate_evaluation({"summary": "ok", "strengths": [], "gaps": ["x"], "suggested_level": 2})
    assert ev["suggested_level"] == 2
    with pytest.raises(rules.InvalidAIOutput):
        rules.validate_evaluation({"summary": "ok", "suggested_level": 5})
    rec = rules.validate_recommendations({"items": [{"title": "Revisar", "reason": "lacuna"}]})
    assert rec["items"][0]["title"] == "Revisar"
    with pytest.raises(rules.InvalidAIOutput):
        rules.validate_recommendations({"items": [{"reason": "sem título"}]})


def test_prompts_carry_limits_and_minimal_context() -> None:
    skill = {"name": "Listas", "discipline": "Python", "description": "Coleções"}
    messages = prompts.build("quiz", "", skill, questions=4)
    assert messages[0]["role"] == "system" and "não concede XP" in messages[0]["content"]
    assert "Listas" in messages[1]["content"] and "4 perguntas" in messages[1]["content"]
    with pytest.raises(ValueError):
        prompts.build("hack", "", None)


# ------------------------------------------------------------------ credenciais
def test_memory_credential_store() -> None:
    store = MemoryCredentialStore()
    assert store.get("openai_compat") is None
    store.set("openai_compat", "sk-test")
    assert store.get("openai_compat") == "sk-test"
    assert store.delete("openai_compat") and not store.delete("openai_compat")
    with pytest.raises(CredentialError):
        store.set("openai_compat", "")
    with pytest.raises(CredentialError):
        store.get("../etc")
