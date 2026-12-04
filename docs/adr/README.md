# Architecture Decision Records (ADR)

Cada ADR registra uma decisão: contexto, problema, alternativas, decisão, justificativa, consequências e quando revisar.
Status possíveis: **Proposta**, **Aceita**, **Substituída por ADR-XXXX**. Um ADR aceito não é editado para mudar a decisão — cria-se um novo que o substitui.

| ADR | Decisão | Itens do plano | Status |
|---|---|---|---|
| [0001](0001-monolito-modular-em-camadas.md) | Monólito modular em camadas + barramento de eventos interno | — | Aceita |
| [0002](0002-sqlite-com-sqlite3-sem-orm.md) | SQLite via `sqlite3`, repositórios, sem SQLAlchemy; WAL e escritor único | D1, D2 | Aceita |
| [0003](0003-interface-qt-widgets-pyside6-essentials.md) | Qt Widgets + QSS com PySide6-Essentials | D3, D4 | Aceita |
| [0004](0004-progressao-por-ledger-append-only.md) | Progressão derivada de ledger append-only; curva, ranks, atributos | D5, D6, D7, D9 | Aceita |
| [0005](0005-armazenamento-de-evidencias.md) | Anexos copiados e nomeados por SHA-256 | D8 | Aceita |
| [0006](0006-pasta-de-dados.md) | Dados em `%LOCALAPPDATA%\HunterSystem\` | D10 | Aceita |
| [0007](0007-auditoria-hash-chain.md) | Triggers append-only + hash chain, com limites documentados | D11 | Aceita |
| [0008](0008-integracao-ia-por-adaptadores.md) | IA opcional por adaptador OpenAI-compatível; credenciais no Credential Manager | D12 | Aceita |
| [0009](0009-testes-e-empacotamento.md) | pytest + pytest-qt; PyInstaller `onedir`; Git com repositório privado | D13, D14 | Aceita |

Decisões aprovadas pelo usuário em 2026-12-03.
