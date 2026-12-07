"""Tutoriais de uso: um passo a passo curto para cada tela do SYSTEM.

Os tutoriais aparecem sozinhos na primeira vez que você abre cada tela (dá para desligar em
Configurações) e podem ser revistos a qualquer momento pelo botão "Tutorial desta tela" ou pela tecla F1.
O texto é do próprio app; a chave de cada tutorial é a chave da página na navegação.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Step:
    title: str
    text: str


@dataclass(frozen=True)
class Tutorial:
    title: str
    steps: tuple[Step, ...]


TUTORIALS: dict[str, Tutorial] = {
    "dashboard": Tutorial("Bem-vindo ao SYSTEM", (
        Step("O que é o SYSTEM",
             "Um app para organizar seus estudos de TI como um RPG: você ganha XP, sobe de nível e de rank "
             "com atividades reais — estudar, responder questionários, fazer missões e projetos. "
             "Tudo fica neste computador; nada é enviado para a internet sem sua autorização."),
        Step("Navegação",
             "Use o menu à esquerda. As telas estão em quatro grupos: Personagem, Prática, Aprendizagem e "
             "Sistema. Atalhos: Ctrl+1 a Ctrl+9 abrem as primeiras telas, F5 atualiza os dados e "
             "Ctrl+Shift+N abre as notificações."),
        Step("Este painel",
             "Mostra a saúde do Sistema: versão, integridade do banco, cadeia de auditoria e o último "
             "backup, além dos eventos recentes. Se algo aparecer como problema, veja a tela Segurança."),
        Step("Primeiro passo",
             "Vá em Personagem e clique em \"Iniciar Despertar\": você informa seus objetivos e quanto "
             "já sabe de cada disciplina. Depois disso as missões, habilidades e trilhas são liberadas."),
        Step("Tutoriais",
             "Cada tela tem um tutorial como este. Ele aparece na primeira visita; para rever, clique em "
             "\"Tutorial desta tela\" no menu lateral ou aperte F1. Para não mostrar mais sozinho, desmarque a opção "
             "abaixo ou vá em Configurações → Tutoriais."),
    )),
    "character": Tutorial("Personagem", (
        Step("Despertar",
             "Se o Despertar estiver pendente, clique em \"Iniciar Despertar\". A autoavaliação que você "
             "fizer ali aparece separada e nunca conta como domínio real."),
        Step("Nível, rank e XP",
             "A barra mostra o XP do nível atual e quanto falta para o próximo. O rank só sobe pela "
             "Reavaliação: XP sozinho nunca promove o rank."),
        Step("Registrar atividade",
             "Estudou algo fora do app? Use \"Registrar atividade\" e descreva o que fez. O XP do dia pode "
             "ter um teto (ajustável em Configurações)."),
        Step("Atributos e objetivos",
             "Os atributos são indicadores de jogo calculados das suas atividades, não medidas reais. "
             "Passe o mouse sobre cada um para ver de onde vieram os pontos."),
    )),
    "collection": Tutorial("Coleção", (
        Step("Conquistas e títulos",
             "Conquistas são liberadas pelo seu progresso e nunca são retiradas. Use as abas para ver "
             "conquistas, títulos e itens."),
        Step("Equipar",
             "Selecione um título obtido e clique em \"Usar título\", ou um item e clique em \"Equipar\". "
             "Eles aparecem no seu Personagem."),
        Step("Só cosmético",
             "Títulos e itens não dão XP nem atalhos de progressão. Nada aqui é comprado."),
    )),
    "trophies": Tutorial("Troféus", (
        Step("Troféus por domínio",
             "Cada disciplina tem um troféu por tópico do guia, por laboratório, por habilidade dominada "
             "(quando a disciplina tem árvore) e pelos níveis 5, 10 e 20. O Mestre exige todos os outros."),
        Step("Como obter",
             "Ao registrar uma atividade, escolha o Tópico do guia e informe a duração: ao somar 60 minutos "
             "no tópico, o troféu dele é obtido. Os outros vêm dos laboratórios aprovados e do seu nível."),
        Step("Sem XP",
             "Troféus não dão XP nem atalhos. Uma vez obtido, o troféu não é retirado."),
    )),
    "notifications": Tutorial("Notificações", (
        Step("Histórico",
             "Toda mensagem do Sistema fica guardada aqui. Nada é apagado; você só marca como lida."),
        Step("Ler e marcar",
             "Use \"Somente não lidas\" para filtrar, \"Marcar como lida\" na selecionada ou \"Marcar todas "
             "como lidas\". O sino no menu lateral mostra quantas faltam."),
        Step("Quantidade de avisos",
             "Em Configurações → Notificações você escolhe entre todos os avisos, só os importantes ou "
             "silencioso, e quanto tempo cada aviso fica na tela."),
    )),
    "missions": Tutorial("Missões", (
        Step("Tipos de missão",
             "Diárias, principais, secundárias, especiais e ocultas. Selecione uma na lista para ver "
             "objetivo, etapas, requisitos e recompensas."),
        Step("Aceitar e avançar",
             "Clique em \"Aceitar\" para começar e marque as etapas conforme for fazendo."),
        Step("Concluir",
             "\"Concluir…\" pede o que você entregou (descrição, link, anexos). O XP é concedido uma única "
             "vez e respeita o teto diário."),
        Step("Outras ações",
             "\"Cancelar missão\" pede um motivo (fica no histórico); \"Arquivar\" tira da lista as já "
             "encerradas. \"Nova missão…\" cria uma missão sua."),
    )),
    "dungeons": Tutorial("Dungeons e Boss", (
        Step("O que são",
             "Laboratórios práticos de várias etapas (Dungeons) e desafios integradores (Boss)."),
        Step("Como fazer",
             "Aceite, faça as etapas e, ao concluir, envie um relatório. O Boss também pede uma "
             "autoavaliação por rubrica."),
        Step("Dica",
             "Anexe prints, scripts ou o link do repositório: são a prova do que você fez."),
    )),
    "events": Tutorial("Eventos", (
        Step("Eventos temáticos",
             "Um evento por período (semanal ou quinzenal), com objetivos medidos pelas suas atividades "
             "registradas dentro do período."),
        Step("Resgatar",
             "Quando os objetivos estiverem cumpridos, clique em \"Resgatar conclusão\" para receber a "
             "recompensa."),
        Step("Sem penalidade",
             "Eventos expiram sem tirar nada de você. Dá para mudar a frequência ou desativar em "
             "Configurações → Prática."),
    )),
    "projects": Tutorial("Projetos", (
        Step("Cadastrar",
             "\"Novo projeto…\" registra objetivos, tecnologias, etapas, repositório e habilidades "
             "envolvidas."),
        Step("Acompanhar",
             "\"Iniciar\" coloca o projeto em andamento; marque as etapas conforme avança e use "
             "\"Anexar…\" para guardar arquivos."),
        Step("Concluir",
             "\"Concluir…\" encerra o projeto e gera o XP. Projetos arquivados não podem ser reativados."),
    )),
    "courses": Tutorial("Cursos e certificações", (
        Step("Seus cursos",
             "Registre cursos livres, certificados de conclusão, credenciais práticas e certificações "
             "oficiais com \"Novo…\"."),
        Step("Do catálogo",
             "Na tela \"Catálogo de cursos\" (Aprendizagem) há cursos gratuitos com certificado. "
             "\"Registrar em Cursos…\" cria o registro aqui já preenchido."),
        Step("Concluir com prova",
             "Ao terminar, edite o curso como concluído e use \"Anexar certificado…\". O SYSTEM não valida "
             "certificados sozinho: o anexo é a sua prova."),
    )),
    "skills": Tutorial("Habilidades", (
        Step("Árvore",
             "Escolha a disciplina no topo. Cada bloco é uma habilidade; a cor mostra o estado (bloqueada, "
             "disponível, estudando, praticada…). As setas são pré-requisitos."),
        Step("Estudar",
             "Clique numa habilidade e em \"Estudar\": abre um resumo de revisão e os links das fontes "
             "oficiais e dos cursos gratuitos."),
        Step("Provar que sabe",
             "\"Fazer questionário\" testa o que você aprendeu e \"Registrar evidência…\" guarda um "
             "exercício, laboratório ou projeto. São as evidências que mudam o estado da habilidade."),
        Step("Personalizar",
             "\"Nova habilidade…\" e \"Nova pergunta…\" deixam você ampliar o conteúdo. "
             "\"Estornar evidência…\" corrige um registro errado sem apagar o histórico."),
    )),
    "tracks": Tutorial("Trilhas", (
        Step("Trilhas",
             "Cada disciplina tem a trilha \"Fundamentos de …\", com um conteúdo por habilidade na ordem "
             "dos pré-requisitos. Escolha a trilha à esquerda."),
        Step("Estudar um conteúdo",
             "Selecione o conteúdo e clique em \"Estudar\" para ver o material. \"Iniciar\" marca o início; "
             "\"Marcar como estudado\" conclui e concede XP uma única vez."),
        Step("Criar",
             "\"Nova trilha…\" e \"Novo conteúdo…\" montam trilhas suas, com links de sua escolha."),
    )),
    "catalog": Tutorial("Catálogo de cursos", (
        Step("O catálogo",
             "Cursos gratuitos com certificado ou selo (Cisco Networking Academy, Microsoft Learn, AWS, "
             "Linux Foundation, Kaggle, Fundação Bradesco, IBM…) e as certificações oficiais."),
        Step("Filtrar e abrir",
             "Use \"Mostrar\" para ver só os gratuitos ou uma área. \"Abrir site oficial\" abre o curso no "
             "seu navegador; a inscrição e o curso acontecem lá."),
        Step("Registrar",
             "\"Registrar em Cursos…\" cria o curso como planejado na tela Cursos. Preços de exames mudam: "
             "confira no site antes de pagar."),
    )),
    "reviews": Tutorial("Revisões", (
        Step("Repetição espaçada",
             "Perguntas que você já respondeu entram em caixas. Acertar sobe de caixa (revisão mais "
             "espaçada); errar volta para a primeira."),
        Step("Revisar",
             "Clique em \"Iniciar revisão\" quando houver perguntas para hoje. Sessões com 5 ou mais "
             "respostas concedem XP."),
        Step("Lacunas",
             "Anote dúvidas e pontos fracos como lacunas e feche-as quando resolver."),
    )),
    "labs": Tutorial("Laboratórios", (
        Step("Prática que valida o estudo",
             "Cada disciplina tem pelo menos um laboratório: consultas SQL rodam num banco de teste, código "
             "Python roda e é comparado com a saída esperada, e perguntas de comando ou cálculo têm resposta exata."),
        Step("Roteiros guiados",
             "Quando o app não consegue corrigir sozinho (ex.: montar um servidor), o laboratório é um roteiro: "
             "marque os passos e escreva um relatório. É autodeclarado."),
        Step("Revisão espaçada",
             "Aprovou? O laboratório volta em 3, 7, 14, 30 e 60 dias. Reprovou? Volta amanhã, sem perder nada. "
             "Use o filtro \"Revisões vencidas\"; o número no menu mostra quantas estão para hoje."),
        Step("XP e evidências",
             "A 1ª aprovação dá XP de laboratório e, se o laboratório for ligado a uma habilidade desbloqueável, "
             "registra evidência. Revisões vencidas aprovadas dão um XP menor."),
    )),
    "disciplines": Tutorial("Disciplinas", (
        Step("Visão por disciplina",
             "Nível e XP de cada disciplina. A autoavaliação do Despertar aparece separada e não conta "
             "como domínio."),
        Step("Estudar qualquer disciplina",
             "Selecione uma disciplina e clique em \"Estudar\": abre o guia com o que é, a ordem de estudo, um "
             "exercício para começar, links oficiais e cursos gratuitos. Vale para todas as 81 disciplinas."),
        Step("Filtro e detalhes",
             "\"Mostrar só disciplinas com XP\" esconde as que você ainda não começou. \"Ver detalhes…\" mostra "
             "habilidades, avaliações e lacunas; lá também há \"Estudar a disciplina\" e \"Estudar habilidade\"."),
        Step("Nova disciplina",
             "\"Nova disciplina…\" cria uma disciplina sua dentro de uma área."),
    )),
    "reevaluation": Tutorial("Reavaliação", (
        Step("Como o rank sobe",
             "Cada rank tem critérios explícitos (XP, habilidades, missões…). A tela mostra o que já foi "
             "cumprido e o que falta."),
        Step("Exame",
             "Quando tudo estiver cumprido, \"Iniciar Reavaliação\" abre o exame com perguntas e desafios "
             "práticos."),
        Step("Sem perda",
             "Uma tentativa malsucedida nunca remove XP, níveis, habilidades ou conquistas. Revise as "
             "habilidades indicadas e tente de novo."),
    )),
    "ai": Tutorial("Agente de IA (opcional)", (
        Step("Opcional",
             "O SYSTEM funciona inteiro sem IA. Para usar, clique em \"Configurar…\" e aponte para um "
             "servidor local como o LM Studio (ex.: http://localhost:1234/v1)."),
        Step("Pedidos",
             "Escolha o tipo de pedido, a habilidade e escreva o tema ou a dúvida; clique em \"Enviar à IA\". "
             "Revise sempre a resposta antes de confiar."),
        Step("Sugestões",
             "Perguntas sugeridas pela IA ficam em \"Sugestões pendentes\": você importa ou descarta. A IA "
             "nunca dá XP, nunca cria evidências e nunca altera seus dados sozinha."),
        Step("Privacidade",
             "Endereços fora deste computador só recebem dados com o seu consentimento, e chaves ficam no "
             "Gerenciador de Credenciais do Windows."),
    )),
    "history": Tutorial("Histórico", (
        Step("Tudo rastreável",
             "Cada atividade e cada lançamento de XP mostra de onde veio."),
        Step("Corrigir",
             "Registrou algo errado? Selecione e use \"Estornar selecionada…\" com um motivo. Nada é "
             "apagado: a correção fica registrada."),
    )),
    "security": Tutorial("Segurança", (
        Step("Integridade",
             "\"Verificar integridade\" confere o banco, os anexos e a cadeia de auditoria."),
        Step("Auditoria",
             "Todo registro que muda dados fica numa cadeia com hash: alterar ou apagar um registro "
             "quebra a cadeia. Você pode filtrar e exportar."),
        Step("Teste de adulteração",
             "Roda cenários de ataque em cópias temporárias para mostrar que o Sistema detecta "
             "alterações. O banco real só é lido."),
    )),
    "backup": Tutorial("Backup e restauração", (
        Step("Criar",
             "\"Criar backup agora\" guarda o banco e os anexos num .zip verificado. Há também um backup "
             "automático por dia (Configurações → Backup)."),
        Step("Restaurar",
             "\"Restaurar selecionado…\" ou \"Restaurar de arquivo…\" voltam a um backup. Antes, o estado "
             "atual é salvo num backup de segurança."),
        Step("Guardar fora",
             "\"Abrir pasta de backups\" mostra os arquivos. Copie alguns para um pendrive ou nuvem de vez "
             "em quando."),
    )),
    "settings": Tutorial("Configurações", (
        Step("Preferências",
             "Animações, tamanho da fonte, notificações e backup automático. Clique em \"Salvar\" para "
             "aplicar."),
        Step("Tutoriais",
             "Em \"Tutoriais\" você liga ou desliga os tutoriais automáticos e pode rever todos desde o "
             "início. O botão \"Tutorial desta tela\" e a tecla F1 funcionam sempre."),
        Step("Progressão e prática",
             "O teto diário de XP e as missões diárias e eventos ficam no banco, com histórico; cada "
             "grupo tem o seu botão de salvar."),
    )),
}


def tutorial_for(page_key: str) -> Tutorial | None:
    return TUTORIALS.get(page_key)
