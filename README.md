# SYSTEM — Hunter Development Platform

Aplicativo desktop pessoal (Windows 11) de desenvolvimento em Tecnologia da Informação, com progressão inspirada em RPGs: XP, níveis, ranks, habilidades, missões e evidências práticas. Local-first e offline-first.

**Estado atual:** Fase 2 — Despertar e progressão (aguardando validação do usuário).
Fase 1 (fundação: banco, auditoria, backup) concluída. A Fase 2 adiciona: Despertar, personagem, registro de atividades com XP e atributos, níveis geral e por disciplina, histórico com estornos e Rank E.

## Documentação
- [Arquitetura](docs/architecture.md)
- [Regras de progressão](docs/progression.md)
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
