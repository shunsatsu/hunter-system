"""Conteúdo inicial original da Fase 4: missões, Dungeons, Boss Challenges, conquistas,
títulos, itens cosméticos e eventos.

Critérios são tuplas (fato, mínimo) — ver domain/missions.py. Fatos por disciplina usam o
código da disciplina: "unlocked:python", "mastered:sql", "activities:linux".
Nenhum texto foi copiado de obras de terceiros.
"""

from __future__ import annotations

from dataclasses import dataclass, field

Crit = tuple[tuple[str, int], ...]


@dataclass(frozen=True)
class MissionT:
    code: str
    kind: str
    title: str
    description: str
    context: str = ""
    objective: str = ""
    difficulty: int = 1
    discipline: str | None = None
    skills: tuple[str, ...] = ()
    steps: tuple[str, ...] = ()
    resources: tuple[str, ...] = ()
    completion: str = ""
    reward: str | None = None
    items: tuple[str, ...] = ()
    requires: Crit = ()  # para ficar disponível (principais, Dungeons, Boss)
    unlock: Crit = ()  # para ser descoberta (especiais e ocultas)
    check: Crit = ()  # verificação automática no dia (diárias)


@dataclass(frozen=True)
class Item:
    code: str
    name: str
    description: str
    category: str  # badge | frame | theme | emblem
    rarity: str
    value: str = ""  # cor (#rrggbb) para molduras e temas


@dataclass(frozen=True)
class Achievement:
    code: str
    name: str
    description: str
    criteria: Crit
    item: str | None = None


@dataclass(frozen=True)
class Title:
    code: str
    name: str
    description: str
    category: str
    criteria: Crit
    effect: str
    item: str | None = None


@dataclass(frozen=True)
class EventT:
    code: str
    name: str
    theme: str
    description: str
    objectives: Crit
    items: tuple[str, ...] = field(default_factory=tuple)
    reward: str = "exercise"


# ====================================================================== missões
DAILY: tuple[MissionT, ...] = (
    MissionT("daily.study", "daily", "Estudar um conceito",
             "Marque um conteúdo como estudado hoje em qualquer trilha.",
             objective="Avançar um passo na trilha.", completion="Um conteúdo estudado hoje.",
             check=(("contents_studied", 1),)),
    MissionT("daily.review", "daily", "Revisão do dia",
             "Faça uma sessão de revisão espaçada hoje.",
             objective="Manter as perguntas antigas vivas na memória.", completion="Uma revisão concluída hoje.",
             check=(("reviews", 1),)),
    MissionT("daily.quiz", "daily", "Teste rápido",
             "Seja aprovado em um questionário de habilidade hoje.",
             completion="Um questionário aprovado hoje.", check=(("quizzes_passed", 1),)),
    MissionT("daily.exercise", "daily", "Resolver exercícios",
             "Registre uma evidência de exercício ou laboratório hoje.",
             completion="Uma evidência registrada hoje.", check=(("evidences", 1),)),
    MissionT("daily.log", "daily", "Registro de estudo",
             "Registre pelo menos uma atividade de estudo hoje.",
             completion="Uma atividade registrada hoje.", check=(("activities", 1),)),
    MissionT("daily.commands", "daily", "Praticar comandos",
             "Pratique 15 minutos no terminal: navegue, liste, filtre e leia arquivos.",
             discipline="linux", steps=("Abrir um terminal", "Usar ao menos 5 comandos diferentes", "Anotar um comando novo"),
             completion="Passos marcados por você."),
    MissionT("daily.docs", "daily", "Ler documentação",
             "Leia uma seção da documentação oficial de uma ferramenta que você usa.",
             steps=("Escolher a ferramenta", "Ler uma seção completa", "Escrever um resumo de 3 linhas"),
             completion="Passos marcados por você."),
    MissionT("daily.two_disciplines", "daily", "Dupla jornada",
             "Tenha atividade em duas disciplinas diferentes hoje.",
             completion="Atividades em 2 disciplinas hoje.", check=(("disciplines_active", 2),)),
)

MAIN: tuple[MissionT, ...] = (
    MissionT("main.python_fundamentals", "main", "Fundamentos de Python",
             "Domine a base da linguagem antes de partir para projetos.",
             context="Toda automação e todo back-end começam pelos fundamentos.",
             objective="Desbloquear as 5 primeiras habilidades de Python e entregar um script útil.",
             difficulty=2, discipline="python",
             skills=("python.basics", "python.control", "python.functions"),
             steps=("Desbloquear 5 habilidades de Python", "Escrever um script que resolva um problema seu",
                    "Publicar o script num repositório", "Escrever um README explicando o uso"),
             resources=("https://docs.python.org/pt-br/3/tutorial/",),
             completion="Habilidades desbloqueadas e relatório com o link do script.",
             requires=(("awakened", 1),)),
    MissionT("main.rest_api", "main", "Desenvolver uma API REST",
             "Construa uma API pequena com rotas de leitura e escrita, validação e testes.",
             context="APIs conectam sistemas; é a prova prática de back-end.",
             objective="Uma API com CRUD de um recurso, testada e documentada.",
             difficulty=4, discipline="python", skills=("python.modules", "python.testing", "sql.dml"),
             steps=("Modelar o recurso", "Implementar listar/criar/alterar/remover", "Validar entradas",
                    "Escrever testes automatizados", "Documentar as rotas"),
             completion="Relatório com repositório e resultado dos testes.",
             requires=(("unlocked:python", 6),)),
    MissionT("main.linux_server", "main", "Configurar um servidor Linux",
             "Prepare uma máquina virtual Linux pronta para receber serviços.",
             objective="Servidor com usuários, permissões, atualizações e um serviço ativo.",
             difficulty=3, discipline="linux", skills=("linux.users", "linux.services", "linux.packages"),
             steps=("Instalar a distribuição numa VM", "Criar usuário administrativo sem usar root",
                    "Atualizar pacotes", "Ativar um serviço com systemd", "Documentar o que foi feito"),
             completion="Relatório com comandos usados e evidências.",
             requires=(("unlocked:linux", 4),)),
    MissionT("main.db_model", "main", "Modelar um banco de dados",
             "Modele um domínio real (biblioteca, estoque, finanças) até a 3ª forma normal.",
             objective="Diagrama, DDL e consultas que respondam perguntas do domínio.",
             difficulty=3, discipline="sql", skills=("sql.modeling", "sql.ddl", "sql.joins"),
             steps=("Listar entidades e relacionamentos", "Normalizar até 3FN", "Escrever o DDL",
                    "Inserir dados de exemplo", "Escrever 5 consultas com JOIN"),
             completion="Relatório com o DDL e as consultas.",
             requires=(("unlocked:sql", 4),)),
    MissionT("main.git_flow", "main", "Versionar como um profissional",
             "Use Git num projeto real com branches, pull requests e histórico limpo.",
             difficulty=2, discipline="git", skills=("git.branches", "git.merge", "git.pr"),
             steps=("Criar repositório com .gitignore", "Trabalhar em 3 branches de funcionalidade",
                    "Resolver um conflito de merge", "Abrir e revisar um pull request"),
             completion="Relatório com o link do repositório.",
             requires=(("unlocked:git", 3),)),
    MissionT("main.network_lab", "main", "Mapear sua rede",
             "Entenda e documente a rede de casa: endereços, gateway, DNS e serviços.",
             difficulty=2, discipline="redes-de-computadores",
             skills=("redes-de-computadores.ipv4", "redes-de-computadores.dns", "redes-de-computadores.tools"),
             steps=("Descobrir IP, máscara e gateway", "Identificar o servidor DNS",
                    "Testar conectividade com ping e traceroute", "Desenhar o diagrama da rede"),
             completion="Relatório com o diagrama e os resultados dos testes.",
             requires=(("unlocked:redes-de-computadores", 3),)),
)

SIDE: tuple[MissionT, ...] = (
    MissionT("side.new_tech", "side", "Explorar uma tecnologia nova",
             "Escolha uma ferramenta que você nunca usou e faça um 'olá, mundo' com ela.",
             steps=("Escolher a tecnologia", "Instalar e executar um exemplo", "Anotar uma vantagem e uma limitação")),
    MissionT("side.related_concept", "side", "Conceito vizinho",
             "Estude um conceito relacionado a uma habilidade que você já desbloqueou.",
             steps=("Escolher a habilidade de partida", "Estudar o conceito relacionado", "Explicar a ligação entre os dois"),
             requires=(("skills_unlocked", 1),)),
    MissionT("side.optional_challenge", "side", "Desafio opcional",
             "Resolva o desafio prático de uma habilidade que ainda está em desenvolvimento.",
             steps=("Escolher a habilidade", "Resolver o desafio", "Registrar a evidência"),
             requires=(("awakened", 1),)),
    MissionT("side.improve_project", "side", "Melhorar um projeto existente",
             "Volte a um projeto antigo e melhore legibilidade, testes ou documentação.",
             steps=("Escolher o projeto", "Listar 3 melhorias", "Implementar ao menos uma", "Registrar o antes e depois"),
             requires=(("projects_completed", 1),)),
    MissionT("side.sql_puzzle", "side", "Quebra-cabeça SQL",
             "Responda com uma única consulta: qual cliente gastou mais em cada mês?",
             discipline="sql", difficulty=3,
             steps=("Montar uma tabela de exemplo", "Escrever a consulta com agregação", "Conferir o resultado"),
             requires=(("unlocked:sql", 3),)),
)

SPECIAL: tuple[MissionT, ...] = (
    MissionT("special.integration", "special", "Ponte entre disciplinas",
             "Crie algo que use Python e SQL juntos: um script que leia, grave e consulte um banco.",
             difficulty=4, skills=("python.files", "sql.dml"),
             steps=("Desenhar o fluxo de dados", "Implementar a gravação", "Implementar a consulta", "Tratar erros"),
             completion="Relatório com repositório e exemplo de execução.",
             unlock=(("unlocked:python", 4), ("unlocked:sql", 3)), items=("theme.emerald",)),
    MissionT("special.automation", "special", "Automação do administrador",
             "Escreva um script de shell que faça backup de uma pasta com data no nome e registro em log.",
             difficulty=4, discipline="linux", skills=("linux.shell", "linux.logs"),
             steps=("Escrever o script", "Agendar a execução", "Provar que o log registra sucesso e falha"),
             completion="Relatório com o script e o log.",
             unlock=(("unlocked:linux", 7),), items=("badge.automation",)),
    MissionT("special.mentor", "special", "Ensinar para aprender",
             "Escreva um tutorial curto sobre uma habilidade dominada, para alguém iniciante.",
             difficulty=3, steps=("Escolher a habilidade dominada", "Escrever o tutorial", "Pedir a alguém para seguir e anotar dúvidas"),
             completion="Relatório com o link do tutorial.",
             unlock=(("skills_mastered", 3),), items=("frame.mentor",)),
    MissionT("special.architect", "special", "Projeto de arquitetura",
             "Desenhe a arquitetura de um sistema com API, banco e implantação, com decisões justificadas.",
             difficulty=5, steps=("Definir requisitos", "Desenhar componentes", "Registrar 3 decisões (ADR)", "Revisar riscos"),
             completion="Relatório com o documento de arquitetura.",
             unlock=(("title:architect", 1),), items=("theme.violet",)),
)

HIDDEN: tuple[MissionT, ...] = (
    MissionT("hidden.cross_area", "hidden", "Mente interdisciplinar",
             "Você estudou várias áreas. Crie um projeto que combine pelo menos três delas.",
             difficulty=4, steps=("Escolher as três áreas", "Planejar o projeto", "Entregar uma versão funcional"),
             completion="Relatório explicando como as áreas se combinam.",
             unlock=(("areas_active", 3),), items=("emblem.polymath",)),
    MissionT("hidden.lab_streak", "hidden", "Sequência prática",
             "Três laboratórios registrados mostram ritmo. Feche o ciclo com um quarto, mais difícil.",
             difficulty=3, steps=("Escolher um laboratório acima do seu nível", "Executar", "Registrar a evidência"),
             unlock=(("labs", 3),), items=("badge.practitioner",)),
    MissionT("hidden.debugger", "hidden", "Caçador de falhas",
             "Você já domina habilidades de diagnóstico. Encontre e corrija um problema real num projeto seu.",
             difficulty=4, steps=("Reproduzir o problema", "Encontrar a causa", "Corrigir e escrever um teste"),
             completion="Relatório com causa, correção e teste.",
             unlock=(("unlocked:linux", 9),), items=("badge.debugger",)),
    MissionT("hidden.persistence", "hidden", "Constância",
             "Dez dias diferentes de estudo. Revise o que aprendeu nesse período e planeje o próximo.",
             difficulty=2, steps=("Listar o que aprendeu", "Identificar a maior lacuna", "Planejar as próximas duas semanas"),
             unlock=(("study_days", 10),), items=("frame.steady",)),
    MissionT("hidden.autonomy", "hidden", "Autonomia",
             "Você concluiu missões sem orientação. Defina e conclua um objetivo próprio de uma semana.",
             difficulty=3, steps=("Definir o objetivo", "Planejar as etapas", "Executar e registrar o resultado"),
             unlock=(("missions_completed", 10),), items=("emblem.autonomy",)),
)

DUNGEONS: tuple[MissionT, ...] = (
    MissionT("dungeon.linux_users", "dungeon", "Cripta das Permissões",
             "Laboratório de usuários, grupos e permissões numa VM Linux.",
             context="Uma equipe de três pessoas precisa compartilhar uma pasta, mas só duas podem alterar arquivos.",
             objective="Criar usuários e grupos e configurar permissões que cumpram a regra.",
             difficulty=2, discipline="linux", skills=("linux.users", "linux.perms"),
             steps=("Criar três usuários", "Criar o grupo de edição", "Configurar dono, grupo e permissões da pasta",
                    "Testar com cada usuário", "Registrar comandos e resultados"),
             resources=("Máquina virtual Linux",),
             completion="Os três testes se comportam como esperado.",
             requires=(("unlocked:linux", 4),)),
    MissionT("dungeon.linux_service", "dungeon", "Forja dos Serviços",
             "Laboratório de serviços com systemd.",
             context="Um script precisa rodar como serviço, reiniciar sozinho e registrar logs.",
             objective="Criar uma unit systemd que mantenha o script ativo.",
             difficulty=3, discipline="linux", skills=("linux.services", "linux.logs"),
             steps=("Escrever o script", "Criar a unit", "Habilitar e iniciar", "Forçar uma falha e ver o reinício", "Ler os logs com journalctl"),
             completion="O serviço reinicia após falha e o log comprova.",
             requires=(("unlocked:linux", 7),)),
    MissionT("dungeon.network", "dungeon", "Labirinto das Sub-redes",
             "Laboratório de endereçamento e roteamento.",
             context="Uma empresa quer separar três setores em sub-redes diferentes.",
             objective="Planejar as sub-redes e provar a conectividade num simulador ou em VMs.",
             difficulty=3, discipline="redes-de-computadores",
             skills=("redes-de-computadores.subnet", "redes-de-computadores.routing"),
             steps=("Calcular as sub-redes com CIDR", "Configurar os hosts", "Configurar o roteamento",
                    "Testar a comunicação entre setores", "Registrar a tabela de endereços"),
             completion="Hosts de setores diferentes se comunicam pelo roteador.",
             requires=(("unlocked:redes-de-computadores", 5),)),
    MissionT("dungeon.sql_queries", "dungeon", "Biblioteca das Consultas",
             "Laboratório de consultas SQL sobre um banco de vendas.",
             context="O gerente quer respostas sobre vendas, clientes e produtos.",
             objective="Responder 8 perguntas de negócio com SQL.",
             difficulty=3, discipline="sql", skills=("sql.joins", "sql.aggregate", "sql.subqueries"),
             steps=("Criar o banco de exemplo", "Responder as perguntas com JOIN", "Usar agregação e subconsulta",
                    "Conferir os resultados", "Salvar as consultas"),
             completion="As 8 consultas retornam resultados corretos.",
             requires=(("unlocked:sql", 5),)),
    MissionT("dungeon.python_api", "dungeon", "Torre da API",
             "Laboratório de construção de uma API com Python.",
             context="Um aplicativo móvel precisa de uma API de tarefas.",
             objective="API com rotas de tarefas, validação e testes automatizados.",
             difficulty=4, discipline="python", skills=("python.modules", "python.testing"),
             steps=("Criar o ambiente virtual", "Implementar as rotas", "Validar as entradas", "Escrever os testes", "Registrar o resultado dos testes"),
             completion="Testes passando e rotas documentadas.",
             requires=(("unlocked:python", 8),)),
    MissionT("dungeon.git_rescue", "dungeon", "Resgate no Repositório",
             "Laboratório de recuperação de histórico Git.",
             context="Um commit apagou código importante e um merge deixou conflitos.",
             objective="Recuperar o código e resolver os conflitos sem perder trabalho.",
             difficulty=3, discipline="git", skills=("git.undo", "git.merge"),
             steps=("Criar o cenário num repositório de teste", "Recuperar o código com reflog ou revert",
                    "Resolver os conflitos", "Explicar cada comando usado"),
             completion="Histórico recuperado e conflitos resolvidos.",
             requires=(("unlocked:git", 5),)),
    MissionT("dungeon.cicd", "dungeon", "Esteira Automática",
             "Laboratório de integração contínua.",
             context="Cada push precisa rodar os testes automaticamente.",
             objective="Pipeline de CI que roda testes e bloqueia falhas.",
             difficulty=4, skills=("git.workflow", "python.testing"),
             steps=("Escolher a plataforma de CI", "Escrever o pipeline", "Fazer o pipeline falhar de propósito", "Corrigir e ver passar"),
             completion="Pipeline verde depois de vermelho.",
             requires=(("unlocked:git", 7), ("unlocked:python", 8))),
)

BOSSES: tuple[MissionT, ...] = (
    MissionT("boss.full_app", "boss", "Guardião da Aplicação",
             "Desenvolva uma aplicação completa: API, banco de dados, testes e documentação.",
             context="Um pequeno negócio precisa controlar pedidos e clientes.",
             objective="Aplicação funcional, testada e documentada.",
             difficulty=5, skills=("python.oop", "python.testing", "sql.modeling", "sql.transactions"),
             steps=("Levantar requisitos", "Modelar o banco", "Implementar a API", "Escrever testes",
                    "Documentar instalação e uso", "Fazer a autoavaliação pela rubrica"),
             completion="Rubrica com média 3 ou mais e nenhum critério abaixo de 2.",
             requires=(("dungeons", 2), ("unlocked:python", 9))),
    MissionT("boss.troubleshooting", "boss", "Senhor das Falhas",
             "Diagnostique e resolva um cenário de falha de infraestrutura com vários sintomas.",
             context="Um servidor não responde na web, o DNS falha às vezes e o disco está quase cheio.",
             objective="Encontrar as causas, corrigir e documentar a investigação.",
             difficulty=5, skills=("linux.logs", "linux.processes", "redes-de-computadores.dns", "redes-de-computadores.tools"),
             steps=("Montar o cenário numa VM", "Coletar sintomas", "Formular hipóteses", "Testar e corrigir",
                    "Escrever o relatório de incidente", "Fazer a autoavaliação pela rubrica"),
             completion="Rubrica com média 3 ou mais e nenhum critério abaixo de 2.",
             requires=(("dungeons", 2), ("unlocked:linux", 9))),
    MissionT("boss.data_api", "boss", "Oráculo dos Dados",
             "Construa uma solução com banco de dados e API que responda perguntas de negócio.",
             difficulty=5, skills=("sql.indexes", "sql.subqueries", "python.modules"),
             steps=("Modelar e popular o banco", "Criar índices justificados", "Expor relatórios pela API",
                    "Medir desempenho antes e depois", "Fazer a autoavaliação pela rubrica"),
             completion="Rubrica com média 3 ou mais e nenhum critério abaixo de 2.",
             requires=(("dungeons", 3), ("unlocked:sql", 8))),
    MissionT("boss.architecture", "boss", "Arquiteto do Abismo",
             "Projete e implemente a arquitetura de um sistema com API, banco, CI e implantação.",
             difficulty=5, skills=("git.workflow", "python.testing", "linux.services"),
             steps=("Definir requisitos e restrições", "Registrar decisões de arquitetura", "Implementar o esqueleto",
                    "Configurar CI e implantação", "Fazer a autoavaliação pela rubrica"),
             completion="Rubrica com média 3 ou mais e nenhum critério abaixo de 2.",
             requires=(("bosses", 1), ("dungeons", 4))),
)

MISSIONS: tuple[MissionT, ...] = DAILY + MAIN + SIDE + SPECIAL + HIDDEN + DUNGEONS + BOSSES

# ====================================================================== itens
ITEMS: tuple[Item, ...] = (
    Item("badge.first_step", "Insígnia do Primeiro Passo", "Concedida ao concluir a primeira missão.", "badge", "common"),
    Item("badge.scholar", "Insígnia do Estudioso", "Primeiro questionário aprovado.", "badge", "common"),
    Item("badge.master", "Insígnia do Domínio", "Primeira habilidade dominada.", "badge", "rare"),
    Item("badge.delver", "Insígnia do Explorador de Dungeons", "Primeira Dungeon concluída.", "badge", "rare"),
    Item("badge.slayer", "Insígnia do Vencedor de Boss", "Primeiro Boss Challenge vencido.", "badge", "epic"),
    Item("badge.builder", "Insígnia do Construtor", "Primeiro projeto concluído.", "badge", "rare"),
    Item("badge.certified", "Insígnia Certificada", "Primeira certificação registrada.", "badge", "rare"),
    Item("badge.automation", "Insígnia da Automação", "Missão especial de automação concluída.", "badge", "epic"),
    Item("badge.practitioner", "Insígnia do Praticante", "Missão oculta de sequência prática.", "badge", "rare"),
    Item("badge.debugger", "Insígnia do Caçador de Falhas", "Missão oculta de diagnóstico.", "badge", "epic"),
    Item("frame.apprentice", "Moldura do Aprendiz", "Moldura simples, azul.", "frame", "common", "#22d3ee"),
    Item("frame.explorer", "Moldura do Explorador", "Moldura verde-água.", "frame", "rare", "#2dd4bf"),
    Item("frame.developer", "Moldura do Desenvolvedor", "Moldura violeta.", "frame", "rare", "#a78bfa"),
    Item("frame.admin", "Moldura do Administrador", "Moldura âmbar.", "frame", "rare", "#f59e0b"),
    Item("frame.dba", "Moldura do Guardião dos Dados", "Moldura esmeralda.", "frame", "epic", "#34d399"),
    Item("frame.architect", "Moldura do Arquiteto", "Moldura dourada.", "frame", "epic", "#facc15"),
    Item("frame.strategist", "Moldura do Estrategista", "Moldura rosa.", "frame", "epic", "#f472b6"),
    Item("frame.monarch", "Moldura do Mestre dos Sistemas", "Moldura branca e luminosa.", "frame", "legendary", "#f8fafc"),
    Item("frame.mentor", "Moldura do Mentor", "Moldura azul-celeste.", "frame", "rare", "#38bdf8"),
    Item("frame.steady", "Moldura da Constância", "Moldura índigo.", "frame", "rare", "#818cf8"),
    Item("theme.violet", "Tema Violeta Abissal", "Destaques em violeta.", "theme", "epic", "#a78bfa"),
    Item("theme.emerald", "Tema Esmeralda", "Destaques em verde.", "theme", "rare", "#34d399"),
    Item("theme.amber", "Tema Âmbar", "Destaques em âmbar.", "theme", "rare", "#f59e0b"),
    Item("theme.crimson", "Tema Carmesim", "Destaques em vermelho.", "theme", "epic", "#f87171"),
    Item("emblem.polymath", "Emblema Interdisciplinar", "Missão oculta interdisciplinar.", "emblem", "epic"),
    Item("emblem.autonomy", "Emblema da Autonomia", "Missão oculta de autonomia.", "emblem", "rare"),
    Item("emblem.event", "Emblema de Evento", "Primeiro evento concluído.", "emblem", "common"),
)

# ====================================================================== conquistas
ACHIEVEMENTS: tuple[Achievement, ...] = (
    Achievement("first_mission", "Primeira missão", "Concluir a primeira missão.", (("missions_completed", 1),), "badge.first_step"),
    Achievement("first_quiz", "Primeira avaliação aprovada", "Ser aprovado num questionário.", (("quizzes_passed", 1),), "badge.scholar"),
    Achievement("first_mastery", "Primeira habilidade dominada", "Dominar uma habilidade.", (("skills_mastered", 1),), "badge.master"),
    Achievement("first_track", "Primeira trilha concluída", "Estudar todos os conteúdos de uma trilha.", (("tracks_completed", 1),)),
    Achievement("first_dungeon", "Primeira Dungeon", "Concluir uma Dungeon.", (("dungeons", 1),), "badge.delver"),
    Achievement("first_boss", "Primeiro Boss", "Vencer um Boss Challenge.", (("bosses", 1),), "badge.slayer"),
    Achievement("first_project", "Primeiro projeto concluído", "Concluir um projeto.", (("projects_completed", 1),), "badge.builder"),
    Achievement("first_api", "Primeira API desenvolvida", "Concluir a missão ou Dungeon de API.", (("api_built", 1),)),
    Achievement("first_event", "Primeiro evento concluído", "Concluir um evento especial.", (("events_completed", 1),), "emblem.event"),
    Achievement("first_rank_up", "Primeiro rank elevado", "Obter o Rank D.", (("rank_level", 2),)),
    Achievement("first_cert", "Primeira certificação registrada", "Registrar um certificado ou credencial.", (("certs_any", 1),), "badge.certified"),
    Achievement("ten_days", "Dez dias de estudo", "Ter atividade em 10 dias diferentes.", (("study_days", 10),)),
    Achievement("five_mastered", "Cinco domínios", "Dominar 5 habilidades.", (("skills_mastered", 5),)),
    Achievement("twenty_missions", "Vinte missões", "Concluir 20 missões.", (("missions_completed", 20),)),
)

# ====================================================================== títulos
TITLES: tuple[Title, ...] = (
    Title("apprentice", "Aprendiz", "Quem deu o primeiro passo.", "Progressão", (("awakened", 1),),
          "Libera a Moldura do Aprendiz.", "frame.apprentice"),
    Title("explorer", "Explorador", "Estuda em várias áreas.", "Exploração", (("areas_active", 3),),
          "Libera a Moldura do Explorador.", "frame.explorer"),
    Title("developer", "Desenvolvedor", "Domina a base da programação.", "Domínio", (("mastered:python", 3),),
          "Libera a Moldura do Desenvolvedor.", "frame.developer"),
    Title("administrator", "Administrador", "Conhece bem sistemas Linux.", "Domínio", (("unlocked:linux", 6),),
          "Libera a Moldura do Administrador.", "frame.admin"),
    Title("dba", "Especialista em Banco de Dados", "Domina SQL e modelagem.", "Domínio", (("mastered:sql", 4),),
          "Libera a Moldura do Guardião dos Dados.", "frame.dba"),
    Title("architect", "Arquiteto", "Venceu desafios que combinam conhecimentos.", "Desafios", (("bosses", 2),),
          "Libera a Moldura do Arquiteto e a missão especial de arquitetura.", "frame.architect"),
    Title("strategist", "Estrategista", "Conclui objetivos longos com constância.", "Missões", (("missions:main", 5),),
          "Libera a Moldura do Estrategista.", "frame.strategist"),
    Title("system_master", "Mestre dos Sistemas", "Alcançou o Rank B.", "Rank", (("rank_level", 4),),
          "Libera a Moldura do Mestre dos Sistemas.", "frame.monarch"),
)

# ====================================================================== eventos
EVENTS: tuple[EventT, ...] = (
    EventT("event.linux_week", "Semana de Linux", "Linux",
           "Uma semana dedicada ao terminal e à administração de sistemas.",
           (("activities:linux", 3), ("quizzes_passed", 1)), ("theme.amber",)),
    EventT("event.coding", "Desafio de programação", "Programação",
           "Sete dias para escrever código todos os dias que puder.",
           (("activities:python", 3), ("evidences", 1)), ("badge.practitioner",)),
    EventT("event.database", "Evento de banco de dados", "Banco de dados",
           "Consultas, modelagem e índices durante a semana.",
           (("activities:sql", 3), ("quizzes_passed", 1)), ("theme.emerald",)),
    EventT("event.review_marathon", "Maratona de revisão", "Revisão",
           "Recuperação ativa: revise o que já aprendeu.",
           (("reviews", 4),), ("frame.steady",)),
    EventT("event.interdisciplinary", "Desafio interdisciplinar", "Integração",
           "Atividade em três disciplinas diferentes na mesma semana.",
           (("disciplines_active", 3), ("missions_completed", 2)), ("theme.crimson",)),
    EventT("event.project_week", "Semana de projeto", "Projetos",
           "Avance um projeto ou laboratório de verdade.",
           (("evidences", 2), ("missions_completed", 1)), ("theme.violet",)),
)

ITEM_CODES = frozenset(i.code for i in ITEMS)
