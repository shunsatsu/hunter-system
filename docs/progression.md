# Progressão (Fases 2 e 3)

Regras **implementadas hoje**. Decisões aprovadas: P1–P8 (2026-12-03), sobre o modelo do [ADR-0004](adr/0004-progressao-por-ledger-append-only.md).
Valores são **configuração** (tabelas `reward_rule`, `level_curve`, `progression_setting`), não código fixo.

## Fonte da verdade

- `xp_ledger` e `attribute_ledger` são **append-only** (triggers bloqueiam UPDATE/DELETE).
- Nível, XP por disciplina e atributos são **calculados** a partir dos ledgers; nada fica guardado como número editável.
- Cada lançamento tem `op_id UNIQUE`. Repetir a mesma operação (ex.: clique duplo, reenvio) **não concede de novo**.
- Cada lançamento guarda origem, referência, regra e versão usadas e o motivo, exibidos na tela **Histórico**.

## XP por atividade registrada (P1, P2)

| Regra (`code`) | Nome | XP | Atributos |
|---|---|---|---|
| `simple` | Atividade simples | 25 | Conhecimento +1 |
| `study_module` | Módulo de estudo | 50 | Conhecimento +2 |
| `exercise` | Exercício ou laboratório | 100 | Capacidade técnica +2, Resolução de problemas +2 |
| `assessment` | Avaliação relevante | 150 | Conhecimento +3, Raciocínio lógico +3 |
| `project` | Projeto ou desafio complexo | 250 | Capacidade técnica +5, Resolução de problemas +5 |

- **Teto diário** de XP manual: 500 (Configurações → Progressão; 0 = sem teto; máximo 10 000).
  - O teto vale para o **dia da atividade** (`occurred_on`).
  - Acima do teto, a atividade é salva e rende **só o XP que ainda cabe** (ex.: 350 usados + projeto de 250 → +150, marcada "Limitada pelo teto").
  - Atividade que rende 0 XP também **não rende atributos**.
- Data da atividade: de hoje até 7 dias atrás. Datas futuras são recusadas.

## Bônus (reconciliados após registrar ou estornar)

| Regra | Condição | Atributos |
|---|---|---|
| `daily_streak` ("Dia com atividade") | Pelo menos 1 atividade válida (não estornada, com XP) no dia — não exige dias seguidos | Disciplina +3, uma vez por dia |
| `new_discipline` | Primeira atividade válida numa disciplina | Adaptabilidade +5 |
| `skill_unlocked` (Fase 3) | Habilidade desbloqueada | Capacidade técnica +3 |
| `skill_mastered` (Fase 3) | Habilidade dominada | Conhecimento +3, Resolução de problemas +3 |

Se a atividade que justificou um bônus for estornada, o bônus recebe um lançamento **negativo** (nunca é apagado). Se depois voltar a valer, entra um lançamento novo com outro número de sequência no `op_id`.

## Curvas de nível (P3)

XP para ir do nível `n` ao `n+1` = `round(base × n^1.5)`.

| Escopo | Base | Nível 1→2 | 2→3 | 3→4 |
|---|---|---|---|---|
| Geral (personagem) | 100 | 100 | 283 | 520 |
| Disciplina | 50 | 50 | 141 | 260 |

O XP de uma atividade com disciplina conta **inteiro** nos dois: no nível geral e no da disciplina.

## Atributos (P4)

- Pontos vêm do `attribute_ledger`. Valor exibido = `10 + ⌊√pontos⌋` (retornos decrescentes).
- **Inteligência** é derivada: média (inteira) dos pontos de Conhecimento e Raciocínio lógico. Não recebe pontos diretos.
- Cada regra alimenta no máximo 2 atributos. São **indicadores de jogo**, não medições reais.

## Despertar (P5, P6)

Assistente de 7 etapas: nome, objetivos (curto/médio/longo prazo), áreas de interesse, autoavaliação 0–4 por disciplina, experiência prévia, disponibilidade semanal e resumo.
- Não concede XP. A autoavaliação é **linha de base autodeclarada**: aparece em Disciplinas e nunca conta como domínio, nível ou atributo.
- Concluir o primeiro Despertar concede o **Rank E** (`rank_history`). Refazer o Despertar atualiza o perfil sem mexer na progressão.

## Ranks (P6)

O Rank E vem do Despertar. Desde a Fase 3 o Rank D é obtido pelo exame de Reavaliação (regras em [learning.md](learning.md#reavaliação-l9)); os critérios do Rank C em diante dependem de fases futuras. XP sozinho nunca promove o rank.

## Catálogo (P7)

9 áreas e 81 disciplinas (`content/catalog.py`, gravadas pela migração 0002), mais disciplinas personalizadas (Disciplinas → Nova disciplina…). Os nomes precisam ser únicos dentro da área.

## Correções (P8)

Atividades **nunca são apagadas**. Histórico → Estornar selecionada… pede um motivo e:
1. marca a atividade como estornada (o trigger só permite isso uma vez);
2. lança XP e atributos negativos com `op_id` próprio;
3. reconcilia os bônus;
4. registra `activity.reversed` na auditoria.

## Eventos de auditoria

`awakening.completed`, `rank.achieved`, `activity.registered`, `level.increased`, `activity.reversed`, `catalog.discipline_added`, `progression.daily_cap_changed`.

## Limites conhecidos

- Nenhuma tela de balanceamento: mudar valores de XP, curvas ou mapeamento exige uma migração nova (versão nova da regra; a antiga permanece para auditoria).
- Histórico mostra os 200 registros mais recentes.
- Balanceamento a revisar depois de 2–3 semanas de uso real.
