# SYSTEM — Hunter Development Platform

Aplicativo desktop pessoal (Windows 11) de desenvolvimento em Tecnologia da Informação, com progressão inspirada em RPGs: XP, níveis, ranks, habilidades, missões e evidências práticas. Local-first e offline-first.

**Estado atual:** Fase 6 — Agente de IA opcional.
Fases 1 (fundação), 2 (Despertar e progressão), 3 (habilidades, estudo e Reavaliação), 4 (prática) e 5 (visual e notificações) concluídas. A Fase 6 adiciona um tutor de IA **opcional e desligado por padrão** (LM Studio, Ollama ou API compatível com OpenAI): explica, cria exercícios e questionários, avalia respostas como opinião, recomenda próximos passos e simula entrevistas. Tudo que a IA devolve é sugestão revisada por você; ela não concede XP, não muda ranks e não grava nada. Chaves ficam no Gerenciador de Credenciais do Windows.

## Documentação
- [Arquitetura](docs/architecture.md)
- [Regras de progressão](docs/progression.md)
- [Aprendizagem: habilidades, estudo e Reavaliação](docs/learning.md)
- [Prática e gamificação: missões, Dungeons, projetos, coleção](docs/practice.md)
- [Experiência visual e notificações](docs/visual.md)
- [Agente de IA (opcional)](docs/ai.md)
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
