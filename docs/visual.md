# Experiência visual e notificações (Fase 5)

Código: `domain/notifications.py`, `persistence/migrations/m0005_notifications.py`,
`services/notification_service.py`, `ui/controllers/notifications.py`, `ui/widgets/notifications.py`,
`ui/pages/notifications_page.py`, `ui/theme.py`, `ui/main_window.py`, `ui/pages/dashboard.py`.

## Decisões (V1–V8)

| # | Decisão |
|---|---|
| V1 | Notificações são **gravadas** (tabela `notification`): identificador, tipo, prioridade, título, conteúdo, data, estado de leitura, origem e configuração visual (ícone e cor). Nada é apagado; o único UPDATE aceito marca como lida, uma vez (trigger). |
| V2 | Elas são derivadas: o fato real já está na auditoria. Por isso publicar ou ler uma notificação **não** gera evento de auditoria. |
| V3 | Prioridade decide a apresentação: **importante** → área central "holográfica" por alguns segundos (não bloqueia; fecha com clique ou Esc; fila); **normal** → aviso discreto no canto (até 3 empilhados); **baixa** → só histórico e contador. |
| V4 | Frequência configurável: *todas*, *só as importantes* ou *nenhuma* (só histórico). Mesmo em silêncio, a ação do usuário recebe resposta na barra de status. |
| V5 | Contra excesso de alertas: o mesmo aviso em menos de 30 s é ignorado; avisos com `dedupe_key` (ex.: "Reavaliação disponível para o Rank D", "Rank alcançado: D") aparecem **uma única vez**, para sempre. |
| V6 | Animações moderadas e opcionais: transição suave de página (160 ms), entrada/saída da área central e dos avisos, barra de XP animada. "Desativar animações" deixa tudo instantâneo; "Reduzir efeitos" tira brilho, transparências e opacidade animada. |
| V7 | Personalização: o **tema equipado** (item da Coleção) troca a cor de destaque de toda a interface; **tamanho da fonte** de 90% a 140%. |
| V8 | Navegação agrupada (Personagem, Prática, Aprendizagem, Sistema), sino com contador de não lidas e atalhos de teclado. |

## Tipos de notificação

| Tipo | Ícone | Prioridade | Quando |
|---|---|---|---|
| Despertar concluído | ◈ | importante | fim do Despertar |
| Nível aumentado | ▲ | importante | resultado com subida de nível |
| Novo rank | ♛ | importante | rank mudou (uma vez por rank) |
| Habilidade desbloqueada / dominada | ◆ / ✦ | importante | resultado que muda o estado |
| Missão oculta descoberta | ✧ | importante | sincronização |
| Dungeon concluída / Boss derrotado / não superado | ⚔ / ☠ / ✖ | importante | conclusão |
| Projeto concluído | ⚙ | importante | conclusão |
| Reavaliação disponível | ⚑ | importante | critérios cumpridos (uma vez por rank) |
| Missão concluída / desbloqueada | ✔ / ✉ | normal | conclusão / sincronização |
| Conquista / título / evento | ★ / ♜ / ✺ | normal | sincronização |
| Item obtido | ◎ | baixa | sincronização |
| Resultado (atividade, evidência, estorno…) | ● | normal | ações do usuário |

## Atalhos

| Tecla | Ação |
|---|---|
| Ctrl+1 … Ctrl+9 | Primeiras nove páginas (Painel, Personagem, Coleção, Notificações, Missões, Dungeons, Eventos, Projetos, Cursos) |
| Ctrl+Shift+N | Notificações |
| F5 | Recarregar os dados |
| Esc | Fechar a mensagem central |
| F1 | Tutorial da tela aberta |
| Ctrl + roda do mouse, Ctrl+= / Ctrl+- | Aumentar / diminuir a escala da interface (zoom, de 10 em 10%) |
| Ctrl+0 | Escala da interface em 100% |

## Configurações novas (`settings.json`)

| Campo | Padrão | Valores |
|---|---|---|
| `notifications_mode` | `all` | `all`, `important`, `silent` |
| `toast_seconds` | `5` | 2–15 |
| `font_scale` | `100` | 90–140 (%) |
| `tutorials_enabled` | `true` | mostrar o tutorial na primeira visita a cada tela |
| `tutorials_seen` | `""` | telas já apresentadas, separadas por vírgula |
| `sounds_enabled` | `true` | tocar efeitos sonoros |
| `sound_volume` | `40` | 0–100 (%) |
| `sound_interface` | `false` | sons de clique e rolagem (desligados por padrão desde a v0.6.0, inclusive para quem já usava) |
| `background` | `veias` | `veias`, `descargas` |
| `accent_color` | `azul` | `verde`, `vermelho`, `azul`, `roxo`, `rosa`, `custom` |
| `custom_color` | `#4cc3ff` | `#RRGGBB` (usada com `custom`) |
| `border_style` | `giro` | `giro`, `respira`, `corrente`, `holo` |
| `sound_typing` | `false` | som por letra quando o Sistema escreve |
| `sounds_folder` | `""` | pasta com sons personalizados (opcional) |

Valor inválido em um campo volta ao padrão **só naquele campo** (com aviso no log).

## Tutoriais de uso (v0.3.0)

Cada uma das 21 telas tem um tutorial curto, passo a passo (`content/tutorials.py`), numa janela não modal
com **Anterior / Próximo / Concluir**.

- **Automático:** na primeira visita a cada tela (depois que os dados carregam), o tutorial abre sozinho e a
  tela é marcada como vista em `tutorials_seen`. Se outro diálogo estiver aberto (por exemplo, o Despertar),
  ele não abre e espera a próxima visita.
- **Ligar/desligar:** pela caixa "Mostrar tutoriais automaticamente…" da própria janela (grava na hora) ou em
  **Configurações → Tutoriais** (grava ao clicar em Salvar).
- **Rever:** o botão **"? Tutorial desta tela"** no menu lateral e a tecla **F1** mostram o tutorial da tela
  aberta a qualquer momento, mesmo com os automáticos desligados. "Rever todos os tutoriais" limpa a lista de
  vistos e religa os automáticos.
- Salvar o formulário de Configurações mantém a lista de vistos; o autoteste não abre tutoriais.

## Efeitos sonoros (v0.5.0 — substituídos na v0.6.0)

Os sons são **originais**: sintetizados pelo próprio app (`ui/sound.py`, senos, harmônicos e envelopes), sem
copiar áudio de nenhuma obra. Ficam em `<dados>\cache\sounds` como WAV com o volume aplicado e tocam pelo
`winsound` do Windows, sem travar a interface.

| Som | Quando toca |
|---|---|
| clique | botões, listas, tabelas e caixas de seleção (botão esquerdo) |
| rolagem | roda do mouse (no máximo a cada 90 ms) |
| aviso | notificação importante sem som próprio |
| notificação | aviso comum (canto da tela) |
| sucesso | missão, Dungeon, projeto ou evento concluído; habilidade desbloqueada; conquista |
| subir de nível | nível, rank, habilidade dominada, Boss vencido, Despertar |
| erro | habilidade perdida, Boss reprovado, laboratório reprovado |

Um som mais importante não é cortado por um menos importante. Notificações no modo "silencioso" (que vão só
para o histórico) não tocam som. **Configurações → Sons:** liga/desliga geral, sons de interface à parte,
volume e **Testar som**. Se o Windows não conseguir tocar, os sons se desligam até o app reiniciar, sem erro.

## Visual A3 (v0.6.0)

Tudo é desenhado pelo próprio app com QPainter (`ui/effects.py` e `ui/chrome.py`) — nenhuma imagem ou som
de terceiros, nada copiado de anime.

- **Janela sem moldura do Windows**: barra de título própria (arrastar move; duplo clique maximiza;
  minimizar, maximizar e fechar). Abre maximizada. Pelas bordas (6 px) dá para redimensionar.
- **Fundo animado** (Configurações → Aparência): **Veios** (linhas ramificadas com pulsos de luz) ou
  **Descargas** (a energia salta trechos dos fios e às vezes pula para um fio vizinho). As linhas são
  desenhadas uma vez em três camadas; a cada quadro só as camadas derivam e os brilhos são desenhados.
- **Painéis chanfrados** com o nome da tela no topo (sem colchetes desde a v0.7.1) e **contorno animado**: Luz girando (padrão),
  Respiração, Corrente contínua ou Holograma. Os diálogos ganham a mesma moldura automaticamente.
- **Cor do Sistema**: verde, vermelho, azul (padrão), roxo, rosa ou **Personalizada (RGB)**. A paleta
  inteira (brilho, linhas, painéis) é derivada dessa cor. Os temas da coleção não mudam mais a cor do app.
  Cores com significado (ganho verde, perigo vermelho, recompensa dourada) continuam fixas.
- **Aviso do Sistema**: o aviso central abre a partir de uma linha de luz, as barras se afastam, o ícone
  aparece e o texto é digitado letra por letra; fecha com clique, Esc ou sozinho alguns segundos depois.
- **Desempenho**: um único relógio (~30 quadros/s) move tudo e para quando a janela está minimizada;
  os contornos redesenham só a faixa da borda; atrás do painel central o fundo é atualizado em quadros
  alternados. **Reduzir efeitos** desliga o fundo animado e os contornos animados; **Ativar animações**
  desligado mostra tudo parado e o aviso aparece pronto.

### Sons (v0.6.0)

Sons de evento **originais**, criados por síntese própria; os geradores estão em `tools/sounds/`
(`python -I tools/sounds/build_app_sounds.py` recria os arquivos de `ui/sounds/` byte a byte).

| Som | Quando toca |
|---|---|
| subir de nível (Ressonância, Lá3) | nível aumentou, Despertar concluído |
| rank (grave) | rank subiu |
| missão concluída (acorde) | missão, Dungeon, Boss, projeto ou evento concluído |
| insígnia | habilidade desbloqueada ou dominada, conquista, título, descoberta oculta |
| nova missão | missão, evento ou habilidade disponível |
| falhou | habilidade perdida, Boss reprovado, laboratório reprovado |
| XP (mini) | resultado comum com XP |
| aviso (grave) | outras notificações importantes |
| digitação (eco seco) | uma batida por letra enquanto o aviso digita — **desligado por padrão** |
| clique / rolagem | sons de interface — **desligados por padrão** |

O `winsound` toca um som por vez: com a digitação ligada, o som do evento começa na hora e uma versão
misturada (som + batidas alinhadas às letras) entra no mesmo ponto, sem recomeçar.

**Pasta de sons personalizados** (opcional): coloque WAV PCM 16 bits com os nomes `aviso.wav`,
`falhou.wav`, `nova_missao.wav`, `insignia.wav`, `concluida.wav`, `xp.wav`, `rank.wav`, `nivel.wav`,
`digitar.wav`, `clique.wav` ou `rolagem.wav`. Cada arquivo encontrado substitui o som padrão; arquivos
inválidos são ignorados (fica o padrão). Os arquivos ficam só no seu computador.

## Painel (v0.8.0)

O Painel segue o modelo A3 aprovado (`design/v0.6.0/A3/A3-status.png`), com janelas do Sistema soltas
(sem a moldura grande por fora) e títulos **sem colchetes**:

- **STATUS** — hexágono do rank, nível grande com brilho, NOME / TÍTULO (equipado) / FOCO (disciplina com
  mais XP), barra de XP; **atributos** com ícone de traço próprio e sigla (INT, CON, LÓG, RES, DIS, ADA, TÉC),
  valor e o ganho de hoje em verde (+1); **equipados**: título, insígnia, moldura e tema.
- **MISSÃO DIÁRIA** — cada diária com [feito/total] (verde quando concluída), recompensas e a sequência de
  dias seguidos com atividade. Não concluir não tira nada.
- **PORTAIS** — laboratórios com revisão vencida (ENTRAR abre o laboratório) e dungeons/boss em andamento,
  disponíveis ou bloqueadas (com o requisito); o círculo mostra o rank pela dificuldade (E ciano, D verde,
  C ouro, B laranja, A vermelho).
- **SISTEMA** — o resumo de hoje, o estado do banco (integridade, auditoria, backups) e os eventos recentes.

Em janelas estreitas (ou com zoom alto) as janelas ficam numa coluna só, com rolagem. A página **Personagem**
usa a mesma janela STATUS, com os totais de XP, e uma janela de Objetivos.

### Outras telas (v0.8.0)

Seguem os modelos aprovados (`design/v0.8.0/telas/`), sem a moldura externa e com filtros em "chips":

- **Missões** — linhas com etiqueta colorida por tipo (diária, principal, secundária, especial), [feito/total]
  e XP; o detalhe tem as etapas marcáveis e as recompensas em etiquetas.
- **Dungeons** — portais em cartões (círculo do rank pela dificuldade, barra de etapas ou "bloqueada"); o
  detalhe mostra o caminho de etapas até o chefe (★).
- **Habilidades** — árvore de hexágonos de cima para baixo; linhas verdes quando o pré-requisito já foi liberado.
- **Laboratórios** — círculo do rank (pelo tempo estimado), situação colorida (novo, revisão vencida, aprovado,
  reprovado) e a janela Revisões com os próximos 7 dias.
- **Troféus** — contagem por nível (bronze, prata, ouro, platina), grade da disciplina e o troféu escolhido
  em destaque, com o progresso na disciplina.

As listas continuam sendo as mesmas por baixo (teclado, seleção e atalhos iguais); só o desenho mudou.

### Zoom da interface (v0.8.0)

"Escala da interface (zoom)" nas Configurações (70% a 170%), ou Ctrl + roda do mouse / Ctrl+= / Ctrl+- /
Ctrl+0 em qualquer tela. Muda na hora e fica salvo. Textos seguem o QSS; os desenhos (hexágono, nível,
ícones, portais) recalculam o tamanho.

## Limites conhecidos

- Os ícones são caracteres Unicode (consistentes no Windows 11 com Segoe UI Symbol); não há conjunto de ícones próprio.
- O Aviso do Sistema é desenhado dentro da janela: com o app minimizado, ela não aparece no Windows (notificações do sistema operacional ficaram de fora de propósito).
