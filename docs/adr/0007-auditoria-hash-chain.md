# ADR-0007 — Auditoria com triggers append-only e hash chain

- **Status:** Aceita (2026-12-03) · Item D11

## Contexto
Operações importantes (XP, nível, rank, atributos, habilidades, missões, conquistas, títulos, inventário, configurações críticas) precisam de histórico verificável.

## Problema
Como detectar alterações indevidas num banco SQLite local que o próprio usuário controla?

## Alternativas consideradas
1. **Triggers que bloqueiam `UPDATE`/`DELETE` nas tabelas de histórico + `audit_log` com hash encadeado.**
2. Apenas log textual em arquivo. Simples; fácil de editar sem deixar rastro.
3. Assinatura com chave privada guardada no Credential Manager. Mais forte; complexidade maior e ainda contornável por quem é administrador.

## Decisão
Opção 1. Cada linha do `audit_log` guarda `hash = SHA-256(hash_anterior + conteúdo canônico)`. O modo auditoria recalcula a cadeia e compara ledger × snapshots, sempre sobre uma **cópia** do banco.

## Limitação declarada
Isto **detecta** alterações acidentais ou ingênuas. **Não torna o SQLite inviolável**: quem controla o computador pode reescrever o arquivo e recalcular toda a cadeia.

## Consequências
Correções viram lançamentos novos (estorno). Migrações que precisem reescrever histórico exigem procedimento documentado e autorização.

## Revisão futura
Guardar o hash mais recente também no backup externo (âncora fora do banco); opção 3 se houver necessidade real.

## Nota de implementação (Fase 7, 2026-12-04)
A verificação da cadeia passou a fazer parte de uma verificação de integridade completa (proteções do histórico, ledgers, anexos) e de um teste de adulteração que roda só em cópias temporárias. Detalhes em [security.md](../security.md). O limite descrito acima continua valendo: a defesa contra reescrita coerente é manter cópias de backup fora do computador.
