# ADR-0006 — Pasta de dados do usuário

- **Status:** Aceita (2026-12-03) · Item D10

## Contexto
Dados devem ficar fora da pasta de instalação e sobreviver a atualizações e desinstalação.

## Problema
O documento sugeria `%LOCALAPPDATA%\SYSTEM\`, nome genérico que pode colidir com outro software.

## Alternativas consideradas
1. **`%LOCALAPPDATA%\HunterSystem\`.**
2. `%LOCALAPPDATA%\SYSTEM\` como no documento.
3. `%APPDATA%` (Roaming) — sincronizaria em perfis de domínio; banco SQLite não deve roaming.

## Decisão
Opção 1, com a estrutura `data\{system.db, backups\, exports\, attachments\}`, `logs\`, `cache\`, `settings\`.
A variável de ambiente `HUNTER_SYSTEM_HOME` substitui o caminho — usada pelos testes para que **nenhum teste toque os dados reais**.

## Consequências
Instalador e desinstalador nunca apagam essa pasta.

## Revisão futura
Opção de "modo portátil" (dados ao lado do executável) pode ser adicionada depois.
