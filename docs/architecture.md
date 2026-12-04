# Arquitetura

Monólito modular em camadas (ADR-0001). Este documento descreve o que **existe no código hoje** (Fase 1).

## Camadas

```
ui/            PySide6: janela, páginas, tema. Só chama serviços.
services/      Casos de uso. Devolvem Futures; o trabalho roda na thread do banco.
persistence/   SQLite: conexão, transações, migrações, auditoria, backup, gateway.
bootstrap/     Caminhos, logs e configurações (sem Qt).
i18n/          Textos da interface (pt_BR).
domain/        (Fase 2+) Regras puras: curva de nível, ranks, máquinas de estado.
```

Regra de dependência: `ui → services → persistence/bootstrap`. Nada em `persistence` ou `services` importa Qt.

## Estrutura de arquivos

```
src/hunter_system/
├── __init__.py              versão (__version__) e nome do app
├── __main__.py              permite `python -m hunter_system`
├── app.py                   monta tudo: pastas, logs, trava de instância única, janela
├── clock.py                 datas em UTC (ISO 8601)
├── errors.py                hierarquia de erros com mensagens para o usuário
├── bootstrap/
│   ├── paths.py             %LOCALAPPDATA%\HunterSystem (ou HUNTER_SYSTEM_HOME)
│   ├── logging_setup.py     logs\system.log rotativo + captura de exceções não tratadas
│   └── settings.py          settings.json validado, com gravação atômica
├── persistence/
│   ├── db.py                open_connection (PRAGMAs conferidos), transaction(), quick_check
│   ├── gateway.py           1 thread + 1 conexão: o único caminho até o banco
│   ├── audit.py             audit_log append-only com hash encadeado
│   ├── backup.py            criar / validar / listar / restaurar / retenção
│   └── migrations/
│       ├── runner.py        executor versionado (PRAGMA user_version)
│       └── m0001_initial.py schema_migration, app_meta, audit_log + triggers
├── services/
│   └── system_service.py    startup, status, backup, restauração (com auditoria)
├── i18n/                    t("chave") + catálogo pt_BR
└── ui/
    ├── async_bridge.py      entrega resultados de Futures na thread da interface
    ├── theme.py             tokens de cor + QSS
    ├── formatting.py        datas locais e tamanhos em pt-BR
    ├── main_window.py       navegação lateral e orquestração dos diálogos
    └── pages/               painel, backup, configurações e páginas "em breve"
```

## Fluxo de inicialização

1. `app.main()` cria o `QApplication`, resolve e cria as pastas de dados.
2. Configura logs e o tratador de exceções não tratadas.
3. Obtém a **trava de instância única** (`system.lock`). Se outra instância estiver aberta, avisa e sai.
4. Carrega `settings.json` (arquivo corrompido é preservado e os padrões são usados).
5. Cria `DatabaseGateway` → `SystemService` → `MainWindow`.
6. `SystemService.startup()` roda na thread do banco:
   `quick_check` → migrações (com backup antes, se o banco já existia) → evento de auditoria → backup automático diário + retenção.
7. A janela recebe o resultado pela `async_bridge` e atualiza painel e lista de backups.

## Banco de dados (versão 1)

| Tabela | Finalidade |
|---|---|
| `schema_migration` | Uma linha por migração aplicada (versão, nome, data, versão do app) |
| `app_meta` | `installation_id` (UUID) e data de criação |
| `audit_log` | Eventos append-only: `uuid`, `occurred_at`, `event_type`, `origin`, `payload` (JSON), `prev_hash`, `hash` |

Triggers `audit_log_no_update` e `audit_log_no_delete` impedem alteração e remoção. Todas as tabelas são `STRICT`.

Eventos registrados hoje: `database.created`, `database.migrated`, `backup.created`, `backup.restored`.

## Configurações (`settings\settings.json`)

| Campo | Padrão | Uso atual |
|---|---|---|
| `animations_enabled` | `true` | Guardado; usado a partir da Fase 5 |
| `reduce_effects` | `false` | Desliga o brilho e as transparências imediatamente |
| `auto_backup_daily` | `true` | Backup automático ao abrir, no máximo 1 a cada 24 h |
| `backup_retention` | `10` | Nº de backups **automáticos** mantidos (1–100) |

## Testes

```
tests/unit/          caminhos, configurações
tests/integration/   banco, transações, migrações, auditoria, backup, gateway, serviço
tests/ui/            janela principal com pytest-qt
```

Uma fixture automática aponta `HUNTER_SYSTEM_HOME` para uma pasta temporária em **todos** os testes.

Comando (na pasta do projeto):

```powershell
.\.venv\Scripts\python.exe -m pytest
```
