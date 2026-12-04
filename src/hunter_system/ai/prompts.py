"""Mensagens enviadas à IA (pt-BR). Só contexto mínimo: nada de nome, metas pessoais ou arquivos."""

from __future__ import annotations

SYSTEM = (
    "Você é o tutor do SYSTEM, um aplicativo de estudo de Tecnologia da Informação. Responda em português do "
    "Brasil, de forma correta, didática e objetiva. Limites: você não concede XP, não desbloqueia habilidades, "
    "não altera ranks, não executa comandos e não afirma ter verificado algo que não verificou. Suas respostas "
    "são sugestões que o usuário revisa. Se não souber, diga que não sabe."
)

JSON_RULE = "Responda SOMENTE com um objeto JSON válido, sem texto antes ou depois, no formato: "

FORMATS = {
    "exercise": '{"title": str, "statement": str, "hints": [str], "expected": str}',
    "quiz": '{"questions": [{"prompt": str, "options": [str, ...2 a 6], "correct_index": int, "explanation": str}]}',
    "evaluate": '{"summary": str, "strengths": [str], "gaps": [str], "suggested_level": int de 0 a 3}',
    "recommend": '{"items": [{"title": str, "reason": str}]}',
    "interview": '{"items": [{"title": "pergunta de entrevista", "reason": "o que um bom candidato deveria abordar"}]}',
}


def skill_context(skill: dict[str, str] | None) -> str:
    if not skill:
        return ""
    parts = [f"Habilidade: {skill['name']} (disciplina {skill['discipline']})"]
    if skill.get("description"):
        parts.append(f"Descrição: {skill['description']}")
    return "\n".join(parts)


def build(task: str, text: str, skill: dict[str, str] | None, facts: dict[str, object] | None = None,
          questions: int = 3) -> list[dict[str, str]]:
    ctx = skill_context(skill)
    if task == "explain":
        user = f"{ctx}\n\nExplique de forma clara, com um exemplo curto:\n{text}".strip()
    elif task == "exercise":
        user = f"{ctx}\n\nCrie UM exercício prático para essa habilidade. {text}\n{JSON_RULE}{FORMATS['exercise']}"
    elif task == "quiz":
        user = (f"{ctx}\n\nCrie {questions} perguntas de múltipla escolha, com uma única correta cada e explicação. "
                f"{text}\n{JSON_RULE}{FORMATS['quiz']}")
    elif task == "evaluate":
        user = (f"{ctx}\n\nAvalie a resposta/evidência abaixo. Nível sugerido: 0 = insuficiente, 1 = noções, "
                f"2 = aplica com orientação, 3 = aplica com autonomia. Você não está validando: é uma opinião.\n"
                f"---\n{text}\n---\n{JSON_RULE}{FORMATS['evaluate']}")
    elif task == "recommend":
        summary = "\n".join(f"- {k}: {v}" for k, v in (facts or {}).items())
        user = (f"Resumo do progresso (números agregados):\n{summary}\n\n{text}\nSugira até 5 próximos passos de "
                f"estudo, revisão ou projeto.\n{JSON_RULE}{FORMATS['recommend']}")
    elif task == "interview":
        user = f"{ctx}\n\nSimule uma entrevista técnica: proponha 5 perguntas. {text}\n{JSON_RULE}{FORMATS['interview']}"
    else:
        raise ValueError(f"Tarefa de IA desconhecida: {task}")
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]
