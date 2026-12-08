# Arquitetura

Monólito modular em camadas (ADR-0001). Este documento descreve o que **existe no código hoje** (Fase 8). Regras de progressão: [progression.md](progression.md); aprendizagem: [learning.md](learning.md); prática: [practice.md](practice.md); visual e notificações: [visual.md](visual.md); agente de IA: [ai.md](ai.md); segurança: [security.md](security.md); distribuição: [distribution.md](distribution.md).

## Camadas

```
ui/            PySide6: janela, páginas, tema. Só chama serviços.
services/      Casos de uso. Devolvem Futures; o trabalho roda na thread do banco.
persistence/   SQLite: conexão, transações, migrações, auditoria, backup, gateway.
bootstrap/     Caminhos, logs e configurações (sem Qt).
i18n/          Textos da interface (pt_BR).
ai/            Adaptador HTTP dos provedores de IA e textos enviados (stdlib urllib).
domain/        Regras puras (sem banco, sem Qt): curvas de nível, atributos, critérios de rank.
content/       Conteúdo inicial: catálogo de áreas e disciplinas.
```

Regra de dependência: `ui → services → persistence/bootstrap`, e qualquer camada pode usar `domain`. Nada em `domain`, `persistence` ou `services` importa Qt.

## Estrutura de arquivos

```
src/hunter_system/
├── __init__.py              versão (__version__) e nome do app
├── __main__.py              permite `python -m hunter_system`
├── app.py                   monta tudo: pastas, logs, trava de instância única, janela (ou --self-test)
├── selftest.py              autoteste do pacote/instalação numa pasta temporária própria
├── clock.py                 datas em UTC (ISO 8601)
├── errors.py                hierarquia de erros com mensagens para o usuário
├── domain/
│   ├── levels.py            LevelCurve: XP por nível, progresso dentro do nível
│   ├── attributes.py        atributos, valor exibido 10+⌊√pontos⌋, Inteligência derivada
│   ├── ranks.py             critérios E→S e avaliação (com fase em que cada critério chega)
│   ├── skills.py            estados de habilidade, grupos de pré-requisitos, ordem topológica
│   ├── study.py             caixas de Leitner, estados de conteúdo, regras de lacunas
│   ├── exam.py              sorteio equilibrado de questões, desafios, aprovação
│   ├── notifications.py     tipos, prioridades e onde cada notificação aparece
│   ├── ai.py                configuração da IA, política de endereços, validação das respostas
│   └── missions.py          tipos/estados de missão, critérios, sorteio de diárias, eventos, rubrica do Boss
├── content/
│   ├── catalog.py           9 áreas e 81 disciplinas iniciais
│   ├── skills_seed.py       habilidades, perguntas e desafios originais (5 disciplinas)
│   └── practice_seed.py     missões, Dungeons, Boss, itens, conquistas, títulos e eventos (originais)
├── bootstrap/
│   ├── paths.py             %LOCALAPPDATA%\HunterSystem (ou HUNTER_SYSTEM_HOME)
│   ├── logging_setup.py     logs\system.log rotativo + captura de exceções não tratadas
│   ├── settings.py          settings.json validado, com gravação atômica
│   └── credentials.py       chaves de API no Gerenciador de Credenciais do Windows (ctypes)
├── ai/
│   ├── providers.py         adaptador compatível com OpenAI (LM Studio, Ollama, APIs externas)
│   └── prompts.py           mensagens em pt-BR com os limites de autoridade
├── persistence/
│   ├── db.py                open_connection (PRAGMAs conferidos), transaction(), quick_check
│   ├── gateway.py           1 thread + 1 conexão: o único caminho até o banco
│   ├── audit.py             audit_log append-only com hash encadeado
│   ├── integrity.py         verificação completa (banco, referências, proteções, cadeia, ledgers, anexos)
│   ├── tamper_drill.py      teste de adulteração só em cópias temporárias
│   ├── backup.py            criar / validar / listar / restaurar / retenção
│   ├── progression_repo.py  SQL de personagem, atividades, ledgers e ranks
│   ├── learning_repo.py     SQL de habilidades, evidências, trilhas, perguntas, tentativas, lacunas
│   ├── practice_repo.py     SQL de missões, projetos, cursos, anexos, coleção e eventos
│   └── migrations/
│       ├── runner.py        executor versionado (PRAGMA user_version)
│       ├── m0001_initial.py schema_migration, app_meta, audit_log + triggers
│       ├── m0002_progression.py  progressão: catálogo, personagem, regras, ledgers
│       ├── m0003_learning.py     aprendizagem: habilidades, evidências, estudo, Reavaliação
│       ├── m0004_practice.py     prática: missões, projetos, cursos, anexos, coleção, eventos
│       ├── m0005_notifications.py  notificações (histórico, leitura única)
│       └── m0006_ai.py           IA: interações (append-only) e sugestões
├── services/
│   ├── system_service.py    startup, status, backup, restauração (com auditoria)
│   ├── progression_service.py  Despertar, atividades, estornos, histórico, rank (award_activity)
│   ├── skill_states.py      estados calculados + bônus de desbloqueio/domínio
│   ├── learning_service.py  habilidades, evidências, questionários, revisões, trilhas, lacunas
│   ├── reevaluation_service.py  exame de Reavaliação
│   ├── practice_service.py  missões, Dungeons/Boss, projetos, cursos, anexos, coleção, eventos
│   ├── notification_service.py  publicar, listar, contar e marcar notificações
│   ├── security_service.py  integridade, teste em cópias, auditoria, backups verificados/exportados, permissões
│   ├── ai_service.py        agente de IA: configuração, consentimento, pedidos, sugestões (thread própria)
│   └── container.py         build_services(): monta todos os serviços
├── i18n/                    t("chave") + catálogo pt_BR
└── ui/
    ├── async_bridge.py      entrega resultados de Futures na thread da interface
    ├── gc_guard.py          MainThreadGC: coleta de lixo só na thread da interface
    ├── theme.py             tokens de cor + QSS (ícones em ui/assets/*.svg)
    ├── formatting.py        datas locais e tamanhos em pt-BR
    ├── main_window.py       moldura, navegação e ganchos de diálogo (_ask_*, _show_*, _confirm)
    ├── controllers/         progression, backup, learning, reevaluation, practice, notifications, ai, security (L10)
    ├── widgets/             skill_tree.py (árvore), notifications.py (área central + avisos)
    ├── dialogs/             Despertar, atividade, disciplina, evidência, habilidade, pergunta,
    │                        trilha, conteúdo, lacuna, questionário, exame, detalhe da disciplina,
    │                        conclusão de missão (rubrica + anexos), missão, projeto, entrega, curso,
    │                        configuração da IA
    └── pages/               painel, personagem, notificações, missões, Dungeons, eventos, habilidades, trilhas,
                             revisões, projetos, cursos, coleção, disciplinas, histórico,
                             reavaliação, agente de IA, segurança, backup, configurações
```

## Fluxo de inicialização

1. `app.main()` cria o `QApplication` e o `MainThreadGC` (ver abaixo), resolve e cria as pastas de dados.
2. Configura logs e o tratador de exceções não tratadas.
3. Obtém a **trava de instância única** (`system.lock`). Se outra instância estiver aberta, avisa e sai.
4. Carrega `settings.json` (arquivo corrompido é preservado e os padrões são usados).
5. Cria `DatabaseGateway` → `build_services()` (sistema, progressão, aprendizagem, Reavaliação) → `MainWindow`.
   A janela cria um controlador por área; cada um liga os sinais das páginas aos serviços.
6. `SystemService.startup()` roda na thread do banco:
   `quick_check` → migrações (com backup antes, se o banco já existia) → evento de auditoria → backup automático diário + retenção.
7. A janela recebe o resultado pela `async_bridge` e atualiza as páginas.
8. Se ainda não houve Despertar, a janela oferece o assistente.

### Coleta de lixo só na thread da interface

O coletor automático do Python roda na thread que estiver alocando memória. Se ele
cair na thread do banco (`hunter-db`) ou da IA e destruir um objeto do Qt, o processo
trava com falha de segmentação (visto em 2026-12-07 nos testes no Ubuntu/WSL2, durante
um `paintEvent`). Por isso `ui/gc_guard.py` (`MainThreadGC`) desliga o GC automático
e chama `gc.collect()` a cada segundo por um `QTimer`, sempre na thread da interface,
respeitando os limites normais do Python. No encerramento faz uma coleta final.
Os testes seguem a mesma regra: `tests/conftest.py` desliga o GC e coleta entre testes.

## Banco de dados (versão 6)

Todas as tabelas são `STRICT`; `foreign_keys=ON`.

**Migração 0001 — fundação**

| Tabela | Finalidade |
|---|---|
| `schema_migration` | Uma linha por migração aplicada (versão, nome, data, versão do app) |
| `app_meta` | `installation_id` (UUID) e data de criação |
| `audit_log` | Eventos append-only: `uuid`, `occurred_at`, `event_type`, `origin`, `payload` (JSON), `prev_hash`, `hash` |

**Migração 0002 — progressão**

| Tabela | Finalidade |
|---|---|
| `area`, `discipline` | Catálogo (9 áreas, 81 disciplinas) + disciplinas personalizadas (`is_custom`) |
| `character` | Linha única (id=1): nome e datas |
| `awakening_session`, `awakening_interest`, `self_assessment`, `character_goal` | Respostas de cada Despertar (autoavaliação 0–4 é só linha de base) |
| `reward_rule` | Regras versionadas de XP/atributos (atividades e bônus) |
| `level_curve` | Curvas versionadas (geral e disciplina) |
| `progression_setting` | Chave/valor (ex.: `daily_manual_xp_cap`) |
| `activity` | Atividades registradas; só podem ser **estornadas** uma vez, nunca apagadas |
| `xp_ledger`, `attribute_ledger` | Lançamentos append-only com `op_id UNIQUE` |
| `rank_history` | Ranks obtidos (append-only) |

Triggers impedem UPDATE/DELETE em `audit_log`, ledgers e `rank_history`; em `activity` só a marcação de estorno é aceita.

**Migração 0003 — aprendizagem** (detalhes em [learning.md](learning.md))

| Tabela | Finalidade |
|---|---|
| `skill`, `skill_prerequisite` | Habilidades (semente `{disciplina}.{chave}` ou `custom.{uuid}`) e grupos de pré-requisitos |
| `evidence` | Evidências nível 1–3; estorno único, nunca apagadas |
| `track`, `content`, `content_event` | Trilhas, conteúdos e eventos `started`/`studied` (únicos por conteúdo) |
| `question` | Perguntas de múltipla escolha (2–6 opções, JSON) |
| `attempt`, `answer` | Questionários, revisões e exames com cada resposta (append-only) |
| `gap_note` | Lacunas registradas pelo usuário; encerramento único |
| `reevaluation` | Tentativas do exame: plano e resultado (imutável depois de concluída) |

O estado das habilidades não é gravado: é calculado a partir de `evidence`, `content_event` e `attempt`.

**Migração 0004 — prática** (detalhes em [practice.md](practice.md))

| Tabela | Finalidade |
|---|---|
| `mission_template` | Modelos de missão (semente, do usuário) com etapas, requisitos e recompensa |
| `mission`, `mission_event`, `mission_step` | Instâncias (únicas por modelo + ciclo), histórico de estados e etapas (append-only) |
| `project`, `project_step`, `project_skill` | Projetos práticos |
| `course`, `course_skill` | Cursos e certificações |
| `attachment`, `attachment_link` | Anexos por SHA-256 e seus vínculos (missão, projeto, curso) |
| `achievement_unlock`, `title_unlock`, `inventory_item`, `loadout` | Coleção (append-only) e itens equipados |
| `event_instance` | Eventos temáticos por período |

**Migração 0005 — notificações** (detalhes em [visual.md](visual.md)): `notification` — tipo, prioridade, título, linhas (JSON), origem, visual (JSON), `dedupe_key` única, data e `read_at` (só pode ser preenchido uma vez; nada é apagado).

**Migração 0006 — IA** (detalhes em [ai.md](ai.md)): `ai_interaction` (append-only: tarefa, provedor, modelo, host, externo, situação, prompt/resposta truncados, tokens, duração) e `ai_suggestion` (pendente → aceita/descartada, uma única vez; nunca apagada). Configuração da IA em `settingsi.json` (sem segredos); chaves no Gerenciador de Credenciais.

Eventos de auditoria: `database.created`, `database.migrated`, `backup.created`, `backup.restored`, `awakening.completed`, `rank.achieved`, `activity.registered`, `level.increased`, `activity.reversed`, `catalog.discipline_added`, `progression.daily_cap_changed` e os das Fases 3 e 4 (listas em [learning.md](learning.md#eventos-de-auditoria) e [practice.md](practice.md#eventos-de-auditoria)).

## Configurações (`settings\settings.json`)

| Campo | Padrão | Uso atual |
|---|---|---|
| `animations_enabled` | `true` | Transições, entrada das notificações e barra de XP animada |
| `reduce_effects` | `false` | Desliga o brilho e as transparências imediatamente |
| `auto_backup_daily` | `true` | Backup automático ao abrir, no máximo 1 a cada 24 h |
| `backup_retention` | `10` | Nº de backups **automáticos** mantidos (1–100) |
| `notifications_mode` | `all` | `all`, `important` ou `silent` (Fase 5) |
| `toast_seconds` | `5` | Duração dos avisos discretos (2–15 s) |
| `font_scale` | `100` | Tamanho da fonte, 90–140% |

A IA tem configuração própria em `settingsi.json` — veja [ai.md](ai.md#configuração-decisão-i7).

## Testes

```
tests/unit/          caminhos, configurações, curvas, atributos, ranks
tests/integration/   banco, transações, migrações, auditoria, backup, gateway, serviços (sistema e progressão)
tests/ui/            janela principal, diálogos e páginas (progressão e aprendizagem), via ganchos (pytest-qt)
```

Uma fixture automática aponta `HUNTER_SYSTEM_HOME` para uma pasta temporária em **todos** os testes.

Comando (na pasta do projeto):

```powershell
.\.venv\Scripts\python.exe -m pytest
```

## Empacotamento

```
packaging/
├── SYSTEM.spec      PyInstaller onedir, sem console, ícone e versão
├── launcher.py      ponto de entrada do executável
├── build.ps1        testes → PyInstaller → autoteste → zip + SHA-256 (→ Inno Setup, se instalado)
├── install.ps1      instala/atualiza por usuário, troca atômica com autoteste; nunca toca nos dados
├── uninstall.ps1    remove só o programa
├── installer.iss    instalador Inno Setup (mesmas regras)
├── logo.py          desenho oficial do logo
├── make_icon.py     gera system.ico / .icns / .png a partir do logo.py
└── LEIA-ME.txt      instruções que vão no zip
```

Detalhes em [distribution.md](distribution.md).
