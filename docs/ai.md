# Agente de IA (Fase 6)

A IA é **opcional** e começa **desligada**. O SYSTEM funciona inteiro sem ela e sem internet.
Ela é um tutor que **sugere**; quem decide e grava é sempre você, pelas regras normais do app.

## O que ela faz

| Tarefa | Precisa de habilidade? | Resultado |
|---|---|---|
| Explicar (tutor) | opcional (só contexto) | texto, exibido na hora |
| Criar exercício | sim | sugestão: título, enunciado, dicas, resultado esperado |
| Gerar questionário | sim | sugestão: 1–10 perguntas de múltipla escolha; você pode **importar** |
| Avaliar resposta | opcional | sugestão: resumo, pontos fortes, lacunas, nível 0–3 (**opinião**) |
| Recomendar próximos passos | não | sugestão: até 8 itens, a partir de números agregados |
| Simular entrevista | sim | sugestão: perguntas e o que uma boa resposta aborda |

Página: **Aprendizagem → Agente de IA**.

## Limites de autoridade (decisão I1)

A IA **não pode**: alterar o banco, conceder XP, desbloquear habilidades, mudar ranks, criar
evidência, afirmar verificação que não fez, executar comandos, instalar programas, mexer em
arquivos ou configurações, nem enviar dados para fora sem consentimento.

Como isso é garantido no código (não só no prompt):
- o provedor só recebe e devolve **texto**; não há ferramentas/funções expostas a ele;
- a resposta é validada por esquema (`domain/ai.py`); inválida → **descartada** e registrada como `invalid`;
- respostas estruturadas viram `ai_suggestion` com estado `pending`; só um clique seu aceita ou descarta (uma única vez — gatilho no banco);
- **importar perguntas** passa por `_add_question` do serviço de aprendizagem (mesmas validações de uma pergunta sua) e marca a explicação com "[Gerada por IA e revisada por você]". Importar **não** dá XP;
- **avaliação** é só opinião: não cria evidência, não muda estado da habilidade (decisão I2, mais restritiva que o texto original do ADR-0008, que admitia "evidência rotulada").

## Provedores (decisão I3)

Um único adaptador (`ai/providers.py`) fala o protocolo compatível com OpenAI usando só `urllib`
(nenhuma dependência nova):

| Provedor | Endereço padrão | Modelo padrão |
|---|---|---|
| LM Studio | `http://localhost:1234/v1` | `qwen/qwen3-4b-2507` |
| Ollama | `http://localhost:11434/v1` | `qwen3:4b` |
| API compatível com OpenAI | `https://api.openai.com/v1` | (informe) |

Segurança do cliente HTTP: sem redirecionamentos (a chave nunca é reenviada a outro servidor),
resposta limitada a 2 MB, tempo limite sempre definido, chave só no cabeçalho `Authorization`
e nunca em mensagens de erro ou log.

## Endereços e consentimento (decisão I4)

- "Local" = só esta máquina (`localhost`, `127.0.0.0/8`, `::1`). Um IP da rede de casa **não** é local.
- Endereço externo exige `https://`, não pode ter usuário/senha nem `?parâmetros` na URL.
- Antes do primeiro envio a um endereço externo você precisa marcar o consentimento **para aquele host:porta**. Trocar de endereço não herda o consentimento. Conceder/revogar fica na auditoria.

## O que é enviado (decisão I5)

Só o mínimo: o texto que você digitou, e — se escolher uma habilidade — nome, disciplina e
descrição dela. Para "Recomendar", apenas números agregados (rank, habilidades desbloqueadas,
questionários aprovados, revisões, missões, dias de estudo, lacunas abertas…). **Nunca**: seu
nome, metas pessoais, anexos, caminhos de arquivos, banco de dados ou chaves.

## Chaves de API (decisão I6)

Ficam **só** no Gerenciador de Credenciais do Windows (alvo `HunterSystem/ai/<provedor>`),
gravadas pela API nativa `CredWriteW` via `ctypes` (`bootstrap/credentials.py`). Não vão para
`ai.json`, banco, backup ou log. A auditoria registra apenas "a chave mudou". Para ver/remover
fora do app: Painel de Controle → Gerenciador de Credenciais → Credenciais do Windows.

## Configuração (decisão I7)

Arquivo `<dados>\settings\ai.json` (sem segredos). Arquivo inválido → IA desligada com aviso.

| Campo | Padrão | Faixa |
|---|---|---|
| provedor | desligada | off / lmstudio / ollama / openai_compat |
| tempo limite | 120 s | 5–600 |
| máx. tokens da resposta | 1200 | 64–8192 |
| temperatura | 0,4 | 0–1,5 |
| pedidos por dia | 50 | 1–1000 |
| máx. caracteres do texto | 4000 | 200–20000 |
| descarregar modelo após | 300 s | 0–3600 (0 = padrão do servidor) |
| conexão | só ao enviar pedidos | ou "manter conectado até desconectar" |

## Não manter o modelo carregado (decisão I8)

- O app só fala com o servidor quando você envia um pedido ou testa a conexão; nada roda em segundo plano.
- **LM Studio:** cada pedido leva `ttl` = "descarregar após" (s); o LM Studio descarrega o modelo sozinho depois desse tempo ocioso (modelos carregados sob demanda/JIT). Para liberar a GPU na hora, use *Eject* no LM Studio ou `lms unload` — o LM Studio não oferece descarga pela API compatível com OpenAI.
- **Ollama:** "Desconectar" envia `keep_alive: 0` para `/api/generate`, que descarrega o modelo.
- Provedor remoto: nada fica carregado nesta máquina.

## Registros (decisão I9)

Migração 0006:
- `ai_interaction` (append-only): tarefa, provedor, modelo, host, se saiu da máquina, situação (`ok`/`invalid`/`error`), erro, prompt e resposta (truncados em 8 000 / 20 000 caracteres), tokens, duração. Fica **só no seu computador** e entra nos backups.
- `ai_suggestion`: sugestões; decididas uma única vez; nunca apagadas.
- Auditoria (`audit_log`): `ai.request` (origem `ai`, **sem conteúdo**), `ai.config_changed`, `ai.key_changed`, `ai.consent_granted/revoked`, `ai.suggestion_accepted/dismissed`.

## Threads (decisão I10)

Pedidos rodam numa thread própria (`hunter-ai`), nunca na thread do banco nem na da interface:
um modelo lento não trava o app. Ao fechar, a fila da IA é cancelada.

## Como configurar o LM Studio

1. No LM Studio, baixe `qwen/qwen3-4b-2507` e ligue o servidor local (aba *Developer* → *Start Server*). A porta padrão é 1234, mas confira a que o LM Studio mostra (ex.: 1235).
2. No SYSTEM: Agente de IA → **Configurar…** → Provedor **LM Studio (local)** → ajuste o endereço para a porta do passo 1 (ex.: `http://localhost:1235/v1`) e o modelo → Salvar.
3. **Testar conexão** deve listar os modelos. Depois escolha uma tarefa e **Enviar à IA**.

## O que foi e o que não foi verificado

- ✅ Protocolo, validações, limites, consentimento, bloqueio de redirecionamento, tempo limite, registros e interface: testes automatizados contra um **servidor falso** compatível com OpenAI em `127.0.0.1` (`tests/fake_ai.py`, `tests/integration/test_ai_service.py`, `tests/ui/test_ai_ui.py`).
- ✅ Gerenciador de Credenciais: gravar/ler/apagar verificado uma vez num alvo de teste real (depois removido). Os testes automáticos usam um armazenamento em memória e nunca tocam no Windows.
- ✅ **LM Studio real (2026-12-04, LM Studio 1.2.4):** as 6 tarefas, pelo `AIService` com pasta de dados temporária, com `qwen/qwen3-4b-2507` (5 de 6 numa primeira rodada; a entrevista recebeu HTTP 400 enquanto o LM Studio se atualizava sozinho) e com `llama-3.2-3b-instruct` (6 de 6, de 3 a 5 s por tarefa depois de carregado). Em todas: respostas viraram sugestões pendentes e o ledger de XP ficou vazio.
- Qualidade observada: o Qwen3 4B acertou o conteúdo; o Llama 3.2 3B errou o gabarito de uma pergunta do questionário e cortou o "resultado esperado" do exercício. Por isso tudo passa pela sua revisão — prefira o Qwen3 4B quando a memória permitir.
- ⚠️ **Não verificado:** Ollama real e o efeito do `ttl` (descarregar após ocioso) — depende do servidor.

## Limitações conhecidas

- Importar um questionário grava pergunta por pergunta (cada uma na sua transação). Todas são pré-validadas antes, então uma falha no meio é improvável; se ocorrer, as já gravadas ficam e a sugestão continua pendente.
- Sem streaming: a resposta aparece inteira ao final.
- O limite diário conta pedidos com resposta, inválidos e com erro (testes de conexão não contam).
