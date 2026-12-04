# Aprendizagem (Fase 3)

Habilidades, evidências, questionários, trilhas, revisões, lacunas e o exame de Reavaliação.
Decisões aprovadas: L1–L10. Código: `domain/skills.py`, `domain/study.py`, `domain/exam.py`,
`services/learning_service.py`, `services/skill_states.py`, `services/reevaluation_service.py`.

## Estados de habilidade (L2)

O estado **não é gravado**: é recalculado a partir das evidências e do estudo sempre que algo muda.

| Estado | Condição |
|---|---|
| Bloqueada | Pré-requisitos não cumpridos |
| Disponível | Pré-requisitos cumpridos, nada feito ainda |
| Em desenvolvimento | Algum estudo (conteúdo iniciado/estudado), tentativa de questionário ou evidência nível 1 |
| Desbloqueada | Evidência de nível ≥ 2 |
| Dominada | Evidência de nível ≥ 3 **e** questionário aprovado |

**Pré-requisito cumprido** = a habilidade exigida está Desbloqueada ou Dominada.
**Grupos alternativos (L4):** uma habilidade pode ter vários grupos de pré-requisitos; basta cumprir **um grupo inteiro**.
Na árvore, o primeiro grupo tem linha contínua e os alternativos, tracejada.
Ex.: Linux → "Shell script" exige (Permissões + Editores de texto) **ou** (Permissões + Processos).

Se uma evidência for estornada, os estados são recalculados e podem voltar (ex.: Desbloqueada → Em desenvolvimento).
Os bônus de atributos acompanham: recebem lançamento negativo, nunca são apagados.

## Evidências (L3)

| Tipo | Nível | Quem registra |
|---|---|---|
| Questionário aprovado | 1 | O app, automaticamente |
| Exercício | 2 | Você |
| Laboratório / Projeto | 3 | Você |
| Validação externa | 4 | Fase 6 |

Uma evidência é um registro estruturado (tipo, descrição, data, link opcional). **Sem anexos** — chegam na Fase 4.
Evidências podem ser estornadas uma única vez, com motivo; nunca são apagadas. Habilidades bloqueadas não aceitam evidência.

## Conteúdo inicial (L5)

Original, escrito para o app: Python (10 habilidades), Linux (11), Redes de computadores (10), Git (10) e SQL (10),
com 3 perguntas por habilidade e um desafio prático cada. Cada disciplina ganha a trilha "Fundamentos de …",
com um conteúdo por habilidade na ordem dos pré-requisitos.

Você também pode criar habilidades (pré-requisitos só da mesma disciplina), perguntas (2–6 opções), trilhas e conteúdos.

## Material de estudo e catálogo (v0.2.0)

**Botão "Estudar"** (em Habilidades e em Trilhas): abre, para a habilidade escolhida,

- um **resumo de revisão original** escrito para o SYSTEM (resumo, pontos principais, exemplo, erros comuns e
  um teste rápido com resposta) — `content/study_notes.py`, as 51 habilidades do conteúdo inicial;
- **fontes oficiais** para estudar o assunto completo (documentação oficial, Microsoft Learn, Pro Git em
  português, man pages, PostgreSQL etc.), indicando se estão em português ou inglês — `content/study_sources.py`;
- os **cursos gratuitos e certificações** relacionados à disciplina.

**Página "Catálogo de cursos"** (grupo Aprendizagem): 26 itens de Cisco Networking Academy, Microsoft Learn,
AWS Skill Builder, Linux Foundation, Python Institute, freeCodeCamp, Kaggle, Fundação Bradesco e IBM
SkillsBuild, com custo, tipo de certificado, idioma e carga horária. O filtro "Somente gratuitos" esconde os
exames pagos (CCNA, LFCS, PCEP, AWS Cloud Practitioner, AZ-900). "Registrar em Cursos…" abre o cadastro de
curso já preenchido como **planejado**; você revisa e confirma.

Regras:

- O conteúdo vem com o app (não fica no banco; sem migração). Habilidades criadas por você não têm resumo
  pronto, só as que vêm no conteúdo inicial.
- Todos os links são `https`, sem parâmetros de rastreamento, e abrem no seu navegador só quando você clica.
- Cada link e cada informação de custo/certificado foi conferida no site oficial na data registrada em
  `VERIFIED_ON` (2026-12-04). Preços e regras de exame mudam: confira no site antes de se inscrever.
- O SYSTEM **não valida certificados automaticamente**. Ao concluir, marque o curso como concluído, anexe o
  certificado e registre a evidência na habilidade — o XP vem dessas ações, não do clique no link.

## Guias de estudo por disciplina (v0.4.0)

Todas as **81 disciplinas** do catálogo têm um guia (`content/discipline_guides.py` e `discipline_guides_b.py`):
o que é, ordem sugerida de estudo, um exercício prático para começar, links oficiais gratuitos e os cursos
relacionados do catálogo. Onde abrir:

- **Disciplinas → Estudar** (qualquer disciplina selecionada);
- **Disciplinas → Ver detalhes… → "Estudar a disciplina"** e **"Estudar habilidade"** (ou duplo clique numa
  habilidade da lista).

As 5 disciplinas com árvore de habilidades (Python, Linux, Redes de computadores, Git e SQL) continuam com o
resumo detalhado por habilidade; as outras 76 têm o guia da disciplina, mas ainda não têm habilidades,
questionários e trilhas próprias. Disciplinas criadas por você mostram só os cursos do catálogo.

Os 175 links dos guias foram abertos em 2026-12-04 (verificação automática + navegador para sites que
bloqueiam robôs). As mesmas regras valem: só `https`, sem rastreamento, e nada vira evidência sozinho.

## Laboratórios (v0.5.0)

A página **Aprendizagem → Laboratórios** tem 99 laboratórios (`content/labs/`), pelo menos um por disciplina.
Quatro tipos:

| Tipo | Como é corrigido |
|---|---|
| **SQL** | Sua consulta roda num banco SQLite novo, em memória, criado a cada envio; o resultado é comparado com o da solução (com ou sem ordem, conforme o laboratório). Laboratórios de `CREATE`/`INSERT`/`UPDATE` conferem o estado final com uma consulta de checagem. `ATTACH` é bloqueado e há limite de execução. |
| **Python** | O código roda **no seu computador, num processo separado** (o próprio app com `--run-lab-code`), com limite de 5 segundos por caso de teste; a saída é comparada com a esperada. Só Python básico (sem bibliotecas externas). |
| **Respostas exatas** | Comandos, portas, cálculos, termos. Maiúsculas, acentos, crases e espaços extras não importam; aprova com 80%. |
| **Roteiro guiado** | Para o que o app não consegue verificar (servidores, contas, VMs): marque todos os passos e escreva um relatório de pelo menos 80 caracteres. É **autodeclarado**. |

**XP e evidências (sem pagar duas vezes):**

- 1ª aprovação de cada laboratório: regra **"Exercício ou laboratório"** (ID determinístico por laboratório).
- Se o laboratório for ligado a uma habilidade (21 deles: Python, Linux, Redes, Git e SQL), a 1ª aprovação
  registra evidência: **exercício (nível 2)** quando corrigido pelo app; **laboratório (nível 3)** quando é roteiro.
  Habilidade bloqueada não recebe evidência (o XP vem do mesmo jeito).
- Revisão vencida aprovada: **atividade simples**, uma vez por data de vencimento.
- Reprovar não tira nada.

**Revisão espaçada:** aprovado → volta em 3, 7, 14, 30 e 60 dias; reprovado → volta no dia seguinte e a
sequência recomeça. O menu mostra "Laboratórios (N)" quando há N revisões vencidas. Cada tentativa fica na
tabela append-only `lab_attempt` (migração 7), e o calendário é recalculado do histórico. Ao reabrir um
laboratório reprovado, o último envio volta preenchido.

## Questionários e revisões (L6)

- **Questionário de habilidade:** até 5 perguntas sorteadas da habilidade. Aprovação: 70% ou mais.
- **Revisão (repetição espaçada, caixas de Leitner):** acertar sobe a pergunta de caixa; errar volta para a caixa 1.
  Intervalos das caixas: 1, 3, 7, 14 e 30 dias. Cada sessão pega até 10 perguntas vencidas.
- Depois de responder, o app mostra cada pergunta com sua resposta, a correta e a explicação.

## Estados de conteúdo

Não iniciado → Em andamento → Estudado → Revisado (houve revisão da habilidade depois do estudo) → Avaliado (questionário da habilidade aprovado).

## Lacunas (L7)

Calculadas automaticamente (não ficam gravadas):

| Origem | Regra |
|---|---|
| Erros repetidos | Pergunta errada 2 ou mais vezes nas últimas 3 respostas |
| Revisão atrasada | Revisão vencida há mais de 7 dias |
| Autoavaliação | Autoavaliação 3–4 na disciplina, mas último questionário da habilidade abaixo de 60% |

Mais as **registradas por você** (Revisões → Registrar dificuldade…), que podem ser encerradas uma vez, com uma nota de como foi resolvida.

## XP (L8)

Reaproveita as regras e o teto diário da Fase 2 — o mesmo caminho único (`award_activity`), com ID determinístico (XP uma única vez):

| Ação | Regra | XP | ID da operação |
|---|---|---|---|
| Conteúdo marcado como estudado | `study_module` | 50 | `content-studied:{conteúdo}` |
| Revisão com 5 ou mais respostas | `simple` | 25 | `review:{tentativa}` |
| Primeira aprovação no questionário de uma habilidade | `assessment` | 150 | `quiz-passed:{habilidade}` |

Desbloquear ou dominar habilidade **não dá XP**, só atributos:

| Bônus | Atributos |
|---|---|
| `skill_unlocked` | Capacidade técnica +3 |
| `skill_mastered` | Conhecimento +3, Resolução de problemas +3 |

## Reavaliação (L9)

Rank D já pode ser obtido nesta fase. Critérios do Rank D:
- 5 habilidades com evidência nível 2 ou mais;
- 1 laboratório ou projeto registrado como evidência (nível 3).

Com os critérios cumpridos (e pelo menos 5 perguntas nas habilidades desbloqueadas), o exame abre:
1. **Teoria:** 10 perguntas sorteadas das suas habilidades desbloqueadas/dominadas, distribuídas entre elas.
2. **Prática:** 2 desafios das habilidades de maior dificuldade; você descreve o que fez (cada desafio descrito vira evidência nível 2).

**Aprovação:** teoria ≥ 70% **e** todos os desafios descritos, com os critérios do rank ainda cumpridos.
O exame **não dá XP**. Uma reprovação **não remove nada**; o resultado lista pontos fortes e lacunas.
Antes de tentar de novo, é preciso responder (questionário ou revisão) perguntas de cada habilidade em que houve erro teórico.
Se o exame for cancelado no meio, a tentativa fica registrada como "Não concluída".

## Eventos de auditoria

`skill.created`, `skill.state_changed`, `evidence.registered`, `evidence.reversed`, `question.created`,
`quiz.finished`, `review.finished`, `track.created`, `content.created`, `content.started`, `content.studied`,
`gap.recorded`, `gap.closed`, `reevaluation.started`, `reevaluation.finished`, `rank.achieved`, `lab.finished`.

## Limites conhecidos

- Sem anexos nas evidências (Fase 4); sem nível 4 (Fase 6).
- Pela interface, uma habilidade criada por você tem um único grupo de pré-requisitos, da mesma disciplina.
- O exame de Reavaliação não concede XP (decisão L9).
- Estornar uma atividade de XP (Histórico) não desfaz o estado de estudo do conteúdo nem a evidência do questionário: corrija pela tela de Habilidades.
- 3 perguntas por habilidade no conteúdo inicial: os questionários iniciais têm 3 perguntas até você criar mais.
- O sorteio de perguntas não evita repetir a mesma pergunta em tentativas seguidas.
- Laboratórios de Python no executável instalado têm só a biblioteca padrão que o pacote inclui (sem `tkinter`,
  `unittest` etc.). Laboratórios de roteiro são autodeclarados: o app não confere o que você fez fora dele.
