# SYSTEM — Hunter Development Platform

Aplicativo desktop pessoal (Windows 11) de desenvolvimento em Tecnologia da Informação, com progressão inspirada em RPGs: XP, níveis, ranks, habilidades, missões e evidências práticas. Local-first e offline-first.

**Estado atual:** Fase 0 — planejamento e protótipo de compatibilidade. Ainda não há código do produto.

## Documentação
- [Compatibilidade validada da stack](docs/compatibility.md)
- [Decisões de arquitetura (ADRs)](docs/adr/README.md)

## Ambiente de desenvolvimento

Pré-requisito: Python 3.14 instalado (`py -3.14`). Na pasta do projeto:

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.lock.txt
```

## Estrutura (até agora)
```
docs/            documentação e ADRs
spikes/compat/   protótipo descartável que validou Qt + SQLite + PyInstaller
```
