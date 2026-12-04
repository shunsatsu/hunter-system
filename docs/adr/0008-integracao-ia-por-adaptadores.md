# ADR-0008 — IA opcional por adaptadores

- **Status:** Aceita (2026-12-03) · Item D12 · Implementação: Fase 6

## Contexto
O usuário usa LM Studio (`http://localhost:1234/v1`, modelo `qwen/qwen3-4b-2507`, GPU AMD RX 9060 XT 16 GB). O app deve funcionar sem IA e sem internet.

## Problema
Como integrar provedores de IA sem acoplar regras de negócio a eles e sem dar autoridade à IA?

## Alternativas consideradas
1. **Interface `AIProvider` + adaptador OpenAI-compatível via `urllib` (stdlib)** — cobre LM Studio, Ollama (`/v1`) e APIs externas compatíveis.
2. SDKs oficiais de cada provedor. Mais recursos; várias dependências e acoplamento.
3. `httpx` como cliente. Streaming mais confortável; uma dependência a mais. Reavaliar se o streaming for necessário.

## Decisão
Opção 1, mais `NullProvider` quando a IA estiver desligada.
- A IA devolve JSON validado por esquema; saída inválida é descartada com mensagem clara.
- Saídas viram `ai_suggestion` pendente → revisão do usuário → validação pelo serviço de regras. A IA nunca acessa o banco nem executa comandos.
- Nota sugerida pela IA é evidência rotulada "avaliada por IA", nunca "validada".
- Chamadas só sob demanda, em thread separada, com timeout. Comportamento de descarregar o modelo no LM Studio (TTL/JIT) será verificado na Fase 6.
- Credenciais externas no Windows Credential Manager via `keyring` (dependência aprovada para a Fase 6). Envio a provedor externo exige consentimento por provedor.

## Consequências
Funcionalidades de IA ficam ocultas quando desligadas; nada essencial depende delas.

## Revisão futura
Se for preciso streaming ou ferramentas (function calling) complexas.

## Notas de implementação (Fase 6, 2026-12-04)
- **Credenciais sem `keyring`:** a gravação no Gerenciador de Credenciais usa a API nativa do Windows (`CredWriteW`/`CredReadW`/`CredDeleteW`) via `ctypes`, da biblioteca padrão. Mesmo resultado, nenhuma dependência nova (`bootstrap/credentials.py`).
- **Avaliação da IA não vira evidência:** decidimos ser mais restritivos que o texto acima — a avaliação é só uma sugestão de leitura ("opinião da IA"), sem registro de evidência, XP ou mudança de estado. Evidências continuam sendo só suas.
- **Descarregar o modelo:** LM Studio recebe `ttl` em cada pedido (descarga após tempo ocioso); Ollama recebe `keep_alive: 0` ao desconectar. Integração com servidores reais não pôde ser verificada (não estavam em execução); o protocolo foi testado contra um servidor falso local. Detalhes em [ai.md](../ai.md).
