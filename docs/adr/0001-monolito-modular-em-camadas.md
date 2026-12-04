# ADR-0001 — Monólito modular em camadas

- **Status:** Aceita (2026-12-03)

## Contexto
Aplicativo desktop pessoal, local-first e offline-first, mantido por uma pessoa que está aprendendo. O escopo é grande (personagem, progressão, missões, aprendizagem, IA, backup…) e vai crescer por fases.

## Problema
Como organizar o código para que regras de progressão sejam confiáveis e testáveis, a interface não manipule dados diretamente e novas mecânicas entrem sem reescrever o núcleo?

## Alternativas consideradas
1. **Monólito modular em camadas** (UI → serviços → domínio → persistência).
2. Script/aplicação "tudo na janela" (lógica dentro dos widgets) — rápido no início, impossível de testar e auditar.
3. Cliente + servidor local / microsserviços — infraestrutura sem necessidade para um app de um usuário.

## Decisão
Opção 1, com estas regras:
- **UI** só chama **serviços de aplicação**; não conhece SQL nem regras.
- **Domínio** é Python puro (sem Qt, sem SQL): cálculos de nível, máquinas de estado, critérios.
- **Serviços** abrem a transação (Unit of Work), aplicam regras e publicam eventos.
- **Somente o `ProgressionService`** altera XP, nível, atributos e rank.
- **Barramento de eventos interno** e síncrono (`XpGranted`, `LevelUp`, `MissionCompleted`…) para conquistas, notificações e missões ocultas reagirem sem acoplamento direto.
- Pacote único `hunter_system` em `src/`, com subpacotes `bootstrap`, `domain`, `services`, `persistence`, `integrations`, `content`, `ui`, `i18n`.

## Justificativa
Mantém o código simples o bastante para uma pessoa e organizado o bastante para crescer; as regras centrais ficam testáveis sem interface.

## Consequências
- Mais arquivos do que um script único; exige disciplina de não "atalhar" pela UI.
- Testes unitários do domínio ficam rápidos e independentes.

## Revisão futura
Se surgir sincronização entre dispositivos ou uso multiusuário, reavaliar um serviço separado.

## Nota de implementação (Fase 3, 2026-12-04)
Decisão L10: a `MainWindow` foi dividida em controladores (`ui/controllers/`: progressão, backup, aprendizagem, Reavaliação). A janela mantém a moldura, a navegação e os ganchos de diálogo; os serviços são montados em `services/container.py`. Resultados que chegam depois de a janela fechar são descartados.
