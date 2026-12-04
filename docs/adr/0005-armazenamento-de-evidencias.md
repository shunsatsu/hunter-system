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
