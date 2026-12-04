# SYSTEM — Hunter Development Platform

Aplicativo desktop pessoal (Windows 11) de desenvolvimento em Tecnologia da Informação, com progressão inspirada em RPGs: XP, níveis, ranks, habilidades, missões e evidências práticas. Local-first e offline-first.

**Estado atual:** Fase 1 — Fundação (aguardando validação do usuário).
Já existem: pasta de dados, logs, configurações, banco SQLite com migrações, histórico de auditoria, backup/restauração e janela principal. As mecânicas de jogo começam na Fase 2.

## Documentação
- [Arquitetura](docs/architecture.md)
- [Backup e restauração](docs/backup.md)
- [Compatibilidade validada da stack](docs/compatibility.md)
- [Decisões de arquitetura (ADRs)](docs/adr/README.md)

## Ambiente de desenvolvimento

Pré-requisito: Python 3.14 (`py -3.14`). Todos os comandos abaixo rodam na pasta do projeto (`C:\Users\itzma\Documents\SYSTEM`).

Criar o ambiente e instalar (uma vez):

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.lock.txt
.\.venv\Scripts\python.exe -m pip install -e .
```

Abrir o aplicativo:

```powershell
.\.venv\Scripts\python.exe -m hunter_system
```

Rodar os testes:

```powershell
.\.venv\Scripts\python.exe -m pytest
```

## Onde ficam os dados

`%LOCALAPPDATA%\HunterSystem\`: banco, backups, anexos, logs e configurações. Nada disso entra no Git.
Para testar sem tocar nos dados reais, defina `HUNTER_SYSTEM_HOME` com outra pasta antes de abrir o app.

## Estrutura
```
src/hunter_system/   código do aplicativo (ver docs/architecture.md)
tests/               unit / integration / ui
docs/                documentação e ADRs
spikes/compat/       protótipo descartável da Fase 0
```
