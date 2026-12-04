# ADR-0005 — Armazenamento de evidências e anexos

- **Status:** Aceita (2026-12-03) · Item D8

## Contexto
Missões, Dungeons, projetos e habilidades recebem evidências: textos, links, imagens, arquivos, resultados de teste. Banco e anexos devem formar um conjunto consistente para backup e restauração.

## Problema
Guardar arquivos dentro do banco, referenciar o arquivo original no lugar em que ele está, ou copiá-lo para uma pasta gerenciada?

## Alternativas consideradas
1. **Cópia para `data\attachments\`, nome = SHA-256 do conteúdo.** Deduplica, detecta corrupção, backup simples; ocupa espaço duplicado em relação ao original.
2. Apenas referenciar o caminho original. Sem duplicar espaço; quebra se o arquivo for movido/apagado e o backup fica incompleto.
3. BLOB no SQLite. Tudo num arquivo; banco cresce, backup e WAL ficam pesados.

## Decisão
Opção 1. O original nunca é movido nem alterado. A tabela `attachment` guarda hash, nome original, tipo, tamanho, caminho relativo e data; `evidence` guarda tipo, nível (0–4), descrição e link; `evidence_link` relaciona com habilidades, missões e projetos. Limite de tamanho por arquivo configurável.

## Consequências
- Remover a última referência a um anexo deixa o arquivo "órfão"; uma rotina de limpeza (com confirmação) resolverá.
- Restauração verifica que todo anexo referenciado existe e confere o hash.

## Revisão futura
Se o volume de anexos ficar grande, avaliar compressão ou opção de "apenas referenciar" por arquivo.

## Nota de implementação (Fase 3, 2026-12-04)
A migração 0003 criou só a parte estruturada (decisão L3): `evidence` com tipo, nível 1–3, descrição, data, link e origem, ligada diretamente a uma habilidade (`skill_id`), com estorno único. Ainda **não existem** `attachment` nem `evidence_link`: anexos e o vínculo com missões e projetos chegam na Fase 4; o nível 4 (validação externa), na Fase 6.

## Nota de implementação (Fase 4, 2026-12-04)
A migração 0004 criou `attachment` (sha256 único, nome original, tipo, tamanho, caminho relativo, data) e
`attachment_link` (missão, projeto ou curso). Arquivos são copiados para `data\attachments\<sha[:2]>\<sha><ext>`
via arquivo temporário `.part` + renomeação; limites de 50 MB por arquivo e 10 por operação. Em vez de
`evidence_link`, a evidência gerada por missão guarda `source_ref = "mission:<uuid>"`. A rotina de limpeza de
órfãos continua pendente.
