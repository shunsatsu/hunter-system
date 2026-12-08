# SYSTEM — Hunter Development Platform

Aplicativo desktop pessoal (Windows 11) de desenvolvimento em Tecnologia da Informação, com progressão inspirada em RPGs: XP, níveis, ranks, habilidades, missões e evidências práticas. Local-first e offline-first.

**Estado atual:** Fase 8 — Distribuição (todas as fases do plano concluídas).

**Versão 0.8.0:** **identidade de RPG de volta** — o Painel e o Personagem voltam ao modelo A3 aprovado: janela **STATUS** (hexágono do rank, nível em destaque, nome/título/foco, barra de XP, atributos com ícone e sigla e o ganho de hoje, espaços de equipamento), **MISSÃO DIÁRIA** (com [feito/total], recompensas e sequência de dias) e **PORTAIS** (laboratórios vencidos e dungeons com o círculo do rank e botão ENTRAR). **Missões**, **Dungeons**, **Habilidades**, **Laboratórios** e **Troféus** também ganharam janelas do Sistema, conforme os modelos aprovados: missões com etiqueta por tipo, [x/y] e XP; portais em cartões com o caminho de etapas até o chefe; árvore de hexágonos; laboratórios com situação colorida e calendário de revisões; troféus com a contagem por nível. **Zoom da interface**: Ctrl + roda do mouse, Ctrl + = / Ctrl + - e Ctrl + 0, ou "Escala da interface" nas Configurações (70% a 170%). O instalador avisa o Windows para recarregar o ícone dos atalhos. Veja [docs/visual.md](docs/visual.md#painel-v080).

**Versão 0.7.1:** **logo novo** — o mesmo desenho no instalador, no programa, na janela e na miniatura da barra de tarefas; títulos de telas e avisos **sem colchetes**; e **versão para Linux** (pacote `.tar.gz` com instalador sem sudo). Veja [docs/distribution.md](docs/distribution.md#linux-v071).

**Versão 0.7.0:** guia **Troféus** — 1.072 troféus ligados ao que você domina em cada uma das 81 disciplinas: um por **tópico do guia de estudo** (60 min de atividades marcadas com o tópico), um por **laboratório** aprovado, um por **habilidade dominada** (nas disciplinas com árvore) e os marcos de **nível 5, 10 e 20** e **Mestre**. Cada troféu tem miniatura própria: o símbolo da disciplina esculpido, numa apresentação diferente (pedestal, redoma, portal, cristal, asas...), com o metal do nível. Troféu não dá XP. Veja [docs/practice.md](docs/practice.md#troféus-v070).

**Versão 0.6.0:** **visual novo (estilo A3)** em todas as telas e diálogos — janela sem a moldura do Windows, com barra de título própria; **fundo animado** (Veios ou Descargas); painéis chanfrados com **contorno animado** (Luz girando, Respiração, Corrente contínua ou Holograma); **cor do Sistema** à escolha (verde, vermelho, azul, roxo, rosa ou qualquer cor RGB); **Aviso do Sistema** que abre a partir de uma linha de luz e digita o texto. **Sons novos**, todos originais (síntese própria), um para cada tipo de evento, som de digitação opcional e pasta de sons personalizados. Veja [docs/visual.md](docs/visual.md#visual-a3-v060).

**Versão 0.5.0:** **Laboratórios** — 99 simulações práticas cobrindo as 81 disciplinas: consultas SQL corrigidas num banco de teste, código Python executado e comparado com a saída esperada, perguntas de comando/cálculo com resposta exata e roteiros guiados com relatório. Revisão espaçada (3, 7, 14, 30 e 60 dias) mantém a validação constante. E **efeitos sonoros originais** (clique, rolagem, avisos, subir de nível, erro), gerados pelo próprio app, com liga/desliga e volume em Configurações → Sons. Veja [docs/learning.md](docs/learning.md#laboratórios-v050) e [docs/visual.md](docs/visual.md#efeitos-sonoros-v050).

**Versão 0.4.0:** guia de estudo para **todas as 81 disciplinas** (o que é, ordem de estudo, exercício inicial, links oficiais e cursos gratuitos), com botão **Estudar** em Disciplinas e na janela de detalhes da disciplina.

**Versão 0.3.0:** tutoriais de uso em todas as telas — abrem sozinhos na primeira visita (dá para desligar em Configurações → Tutoriais) e podem ser revistos pelo botão **? Tutorial desta tela** ou pela tecla **F1**. Veja [docs/visual.md](docs/visual.md#tutoriais-de-uso-v030).

**Versão 0.2.0:** material de estudo real — botão **Estudar** em cada habilidade (resumo de revisão original + links das fontes oficiais) e a página **Catálogo de cursos** com cursos gratuitos com certificado (Cisco NetAcad, Microsoft Learn, AWS Skill Builder, Linux Foundation, Kaggle, Fundação Bradesco, IBM SkillsBuild…) e as certificações oficiais, com registro direto em Cursos. Veja [docs/learning.md](docs/learning.md#material-de-estudo-e-catálogo-v020).
Fases 1 (fundação), 2 (Despertar e progressão), 3 (habilidades, estudo e Reavaliação), 4 (prática), 5 (visual e notificações), 6 (agente de IA opcional) e 7 (segurança avançada) concluídas. A Fase 8 adiciona o pacote PyInstaller (onedir) com ícone e versão, o autoteste `--self-test`, o zip de release com SHA-256, instalação/atualização/desinstalação por usuário que nunca tocam nos seus dados e o script do instalador Inno Setup.

## Documentação
- [Arquitetura](docs/architecture.md)
- [Regras de progressão](docs/progression.md)
- [Aprendizagem: habilidades, estudo e Reavaliação](docs/learning.md)
- [Prática e gamificação: missões, Dungeons, projetos, coleção](docs/practice.md)
- [Experiência visual e notificações](docs/visual.md)
- [Agente de IA (opcional)](docs/ai.md)
- [Segurança avançada: integridade, auditoria, recuperação](docs/security.md)
- [Distribuição: pacote, instalação e atualização](docs/distribution.md)
- [Backup e restauração](docs/backup.md)
- [Compatibilidade validada da stack](docs/compatibility.md)
- [Decisões de arquitetura (ADRs)](docs/adr/README.md)

## Ambiente de desenvolvimento

Pré-requisito: Python 3.14 (`py -3.14`). Todos os comandos abaixo rodam na pasta do projeto (a raiz do repositório).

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

Gerar o pacote para distribuir (zip com instalador por usuário):

```powershell
powershell -ExecutionPolicy Bypass -File .\packaging\build.ps1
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
