# ADR-0004 — Progressão derivada de um ledger append-only

- **Status:** Aceita (2026-12-03) · Itens D5, D6, D7, D9

## Contexto
XP, nível, rank, atributos e estado das habilidades precisam ser transparentes ("por que recebi isso?"), à prova de duplicidade e sobreviver a mudanças de balanceamento sem perder histórico.

## Problema
Guardar o estado atual como números editáveis ou derivá-lo de um histórico?

## Alternativas consideradas
1. **Ledger append-only como fonte da verdade** + snapshots recalculáveis. Auditável, idempotente, permite trocar curva. Exige recálculo e cuidado com desempenho (mitigado por cache).
2. Estado atual em colunas (`character.xp`, `character.level`) + log opcional. Simples; histórico e estado podem divergir, e mudar a curva exige migrar dados.

## Decisão
Opção 1.
- `xp_ledger` com `op_id UNIQUE` determinístico (ex.: `mission:{uuid}:complete`); repetir a operação não concede de novo. Correções são **estornos**, nunca edição.
- Cada lançamento registra quantidade, disciplina (opcional), origem, regra usada, motivo, referência e data.
- Bônus de título é **lançamento separado**, citando a regra.
- **Nível calculado** a partir do XP total pela curva vigente. Curva inicial: XP para ir de `n` a `n+1` = `round(100 × n^1.5)`. Curvas são versionadas; trocar de curva recalcula o nível e não altera o ledger. Disciplinas têm curva própria (mais curta).
- **Atributos** via `attribute_ledger`; cada tipo de atividade alimenta no máximo 1–2 atributos (tabela configurável), com retornos decrescentes. "Inteligência" = agregado de Conhecimento e Raciocínio lógico. Exibidos como indicadores de jogo, não medições reais.
- **Níveis de evidência** 0–4 (autodeclarado, questionário, exercício, projeto/laboratório, avaliação prática validada) condicionam desbloqueio/domínio de habilidades e ranks.
- **Ranks** por critérios configuráveis; nível do personagem é só pré-requisito. Tabela inicial:
  - E: Despertar concluído.
  - D: 5 habilidades desbloqueadas com evidência ≥2 e 1 projeto ou laboratório.
  - C: 2 disciplinas nível ≥5, 3 habilidades dominadas (evidência ≥3) e 1 Dungeon.
  - B: 1 Boss Challenge e 10 habilidades dominadas em ≥3 áreas.
  - A/S: a definir.
- Reprovação em Reavaliação não remove nada.

## Justificativa
Atende integridade, auditoria, transparência e configurabilidade com um único mecanismo; o protótipo confirmou `UNIQUE` e trigger append-only no SQLite.

## Consequências
- Snapshots (`character_snapshot`, `discipline_progress`) precisam de rotina de verificação/recálculo.
- Balanceamento deve ser revisado após 2–3 semanas de uso real.

## Revisão futura
Valores de XP, curva e critérios de rank são configuração, não arquitetura; mudar o *modelo* (abandonar o ledger) exige novo ADR.

## Nota de implementação (Fase 2, 2026-12-04)
Decisões P1–P8 aprovadas e implementadas na migração 0002; detalhes em [docs/progression.md](../progression.md). Diferenças em relação ao texto acima:
- Ainda **não existem** `character_snapshot` nem `discipline_progress`: com o volume atual, nível e atributos são recalculados direto dos ledgers. O cache entra só se o desempenho exigir.
- Teto diário de XP manual (P2): a atividade acima do teto rende **parcialmente** o XP que cabe; com 0 XP, não rende atributos.
- Curva de disciplina: base 50 (`50 × n^1.5`).
- Rank E é o único obtido nesta fase; os demais critérios aparecem com a fase em que ficam disponíveis.

## Nota de implementação (Fase 3, 2026-12-04)
Decisões L1–L10; detalhes em [docs/learning.md](../learning.md).
- Todo XP da aprendizagem passa por `award_activity` (o mesmo caminho e teto diário das atividades manuais), com IDs determinísticos (uuid5) para conceder uma única vez.
- Estados de habilidade não são gravados: são derivados de evidências, eventos de estudo e tentativas. Os bônus `skill_unlocked` e `skill_mastered` são reconciliados como os demais (lançamento negativo se o estado cair).
- Rank D passa a ser obtido pelo exame de Reavaliação, que não concede XP.
