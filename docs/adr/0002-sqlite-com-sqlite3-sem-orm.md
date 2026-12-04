# ADR-0002 — SQLite com `sqlite3`, repositórios e sem ORM

- **Status:** Aceita (2026-12-03) · Itens D1, D2

## Contexto
Dados locais de um único usuário, com necessidade de transações, integridade referencial, migrações versionadas e backup consistente. O usuário quer aprender e acompanhar o SQL.

## Problema
Qual camada de acesso usar e como configurar o SQLite para integridade e para não congelar a interface?

## Alternativas consideradas
1. **`sqlite3` (stdlib) + repositórios + Unit of Work próprio.** Zero dependências, SQL explícito, controle total de PRAGMAs. Mais código manual de mapeamento.
2. SQLAlchemy Core + Alembic. Consultas compostas e migrações geradas; mais duas dependências, curva de aprendizado e "batch mode" do Alembic para alterar tabelas no SQLite.
3. SQLAlchemy ORM. Maior abstração; esconde o SQL e complica auditoria fina.

## Decisão
Opção 1.
- Conexão: `sqlite3.connect(path, autocommit=True)`; transações explícitas com `BEGIN IMMEDIATE` / `COMMIT` / `ROLLBACK` no Unit of Work.
- PRAGMAs em toda conexão: `foreign_keys=ON` (verificado), `journal_mode=WAL`, `synchronous=NORMAL`, `busy_timeout=5000`.
- **Escritor único:** todo acesso ao banco passa por um executor de 1 thread; a UI recebe resultados por sinais Qt.
- Migrações versionadas com `PRAGMA user_version` (backup antes, transação, validação, versão atualizada só no sucesso). Banco de versão mais nova que o app é recusado.
- Na inicialização: `PRAGMA quick_check`; falha leva à tela de recuperação.

## Justificativa
Validado no protótipo de compatibilidade (ver `docs/compatibility.md`): WAL, FK, UNIQUE, trigger, rollback e backup funcionam no Python 3.14.5 / SQLite 3.50.4, inclusive empacotado.

## Consequências
- Repositórios escritos à mão; testes de integração cobrem o SQL.
- `synchronous=NORMAL` em WAL: sem risco de corrupção, mas a última transação pode se perder numa queda de energia.

## Revisão futura
Reavaliar SQLAlchemy Core se o modelo passar de ~40 tabelas com muitas consultas dinâmicas, ou se o mapeamento manual virar fonte recorrente de erros.
