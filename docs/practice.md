# Prática e gamificação (Fase 4)

Missões (diárias, principais, secundárias, especiais e ocultas), Dungeons, Boss Challenges, projetos,
cursos/certificações, anexos, conquistas, títulos, inventário e eventos.
Código: `domain/missions.py`, `content/practice_seed.py`, `persistence/migrations/m0004_practice.py`,
`persistence/practice_repo.py`, `services/practice_service.py`, `ui/controllers/practice.py`,
`ui/pages/missions_page.py`, `projects_page.py`, `collection_page.py`, `ui/dialogs/practice_dialogs.py`.

## Princípios

- **Um único caminho de XP.** Toda recompensa passa por `award_activity` (mesmas regras de XP, limite diário,
  idempotência por `request_id`). O identificador da operação é derivado do objeto (`stable_id("mission", uuid)`,
  `stable_id("course", uuid)`…), então concluir duas vezes nunca paga duas vezes.
- **Prática gera evidência.** Concluir Dungeon registra evidência de laboratório; Boss e projetos, de projeto;
  missões principais/especiais, de exercício — nas habilidades ligadas que não estejam bloqueadas
  (as bloqueadas aparecem na mensagem como "sem evidência").
- **Nada é apagado.** Missões e projetos são arquivados; eventos de missão, etapas, conquistas, títulos e itens são
  append-only (triggers). Uma missão encerrada só pode virar "arquivada".
- **Sem monetização.** Não há moeda, loja, loot box nem item pago. Itens e títulos são **cosméticos**.

## Decisões (M1–M10)

| # | Decisão |
|---|---|
| M1 | Critérios de requisito, descoberta, conquista, título e evento são **dados** (`[{"fact": …, "min": n}]`), avaliados por `domain/missions.py`. |
| M2 | Diárias são sorteadas de forma determinística por dia (SHA-256 da data + código), nascem "aceitas" e **expiram sem penalidade** no dia seguinte. Quantidade: 0–5 (padrão 3). |
| M3 | Missões ocultas são descobertas pelo comportamento (ex.: 3 laboratórios, 10 dias de estudo, 3 áreas ativas) e podem ser **desligadas** nas Configurações. O motivo da descoberta fica gravado. |
| M4 | O Boss usa **autoavaliação por rubrica** (raciocínio, conhecimento, execução, qualidade; 1–5). Aprova com média ≥ 3 e nenhum critério < 2. Reprovar guarda o relatório e não muda estado nem XP. Limitação honesta: a nota não é conferida por terceiros; a Fase 6 pode oferecer uma segunda opinião da IA, sem poder de aprovar. |
| M5 | Títulos são cosméticos e não dão bônus de XP. |
| M6 | Conquistas nunca são revogadas (mesmo se a atividade que as gerou for estornada). |
| M7 | Catálogos (modelos de missão, itens, conquistas, títulos, eventos) ficam no código; o banco guarda só instâncias e desbloqueios. Modelos de missão são copiados para `mission_template` na migração para que missões antigas continuem legíveis. |
| M8 | Um evento por período (semanal por padrão; quinzenal ou desligado). Objetivos medidos só com atividades dentro do período. Expira sem penalidade. |
| M9 | Anexos seguem a ADR-0005: cópia para `data\attachments\<sha[:2]>\<sha256><ext>`, deduplicada por hash; o original nunca é alterado. Limites: 50 MB por arquivo, 10 arquivos por operação. Entram no backup. |
| M10 | Evidência vinda de missão é gravada com `source='user'` e `source_ref='mission:<uuid>'` (a restrição CHECK da Fase 3 não aceita outra origem e não foi alterada). |

## Missões

| Tipo | Quem cria | XP (regra) | Relatório | Evidência |
|---|---|---|---|---|
| Diária | Sorteio do dia | 25 (simple) | não | — |
| Principal | Catálogo / você | 250 (project) | sim | exercício |
| Secundária | Catálogo / você | 100 (exercise) | não | — |
| Especial | Desbloqueada por critério | 250 | sim | exercício |
| Oculta | Descoberta | 100 | não | — |
| Dungeon | Catálogo | 100 | sim | laboratório |
| Boss | Catálogo | 250 | sim + rubrica | projeto |

Estados: disponível → aceita → em andamento (primeira etapa marcada) → concluída; também cancelada (com motivo),
expirada (diárias) e arquivada. "Bloqueada" é só um estado exibido: requisitos não cumpridos.
Concluir exige todas as etapas marcadas, relatório de ≥ 20 caracteres quando aplicável, link `http(s)` opcional
e, nas diárias com verificação, a atividade real de hoje (estudo, revisão, questionário, exercício, registro,
duas disciplinas).

Catálogo inicial (original): 8 diárias, 6 principais, 5 secundárias, 4 especiais, 5 ocultas, 7 Dungeons e 4 Boss.
Ex.: a Dungeon "Cripta das Permissões" exige 4 habilidades de Linux desbloqueadas; o Boss "Senhor das Falhas"
exige 2 Dungeons e 9 habilidades de Linux.

## Ranks

A partir desta fase: **Rank C** exige pelo menos 1 Dungeon concluída; **Rank B**, pelo menos 1 Boss
(`rank_facts` conta as missões concluídas por tipo).

## Projetos e cursos

- **Projeto:** nome, descrição, tecnologias, objetivos, competências, repositório, documentação, habilidades,
  etapas e anexos. Estados: planejado ↔ ativo → concluído; qualquer um → arquivado (definitivo).
  Concluir exige todas as etapas e um resumo da entrega; paga 250 XP uma vez e registra evidência de projeto.
- **Curso/certificação:** curso livre, certificado de conclusão, credencial prática ou certificação oficial.
  Concluído paga 50 XP (study_module) uma vez, com data de hoje. Certificado **não** desbloqueia habilidade sozinho.
  Depois de concluído, não volta para outra situação.

## Coleção

14 conquistas, 8 títulos e 27 itens (insígnias, emblemas, molduras e temas, de comum a lendário).
Espaços equipáveis: título, insígnia (insígnia ou emblema), moldura, tema. O título e a insígnia aparecem
no Personagem; a moldura sublinha o nome. (O tema equipado passa a colorir a interface na Fase 5.)

## Troféus (v0.7.0)

Guia **Troféus** (grupo Personagem). Os troféus são gerados do conteúdo que vem com o app
(`content/trophies.py`) — 1.072 no total, de 10 a 27 por disciplina:

| Tipo | Metal | Como obter |
|---|---|---|
| Tópico do guia (5–8 por disciplina) | Bronze | somar **60 min** em atividades marcadas com o tópico (campo **Tópico do guia** ao registrar atividade; atividade sem duração conta 0 min; atividade estornada não conta) |
| Laboratório (1–5 por disciplina) | Prata | ser aprovado no laboratório |
| Habilidade (só Python, Linux, Redes, Git e SQL) | Ouro | a habilidade chegar a **dominada** |
| Nível 5 / 10 / 20 da disciplina | Prata / Ouro / Platina | nível da disciplina pela curva de XP |
| Mestre | Platina | todos os outros troféus da disciplina |

Regras:
- calculados do histórico real a cada sincronização (ao abrir o app e depois de cada ação); a interface nunca concede;
- **não dão XP** nem atributos; uma vez obtido, o troféu não é retirado (`trophy_unlock` é append-only);
- até 3 troféus de uma vez geram um aviso cada (`trophy_unlocked`, som "insígnia"); mais que isso vira **um** aviso
  resumido (ex.: primeira abertura depois da atualização para quem já tinha progresso);
- miniaturas desenhadas pelo app (`ui/trophy_art.py`): o símbolo original da disciplina (`content/discipline_icons.py`,
  sem logotipos de marcas) vira o corpo do troféu; a apresentação muda por troféu e não se repete dentro da disciplina
  enquanto houver apresentações livres (13 livres + coluna/raios/asas nos níveis + Mestre).

Banco (migração 0008): `activity_topic` (tópico marcado numa atividade) e `trophy_unlock`, ambas append-only.
Auditoria: `trophy.unlocked`.

## Configurações (no banco, auditadas)

| Chave | Padrão | Valores |
|---|---|---|
| `practice.daily_count` | 3 | 0–5 (vale a partir do próximo dia) |
| `practice.hidden_enabled` | 1 | 0/1 |
| `practice.events_frequency` | weekly | weekly, biweekly, off |

## Banco (migração 0004)

`mission_template`, `mission`, `mission_event`, `mission_step`, `project`, `project_step`, `project_skill`,
`attachment`, `attachment_link`, `course`, `course_skill`, `achievement_unlock`, `title_unlock`,
`inventory_item`, `loadout`, `event_instance`.

## Eventos de auditoria

`mission.accepted`, `mission.completed`, `mission.attempted` (Boss reprovado), `mission.cancelled`,
`mission.archived`, `mission.created`, `mission.unlocked`, `mission.hidden_discovered`,
`project.created`, `project.updated`, `project.state_changed`, `project.completed`,
`course.created`, `course.updated`, `attachment.added`, `achievement.unlocked`, `title.unlocked`,
`inventory.item_obtained`, `inventory.equipped`, `event.started`, `event.completed`, `event.expired`,
`practice.settings_changed`, além de `evidence.registered` e `skill.state_changed`.

## Limites conhecidos

- A rubrica do Boss é autoavaliação; o Sistema não verifica a qualidade real da entrega.
- Arquivos anexados não são abertos pelo app (apenas guardados e listados).
- Anexos órfãos (sem vínculo) ainda não têm rotina de limpeza.
