# Segurança avançada (Fase 7)

Página **Sistema → Segurança**, com quatro abas. Nenhuma ferramenta daqui altera seus dados; as
únicas gravações são arquivos de exportação na pasta que você escolher e eventos de auditoria do
próprio uso. Restaurar usa o fluxo normal de restauração (com backup de segurança antes).

## Integridade (decisões S1–S2)

**Verificar integridade** roda, somente leitura (`persistence/integrity.py`):

| Verificação | O que confere | Falha = |
|---|---|---|
| Arquivo do banco | `PRAGMA integrity_check` **completo** (o início do app usa o `quick_check`) | páginas/índices danificados |
| Referências | `PRAGMA foreign_key_check` | registro apontando para algo inexistente |
| Versão do banco | `user_version` = última migração | banco antigo/novo demais |
| Proteções do histórico | os 55 gatilhos append-only/imutáveis existem e têm o SQL original, comparando com um banco de referência montado em memória pelas próprias migrações | gatilho removido, trocado ou desconhecido |
| Cadeia de auditoria | recalcula o hash encadeado de todos os registros (ADR-0007) | registro editado ou apagado |
| XP e atributos | cada atividade tem no ledger exatamente o XP que declara (e o estorno correspondente, se estornada); nada de XP sem atividade; nenhum total negativo | XP forjado ou removido por fora do app |
| Anexos | cada anexo existe, tem o tamanho e o SHA-256 registrados e está dentro da pasta de anexos | arquivo apagado ou alterado |

Arquivos soltos na pasta de anexos que o banco não conhece viram **atenção** (não erro).
Se o arquivo do banco estiver danificado, as outras verificações não rodam (poderiam enganar).
Cada verificação gera `security.integrity_checked` na auditoria; erro gera também uma notificação importante.

**Limite honesto (S2):** isto detecta alterações acidentais ou feitas por fora do app sem cuidado.
Quem controla o computador pode reescrever o banco inteiro de forma coerente (recalculando a
cadeia). Para isso a defesa é ter **cópias fora do computador** (aba Backups).

## Teste de adulteração em modo auditoria (decisão S3)

**Teste de adulteração (em cópias)** prova que as verificações funcionam, sem tocar nos dados
reais (`persistence/tamper_drill.py`). Para cada cenário:

1. o banco é copiado pela API de backup do SQLite para `cache\tamper-drill-*\<cenário>\copy.db`;
2. o caminho da cópia é comparado com o do banco real — se coincidir, o teste **aborta** (`DrillSafetyError`);
3. só a cópia é adulterada;
4. a verificação roda na cópia e confere se a verificação esperada acusou **erro**;
5. a pasta temporária é apagada (o relatório diz se foi).

| Cenário | Adulteração (na cópia) | Deve acusar |
|---|---|---|
| Registro de auditoria editado | gatilho desligado, payload do 1º registro trocado, gatilho recolocado igual | cadeia de auditoria |
| Registro de auditoria apagado | idem, apagando o 1º registro (precisa de ≥ 2 registros) | cadeia de auditoria |
| Proteção do histórico removida | `DROP TRIGGER xp_ledger_no_delete` | proteções |
| XP forjado | `INSERT` de 5000 XP no ledger sem atividade correspondente | XP e atributos |
| Anexo alterado | anexo **sintético** criado na pasta temporária; 1 byte trocado depois de registrado | anexos |
| Arquivo danificado | cabeçalho da página-raiz da auditoria sobrescrito com lixo | arquivo do banco |

Anexos reais nunca são abertos para escrita. O banco real só é lido. O resultado vai para a
auditoria (`security.drill_run`). Pede confirmação antes de rodar.

## Auditoria (decisão S4)

Aba **Auditoria**: lista os registros mais recentes (até 300), com filtro por tipo, origem ou
conteúdo, e o estado da cadeia. **Exportar auditoria…** grava um JSON com todos os registros
(id, uuid, data, tipo, origem, conteúdo, `prev_hash`, `hash`) e o resultado da verificação —
dá para reconferir a cadeia fora do app. Gera `audit.exported`.

## Backups e recuperação (decisões S5–S6)

- **Verificar todos os backups:** valida cada zip por inteiro (estrutura, nomes seguros, SHA-256 de cada arquivo contra o manifesto, `integrity_check` e versão do banco interno). Gera `backup.verified`.
- **Copiar backup selecionado para…:** copia para a pasta escolhida (ex.: pendrive), confere a cópia byte a byte por SHA-256 e grava ao lado um `<arquivo>.sha256`. Nunca sobrescreve (cria `-2`, `-3`…), recusa a própria pasta de backups e backups inválidos. Gera `backup.exported`.
- **Restaurar o último backup válido:** procura, do mais novo para o mais antigo, o primeiro backup que passa na validação completa e oferece restaurá-lo (com confirmação). A restauração é a mesma da página Backup: salva antes um backup de segurança do estado atual.

## Revisão de permissões (decisão S7)

| Item | Atenção quando |
|---|---|
| Administrador | o app está rodando elevado (não precisa) |
| Local dos dados | fora da sua pasta de usuário, ou dentro do OneDrive (sincronizar um banco aberto pode corrompê-lo) |
| Pasta gravável | não dá para gravar (erro) |
| Backup recente | nenhum backup, ou o último tem mais de 7 dias |
| Cópia externa | nunca foi feita uma cópia para fora (`backup.exported`) |
| IA | endereço externo configurado |
| Consentimentos de envio | cada host autorizado — com ação **Revogar consentimento** |
| Chaves salvas | cada provedor com chave no Gerenciador de Credenciais — com ação **Remover chave salva** (o valor nunca é exibido) |
| Logs | informativo: só eventos técnicos, sem chaves nem textos da IA |

## Eventos de auditoria novos

`security.integrity_checked`, `security.drill_run`, `audit.exported`, `backup.verified`,
`backup.exported` e `ai.consent_revoked` (também pela revisão de permissões).

## Testes

- `tests/integration/test_security.py`: banco saudável passa em tudo; estorno continua consistente; anexos alterados/ausentes/soltos; adulteração direta num banco **de teste**; os 6 cenários do teste em cópias são detectados, os dados reais ficam intactos e as cópias somem; trava de segurança quando a cópia coincidiria com o banco; exportação da auditoria; verificação, cópia e recuperação de backups; revisão de permissões e revogação.
- `tests/ui/test_security_ui.py`: as quatro abas pela interface.
