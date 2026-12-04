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
| `sound_interface` | `true` | sons de clique e rolagem |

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

## Efeitos sonoros (v0.5.0)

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

## Painel

O Painel mostra o dia num relance: nível e rank (com XP de hoje), diárias concluídas, revisões pendentes,
evento ativo e notificações não lidas; abaixo, o estado do Sistema (banco, integridade, auditoria, backups).

## Limites conhecidos

- Não há sons.
- Os ícones são caracteres Unicode (consistentes no Windows 11 com Segoe UI Symbol); não há conjunto de ícones próprio.
- A área central é um painel dentro da janela: com o app minimizado, ela não aparece no Windows (notificações do sistema operacional ficaram de fora de propósito).
