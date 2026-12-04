"""Fontes oficiais de estudo e catálogo de cursos gratuitos e certificações (versão 0.2.0).

Regras deste arquivo:
- só entram endereços que foram ABERTOS e conferidos (data em VERIFIED_ON);
- sem parâmetros de rastreamento (utm_* etc.) — o teste de conteúdo garante isso;
- "gratuito" e "certificado" descrevem o que a página oficial dizia na verificação. Preços de
  exames mudam: o app sempre mostra a data da verificação e manda conferir no site oficial;
- o SYSTEM nunca confirma sozinho que um curso foi concluído: você registra o certificado
  (link de verificação ou arquivo) e ele vira evidência pelas regras normais.
"""

from __future__ import annotations

from dataclasses import dataclass

VERIFIED_ON = "2026-12-04"


@dataclass(frozen=True)
class Source:
    title: str
    url: str
    provider: str
    language: str  # "pt-BR" ou "en"


@dataclass(frozen=True)
class CatalogEntry:
    key: str
    provider: str
    title: str
    url: str
    area: str
    discipline_code: str | None  # disciplina do app, quando existe
    kind: str  # free_course | completion_certificate | official_certification (iguais ao cadastro de cursos)
    cost: str
    recognition: str
    language: str
    hours: int | None
    notes: str


# ---------------------------------------------------------------------------- fontes por habilidade
def _py(page: str, title: str) -> Source:
    return Source(title, f"https://docs.python.org/pt-br/3/{page}", "Documentação oficial do Python", "pt-BR")


def _git(page: str, title: str) -> Source:
    return Source(title, f"https://git-scm.com/book/pt-br/v2/{page}", "Pro Git (livro oficial do Git)", "pt-BR")


def _pg(page: str, title: str) -> Source:
    return Source(title, f"https://www.postgresql.org/docs/current/{page}", "Documentação oficial do PostgreSQL", "en")


def _man(path: str, title: str) -> Source:
    return Source(title, f"https://man7.org/linux/man-pages/{path}", "Linux man-pages (man7.org)", "en")


def _cf(path: str, title: str) -> Source:
    return Source(title, f"https://www.cloudflare.com/pt-br/learning/{path}", "Cloudflare Learning Center", "pt-BR")


PY_TUTORIAL = _py("tutorial/", "O tutorial do Python")
MS_PYTHON = Source("Introdução à programação de Python: Parte 1 – conceitos básicos",
                   "https://learn.microsoft.com/pt-br/training/paths/get-started-with-python-fundamentals/",
                   "Microsoft Learn", "pt-BR")
KAGGLE_PYTHON = Source("Kaggle Learn: Python", "https://www.kaggle.com/learn/python", "Kaggle", "en")
GIT_BOOK = Source("Pro Git — índice do livro", "https://git-scm.com/book/pt-br/v2", "Pro Git (livro oficial do Git)", "pt-BR")
GIT_REF = Source("Referência de comandos do Git", "https://git-scm.com/docs", "git-scm.com", "en")
MS_GIT = Source("Introdução ao Git", "https://learn.microsoft.com/pt-br/training/modules/intro-to-git/",
                "Microsoft Learn", "pt-BR")
UBUNTU_CLI = Source("The Linux command line for beginners", "https://ubuntu.com/tutorials/command-line-for-beginners",
                    "Ubuntu (Canonical)", "en")
DEBIAN_BOOK = Source("O Manual do(a) Administrador(a) Debian", "https://debian-handbook.info/browse/pt-BR/stable/",
                     "Debian Handbook", "pt-BR")
PG_TUTORIAL = _pg("tutorial.html", "Tutorial do PostgreSQL")
KAGGLE_SQL = Source("Kaggle Learn: Intro to SQL", "https://www.kaggle.com/learn/intro-to-sql", "Kaggle", "en")
MS_TSQL = Source("Consultar e modificar dados com Transact-SQL",
                 "https://learn.microsoft.com/pt-br/training/paths/get-started-querying-with-transact-sql/",
                 "Microsoft Learn", "pt-BR")
NETACAD_NET = Source("Networking Basics (curso gratuito)", "https://www.netacad.com/courses/networking-basics",
                     "Cisco Networking Academy", "pt-BR")

SKILL_SOURCES: dict[str, tuple[Source, ...]] = {
    # Python
    "python.basics": (_py("tutorial/introduction.html", "Uma introdução informal ao Python"), MS_PYTHON, KAGGLE_PYTHON),
    "python.strings": (_py("library/stdtypes.html", "Tipos embutidos (métodos de str)"),
                       _py("tutorial/introduction.html", "Uma introdução informal ao Python (textos)")),
    "python.control": (_py("tutorial/controlflow.html", "Mais ferramentas de controle de fluxo"), MS_PYTHON),
    "python.collections": (_py("tutorial/datastructures.html", "Estruturas de dados"),
                           _py("library/stdtypes.html", "Tipos embutidos")),
    "python.functions": (_py("tutorial/controlflow.html", "Definindo funções (controle de fluxo)"), KAGGLE_PYTHON),
    "python.comprehensions": (_py("tutorial/datastructures.html", "Compreensões de lista"),),
    "python.files": (_py("tutorial/inputoutput.html", "Entrada e saída"), _py("tutorial/errors.html", "Erros e exceções")),
    "python.modules": (_py("tutorial/modules.html", "Módulos"), _py("tutorial/venv.html", "Ambientes virtuais e pacotes")),
    "python.oop": (_py("tutorial/classes.html", "Classes"),),
    "python.testing": (Source("pytest: Get Started", "https://docs.pytest.org/en/stable/getting-started.html",
                              "Documentação oficial do pytest", "en"), PY_TUTORIAL),
    # Linux
    "linux.fs": (_man("man7/hier.7.html", "hier(7) — a hierarquia de diretórios"), DEBIAN_BOOK),
    "linux.terminal": (UBUNTU_CLI, Source("Índice das man-pages", "https://man7.org/linux/man-pages/",
                                          "Linux man-pages (man7.org)", "en")),
    "linux.files": (UBUNTU_CLI, _man("man1/find.1.html", "find(1)")),
    "linux.text": (_man("man1/grep.1.html", "grep(1)"), UBUNTU_CLI),
    "linux.users": (_man("man8/useradd.8.html", "useradd(8)"), DEBIAN_BOOK),
    "linux.perms": (_man("man1/chmod.1.html", "chmod(1)"), DEBIAN_BOOK),
    "linux.processes": (_man("man1/ps.1.html", "ps(1)"),),
    "linux.services": (Source("systemctl", "https://www.freedesktop.org/software/systemd/man/latest/systemctl.html",
                              "systemd (freedesktop.org)", "en"), DEBIAN_BOOK),
    "linux.packages": (DEBIAN_BOOK,),
    "linux.shell": (_man("man1/bash.1.html", "bash(1)"), UBUNTU_CLI),
    "linux.logs": (Source("journalctl", "https://www.freedesktop.org/software/systemd/man/latest/journalctl.html",
                          "systemd (freedesktop.org)", "en"), DEBIAN_BOOK),
    # Redes
    "redes-de-computadores.models": (_cf("ddos/glossary/open-systems-interconnection-model-osi/", "Modelo OSI"),
                                     _cf("ddos/glossary/tcp-ip/", "O que é TCP/IP?"), NETACAD_NET),
    "redes-de-computadores.ipv4": (Source("RFC 1918: endereços privados", "https://www.rfc-editor.org/rfc/rfc1918",
                                          "RFC Editor (IETF)", "en"),
                                   _cf("network-layer/what-is-a-protocol/", "O que é protocolo de rede?"), NETACAD_NET),
    "redes-de-computadores.subnet": (_cf("network-layer/what-is-a-subnet/", "O que é sub-rede?"), NETACAD_NET),
    "redes-de-computadores.tcpudp": (_cf("ddos/glossary/tcp-ip/", "O que é TCP/IP?"), NETACAD_NET),
    "redes-de-computadores.dns": (_cf("dns/what-is-dns/", "O que é DNS?"),),
    "redes-de-computadores.dhcp": (Source("RFC 2131: DHCP", "https://www.rfc-editor.org/rfc/rfc2131", "RFC Editor (IETF)", "en"),
                                   NETACAD_NET),
    "redes-de-computadores.routing": (_cf("network-layer/what-is-routing/", "O que é roteamento?"), NETACAD_NET),
    "redes-de-computadores.nat": (Source("RFC 1918: endereços privados", "https://www.rfc-editor.org/rfc/rfc1918",
                                         "RFC Editor (IETF)", "en"), NETACAD_NET),
    "redes-de-computadores.tools": (Source("Test-NetConnection",
                                           "https://learn.microsoft.com/pt-br/powershell/module/nettcpip/test-netconnection",
                                           "Microsoft Learn", "en"), NETACAD_NET),
    "redes-de-computadores.security": (_cf("security/what-is-a-firewall/", "O que é um firewall?"),
                                       _cf("access-management/what-is-a-vpn/", "O que é uma VPN?")),
    # Git
    "git.basics": (_git("Primeiros-Passos-Configura%c3%a7%c3%a3o-inicial-do-Git", "Configuração inicial do Git"), MS_GIT),
    "git.commits": (_git("Fundamentos-do-Git-Gravando-Altera%c3%a7%c3%b5es-no-Reposit%c3%b3rio",
                         "Gravando alterações no repositório"), MS_GIT),
    "git.ignore": (_git("Fundamentos-do-Git-Gravando-Altera%c3%a7%c3%b5es-no-Reposit%c3%b3rio",
                        "Gravando alterações (seção sobre ignorar arquivos)"),),
    "git.branches": (_git("Ramifica%c3%a7%c3%a3o-Branching-no-Git-Branches-em-Poucas-Palavras", "Branches em poucas palavras"),),
    "git.merge": (_git("Ramifica%c3%a7%c3%a3o-Branching-no-Git-Branches-em-Poucas-Palavras", "Branches em poucas palavras"),
                  GIT_BOOK),
    "git.remote": (GIT_BOOK, GIT_REF),
    "git.undo": (GIT_REF, GIT_BOOK),
    "git.rebase": (_git("Ramifica%c3%a7%c3%a3o-Branching-no-Git-Rebase-Rebasing", "Rebase"),),
    "git.pr": (Source("Documentação sobre pull requests", "https://docs.github.com/pt/pull-requests", "GitHub Docs", "pt-BR"),),
    "git.workflow": (Source("Versionamento Semântico 2.0.0", "https://semver.org/lang/pt-BR/", "semver.org", "pt-BR"), GIT_BOOK),
    # SQL
    "sql.select": (PG_TUTORIAL, KAGGLE_SQL, MS_TSQL),
    "sql.sort": (PG_TUTORIAL, MS_TSQL),
    "sql.aggregate": (_pg("tutorial-agg.html", "Funções de agregação"), KAGGLE_SQL),
    "sql.joins": (_pg("tutorial-join.html", "Junções entre tabelas"), MS_TSQL),
    "sql.ddl": (_pg("ddl.html", "Definição de dados (DDL)"),),
    "sql.dml": (Source("SQL As Understood By SQLite", "https://www.sqlite.org/lang.html", "SQLite", "en"), MS_TSQL),
    "sql.modeling": (_pg("ddl.html", "Definição de dados: chaves e restrições"),),
    "sql.transactions": (_pg("tutorial-transactions.html", "Transações"),),
    "sql.indexes": (_pg("indexes.html", "Índices"),),
    "sql.subqueries": (_pg("queries-with.html", "Consultas WITH (CTEs)"), MS_TSQL),
}


def sources_for(skill_code: str) -> tuple[Source, ...]:
    return SKILL_SOURCES.get(skill_code, ())


# ---------------------------------------------------------------------------- catálogo
_FREE = "Gratuito"
_NETACAD_BADGE = "Selo digital (badge) da Cisco ao concluir"
_MS_ACHIEVE = "Conquistas (selos e troféus) no seu perfil do Microsoft Learn"
_FCC_CERT = "Certificação gratuita do freeCodeCamp: conclua os 5 projetos obrigatórios e passe no exame"

CATALOG: tuple[CatalogEntry, ...] = (
    # --- Redes
    CatalogEntry("netacad-networking-basics", "Cisco Networking Academy", "Networking Basics",
                 "https://www.netacad.com/courses/networking-basics", "Redes", "redes-de-computadores",
                 "completion_certificate", _FREE, _NETACAD_BADGE, "Português disponível", 22,
                 "Modelos de rede, IPv4/IPv6, DHCP, roteamento, TCP/UDP e ferramentas de teste, com 13 laboratórios. "
                 "Cobre quase toda a trilha de Redes do SYSTEM."),
    CatalogEntry("ms-windows-server-network", "Microsoft Learn", "Infraestrutura de rede do Windows Server",
                 "https://learn.microsoft.com/pt-br/training/paths/windows-server-network-infrastructure/", "Redes / Windows Server",
                 "redes-de-computadores", "free_course", _FREE, _MS_ACHIEVE, "Português", None,
                 "DNS, DHCP e IPAM no Windows Server."),
    CatalogEntry("cisco-ccna", "Cisco", "Certificação CCNA (exame 200-301)",
                 "https://www.cisco.com/site/us/en/learn/training-certifications/exams/ccna.html", "Redes",
                 "redes-de-computadores", "official_certification", "Exame pago: US$ 300 (em " + VERIFIED_ON + ")",
                 "Certificação oficial Cisco", "Exame em inglês ou japonês", None,
                 "Certificação profissional. Prepare-se antes com os cursos gratuitos da Cisco Networking Academy."),
    # --- Linux
    CatalogEntry("netacad-linux-unhatched", "Cisco Networking Academy", "Linux Unhatched",
                 "https://www.netacad.com/courses/linux-unhatched", "Linux", "linux", "completion_certificate", _FREE,
                 _NETACAD_BADGE, "Português disponível", 8,
                 "Introdução curta ao Linux e à linha de comando. Bom primeiro passo antes do Linux Essentials."),
    CatalogEntry("netacad-linux-essentials", "Cisco Networking Academy", "Linux Essentials",
                 "https://www.netacad.com/courses/linux-essentials", "Linux", "linux", "completion_certificate", _FREE,
                 _NETACAD_BADGE, "Inglês", 70,
                 "Prepara para o exame Linux Essentials do Linux Professional Institute (o exame é pago e à parte)."),
    CatalogEntry("lf-intro-linux", "Linux Foundation", "Introduction to Linux (LFS101)",
                 "https://training.linuxfoundation.org/training/introduction-to-linux/", "Linux", "linux",
                 "completion_certificate", _FREE, "Selo digital (badge) da Linux Foundation", "Inglês (há versão em espanhol)",
                 None, "Curso gratuito (US$ 0) com 90 dias de acesso."),
    CatalogEntry("lf-lfcs", "Linux Foundation", "Certificação LFCS (Linux Foundation Certified System Administrator)",
                 "https://training.linuxfoundation.org/certification/linux-foundation-certified-sysadmin-lfcs/", "Linux",
                 "linux", "official_certification", "Exame pago: US$ 445 (em " + VERIFIED_ON + ")",
                 "Certificado em PDF e selo digital, válido por 2 anos", "Inglês", None,
                 "Exame prático de administração Linux. Faça antes a trilha de Linux do SYSTEM e o LFS101."),
    CatalogEntry("netacad-os-basics", "Cisco Networking Academy", "Operating Systems Basics",
                 "https://www.netacad.com/courses/operating-systems-basics", "Sistemas operacionais", "linux",
                 "completion_certificate", _FREE, _NETACAD_BADGE, "Inglês", 12,
                 "Fundamentos de sistemas operacionais (Windows, Linux, macOS, Android, iOS)."),
    # --- Python
    CatalogEntry("netacad-python-1", "Cisco Networking Academy + Python Institute", "Python Essentials 1",
                 "https://www.netacad.com/courses/python-essentials-1", "Python", "python", "completion_certificate", _FREE,
                 "Declaração de conclusão (Statement of Achievement) e selo digital", "Português disponível", 30,
                 "Do zero até funções, listas e exceções. Prepara para o exame PCEP."),
    CatalogEntry("netacad-python-2", "Cisco Networking Academy + Python Institute", "Python Essentials 2",
                 "https://www.netacad.com/courses/python-essentials-2", "Python", "python", "completion_certificate", _FREE,
                 "Declaração de conclusão (Statement of Achievement) e selo digital", "Português disponível", 40,
                 "Módulos, pacotes, strings, exceções e orientação a objetos. Prepara para o exame PCAP."),
    CatalogEntry("ms-python-1", "Microsoft Learn", "Introdução à programação de Python: Parte 1 – conceitos básicos",
                 "https://learn.microsoft.com/pt-br/training/paths/get-started-with-python-fundamentals/", "Python", "python",
                 "free_course", _FREE, _MS_ACHIEVE, "Português", 3,
                 "Roteiro com 4 módulos. A parte 2 (criação de programas) continua o conteúdo."),
    CatalogEntry("fcc-python", "freeCodeCamp", "Certificação em Python",
                 "https://www.freecodecamp.org/portuguese/learn/python-v9/", "Python", "python", "completion_certificate",
                 _FREE, _FCC_CERT, "Português", None,
                 "Fundamentos de Python com projetos práticos. Exige conta gratuita para salvar o progresso."),
    CatalogEntry("kaggle-python", "Kaggle", "Kaggle Learn: Python", "https://www.kaggle.com/learn/python", "Python", "python",
                 "completion_certificate", _FREE, "Certificado de conclusão do Kaggle", "Inglês", 5,
                 "Curso curto e prático, voltado a ciência de dados."),
    CatalogEntry("pi-pcep", "Python Institute", "Certificação PCEP (Certified Entry-Level Python Programmer)",
                 "https://pythoninstitute.org/pcep", "Python", "python", "official_certification",
                 "Exame pago: a partir de US$ 69 (em " + VERIFIED_ON + ")", "Certificação oficial, válida por 5 anos",
                 "Exame disponível em português", None,
                 "35 questões, 50 minutos, aprovação com 70%. O Python Essentials 1 cobre o conteúdo."),
    # --- Git
    CatalogEntry("ms-intro-git", "Microsoft Learn", "Introdução ao Git",
                 "https://learn.microsoft.com/pt-br/training/modules/intro-to-git/", "Git", "git", "free_course", _FREE,
                 _MS_ACHIEVE, "Português", None, "Módulo com avaliação final: acerte tudo para registrar a conclusão no perfil."),
    # --- SQL / dados
    CatalogEntry("ms-tsql", "Microsoft Learn", "Consultar e modificar dados com Transact-SQL",
                 "https://learn.microsoft.com/pt-br/training/paths/get-started-querying-with-transact-sql/", "SQL", "sql",
                 "free_course", _FREE, _MS_ACHIEVE, "Português", None,
                 "6 módulos: SELECT, filtros, JOINs, subconsultas, GROUP BY e alteração de dados."),
    CatalogEntry("fcc-relational-db", "freeCodeCamp", "Certificação em bancos de dados relacionais",
                 "https://www.freecodecamp.org/portuguese/learn/relational-databases-v9/", "SQL", "sql",
                 "completion_certificate", _FREE, _FCC_CERT, "Português",
                 None, "Fundamentos de bancos de dados relacionais com projetos práticos."),
    CatalogEntry("kaggle-intro-sql", "Kaggle", "Kaggle Learn: Intro to SQL", "https://www.kaggle.com/learn/intro-to-sql", "SQL",
                 "sql", "completion_certificate", _FREE, "Certificado de conclusão do Kaggle", "Inglês", 3,
                 "SELECT, WHERE, GROUP BY, ORDER BY e JOIN em dados reais."),
    # --- Windows Server / AD
    CatalogEntry("ms-windows-server", "Microsoft Learn", "Implantação, configuração e administração do Windows Server",
                 "https://learn.microsoft.com/pt-br/training/paths/windows-server-deployment-configuration-administration/",
                 "Windows Server", None, "free_course", _FREE, _MS_ACHIEVE, "Português", None,
                 "Administração básica do Windows Server."),
    CatalogEntry("ms-ad-ds", "Microsoft Learn", "Implantar e gerenciar Active Directory Domain Services",
                 "https://learn.microsoft.com/pt-br/training/paths/deploy-manage-active-directory-domain-services/",
                 "Active Directory", None, "free_course", _FREE, _MS_ACHIEVE, "Português", None,
                 "Domínios, controladores de domínio, usuários, grupos e políticas."),
    # --- Nuvem
    CatalogEntry("ms-az900", "Microsoft", "Certificação Microsoft Certified: Conceitos básicos do Azure (AZ-900)",
                 "https://learn.microsoft.com/pt-br/credentials/certifications/azure-fundamentals/", "Nuvem (Azure)", None,
                 "official_certification", "Treinamento gratuito; exame pago (preço varia por país)",
                 "Certificação oficial Microsoft", "Exame em português (Brasil)", None,
                 "A página oficial tem avaliação prática gratuita e o roteiro de estudo."),
    CatalogEntry("aws-skill-builder", "AWS Skill Builder", "Cursos digitais gratuitos da AWS", "https://skillbuilder.aws/",
                 "Nuvem (AWS)", None, "free_course", "Conta e cursos digitais gratuitos",
                 "Confira na plataforma se o curso escolhido emite certificado", "Português e outros", None,
                 "Procure por \"AWS Cloud Practitioner Essentials\" para começar."),
    CatalogEntry("aws-ccp", "AWS", "Certificação AWS Certified Cloud Practitioner",
                 "https://aws.amazon.com/pt/certification/certified-cloud-practitioner/", "Nuvem (AWS)", None,
                 "official_certification", "Exame pago: US$ 100 (em " + VERIFIED_ON + ")", "Certificação oficial AWS",
                 "Exame em português (Brasil)", None, "65 questões, 90 minutos, presencial ou online."),
    # --- Segurança
    CatalogEntry("netacad-intro-cyber", "Cisco Networking Academy", "Introduction to Cybersecurity",
                 "https://www.netacad.com/courses/introduction-to-cybersecurity", "Segurança", None,
                 "completion_certificate", _FREE, _NETACAD_BADGE, "Português disponível", None,
                 "Panorama de ameaças, proteção pessoal e carreira em segurança."),
    # --- Plataformas gerais em português
    CatalogEntry("ev-bradesco", "Fundação Bradesco — Escola Virtual", "Cursos gratuitos com certificado",
                 "https://www.ev.org.br/", "Vários", None, "completion_certificate", _FREE,
                 "Certificado de conclusão gratuito (aprovação com 70% na avaliação final)", "Português", None,
                 "Tem, por exemplo, \"AI-900 - Fundamentos de IA no Azure\" (16 h). Confira o catálogo atual."),
    CatalogEntry("ibm-skillsbuild", "IBM SkillsBuild", "Trilhas gratuitas de tecnologia", "https://skillsbuild.org/",
                 "Vários", None, "completion_certificate", "100% gratuito", "Credenciais digitais da IBM",
                 "Mais de 20 idiomas (página em inglês)", None, "IA, dados, nuvem e segurança."),
)


def catalog_for(discipline_code: str | None) -> tuple[CatalogEntry, ...]:
    return tuple(e for e in CATALOG if e.discipline_code == discipline_code)
