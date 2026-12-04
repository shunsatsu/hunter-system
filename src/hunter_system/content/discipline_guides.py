"""Guia de estudo por disciplina (v0.4.0): o que é, ordem de estudo, primeiro exercício e fontes.

Cobre as 81 disciplinas do catálogo inicial (content/catalog.py). As 5 disciplinas com árvore de
habilidades (Python, Linux, Redes, Git, SQL) também têm guia; nelas o "Estudar" de cada habilidade
traz o resumo detalhado.

Regras (as mesmas de study_sources.py): todo link foi aberto e conferido na data VERIFIED_ON, sem
parâmetros de rastreamento; os textos são originais do SYSTEM.
"""

from __future__ import annotations

from hunter_system.content.discipline_guides_b import GUIDES_B
from hunter_system.content.guide_types import EN, MS, Guide, S

__all__ = ["GUIDES", "Guide", "guide_for"]

# Fontes usadas em mais de uma disciplina
NETACAD_NET = S("Networking Basics (curso gratuito)", "https://www.netacad.com/courses/networking-basics",
                "Cisco Networking Academy", EN)
RFC_IP = S("RFC 791 — Internet Protocol", "https://www.rfc-editor.org/info/rfc791/", "RFC Editor (IETF)", EN)
AWS_DOCS = S("Documentação da AWS", "https://docs.aws.amazon.com/pt_br/", "Amazon Web Services")
AZ_DOCS = S("Documentação do Azure", "https://learn.microsoft.com/pt-br/azure/", MS)
GCP_DOCS = S("Documentação do Google Cloud", "https://docs.cloud.google.com/docs?hl=pt-br", "Google Cloud")
NIST_CLOUD = S("SP 800-145 — Definição de computação em nuvem do NIST",
               "https://csrc.nist.gov/pubs/sp/800/145/final", "NIST", EN)
CS50 = S("CS50x — Introdução à Ciência da Computação (Harvard, gratuito)", "https://cs50.harvard.edu/x/",
         "Harvard University", EN)
MIT_ALGO = S("Introduction to Algorithms (6.006)",
             "https://ocw.mit.edu/courses/6-006-introduction-to-algorithms-spring-2020/", "MIT OpenCourseWare", EN)
PG_DOCS = S("Documentação do PostgreSQL", "https://www.postgresql.org/docs/current/", "PostgreSQL", EN)
MS_NORMAL = S("Descrição da normalização do banco de dados",
              "https://learn.microsoft.com/pt-br/previous-versions/troubleshoot/microsoft-365/microsoft-365-apps/"
              "access/database-normalization-description", MS)


GUIDES_A: dict[str, Guide] = {
    # ------------------------------------------------------------ Infraestrutura
    "linux": Guide(
        "Linux é o sistema operacional da maioria dos servidores, da nuvem e dos containers. Saber usar o "
        "terminal, organizar arquivos, dar permissões e administrar serviços é base para infraestrutura, "
        "DevOps e segurança.",
        ("Terminal e navegação (pwd, ls, cd)", "Arquivos e diretórios (cp, mv, rm, find)",
         "Ler e filtrar texto (cat, less, grep, pipes)", "Usuários, grupos e permissões (chmod, chown)",
         "Processos e serviços (ps, kill, systemctl)", "Pacotes (apt/dnf)", "Rede básica (ip, ss, ping)",
         "Scripts em shell"),
        "Instale o Ubuntu numa máquina virtual (ou no WSL do Windows), crie uma pasta de projeto e pratique "
        "criar, mover e dar permissão a arquivos só pelo terminal.",
        (S("The Linux command line for beginners", "https://ubuntu.com/tutorials/command-line-for-beginners",
           "Ubuntu", EN),
         S("Introduction to Linux (LFS101, gratuito)",
           "https://training.linuxfoundation.org/training/introduction-to-linux/", "Linux Foundation", EN),
         S("Linux man-pages", "https://man7.org/linux/man-pages/", "man7.org", EN)),
        ("netacad-linux-unhatched", "lf-intro-linux", "netacad-linux-essentials", "lf-lfcs"),
    ),
    "windows": Guide(
        "O Windows é o sistema mais usado em estações de trabalho de empresas. Suporte e administração exigem "
        "conhecer configurações, contas, atualizações, armazenamento, rede e as ferramentas de diagnóstico.",
        ("Configurações e Painel de Controle", "Contas locais e da Microsoft, UAC", "Sistema de arquivos NTFS e "
         "permissões", "Windows Update", "Rede (ipconfig, ping, compartilhamentos)", "Gerenciador de Tarefas e "
         "Visualizador de Eventos", "PowerShell básico", "Backup e recuperação"),
        "Abra o Visualizador de Eventos e o Gerenciador de Tarefas, identifique o processo que mais usa memória "
        "e encontre um erro recente no log do Sistema. Anote o que descobriu.",
        (S("Ajuda e aprendizado do Windows", "https://support.microsoft.com/pt-br/windows", "Microsoft Support"),
         S("Documentação do Windows", "https://learn.microsoft.com/pt-br/windows/", MS),
         S("Introdução ao PowerShell (PowerShell 101)",
           "https://learn.microsoft.com/pt-br/powershell/scripting/learn/ps101/01-getting-started", MS)),
        ("netacad-os-basics",),
    ),
    "windows-server": Guide(
        "Windows Server é o sistema de servidores da Microsoft, usado para domínios Active Directory, DNS, "
        "DHCP, arquivos, impressão e virtualização (Hyper-V) em redes corporativas.",
        ("Edições e instalação (Desktop e Server Core)", "Funções e recursos (Server Manager)",
         "Administração remota (Windows Admin Center, PowerShell)", "Armazenamento e compartilhamentos",
         "DNS e DHCP", "Active Directory", "Hyper-V", "Atualizações e backup"),
        "Instale uma versão de avaliação do Windows Server numa máquina virtual e adicione a função "
        "'Servidor de Arquivos' com um compartilhamento de teste.",
        (S("O que é o Windows Server?", "https://learn.microsoft.com/pt-br/windows-server/get-started/overview", MS),
         S("Documentação do Windows Server", "https://learn.microsoft.com/pt-br/windows-server/", MS),
         S("Comandos do Windows (referência)",
           "https://learn.microsoft.com/pt-br/windows-server/administration/windows-commands/windows-commands", MS,
           EN)),
        ("ms-windows-server", "ms-windows-server-network"),
    ),
    "active-directory": Guide(
        "Active Directory Domain Services (AD DS) centraliza usuários, computadores e permissões de uma rede "
        "Windows. É a base de login único, políticas de grupo (GPO) e controle de acesso nas empresas.",
        ("Domínio, floresta e controlador de domínio", "Usuários, grupos e unidades organizacionais (OU)",
         "Ingressar computadores no domínio", "Políticas de Grupo (GPO)", "DNS integrado ao AD",
         "Kerberos e autenticação", "Delegação e boas práticas de privilégio", "Backup e recuperação do AD"),
        "Num laboratório com Windows Server, promova um controlador de domínio, crie uma OU com dois usuários "
        "e aplique uma GPO simples (por exemplo, papel de parede).",
        (S("Visão geral do Active Directory Domain Services",
           "https://learn.microsoft.com/pt-br/windows-server/identity/ad-ds/get-started/virtual-dc/"
           "active-directory-domain-services-overview", MS),
         S("Documentação do Windows Server", "https://learn.microsoft.com/pt-br/windows-server/", MS)),
        ("ms-ad-ds",),
    ),
    "redes-de-computadores": Guide(
        "Redes ligam computadores para trocar dados. Entender camadas, endereçamento, roteamento e os "
        "principais protocolos ajuda a configurar, proteger e diagnosticar qualquer sistema conectado.",
        ("Modelos OSI e TCP/IP", "Ethernet, switches e MAC", "Endereçamento IPv4 e sub-redes", "Roteamento",
         "TCP e UDP, portas", "DNS e DHCP", "Wi-Fi", "Ferramentas de diagnóstico (ping, traceroute, Wireshark)"),
        "Descubra o IP, a máscara, o gateway e o DNS do seu computador e faça um traceroute até um site. "
        "Explique cada salto que aparecer.",
        (NETACAD_NET,
         S("Endereçamento TCP/IP e sub-rede",
           "https://learn.microsoft.com/pt-br/troubleshoot/windows-client/networking/tcpip-addressing-and-subnetting",
           MS)),
        ("netacad-networking-basics", "cisco-ccna"),
    ),
    "tcp-ip": Guide(
        "TCP/IP é o conjunto de protocolos da internet: o IP endereça e roteia pacotes; o TCP entrega dados "
        "com confiabilidade e o UDP entrega sem garantias, com menos atraso.",
        ("Camadas do modelo TCP/IP", "Endereço IPv4, máscara e CIDR", "Sub-redes", "ARP", "ICMP (ping)",
         "TCP: handshake, portas e controle de fluxo", "UDP", "IPv6"),
        "Calcule as sub-redes de 192.168.10.0/24 dividida em 4 partes e confira com uma calculadora de "
        "sub-redes. Depois capture um handshake TCP no Wireshark.",
        (S("Endereçamento TCP/IP e sub-rede",
           "https://learn.microsoft.com/pt-br/troubleshoot/windows-client/networking/tcpip-addressing-and-subnetting",
           MS),
         RFC_IP,
         S("RFC 1122 — Requisitos para hosts da internet", "https://www.rfc-editor.org/info/rfc1122/",
           "RFC Editor (IETF)", EN), NETACAD_NET),
        ("netacad-networking-basics",),
    ),
    "dns": Guide(
        "O DNS traduz nomes (como exemplo.com) em endereços IP. Falhas de DNS derrubam sites e e-mails, por "
        "isso é um dos primeiros pontos a verificar em problemas de rede.",
        ("Hierarquia: raiz, TLD e domínios", "Resolvedor recursivo e servidor autoritativo",
         "Registros A, AAAA, CNAME, MX, TXT, NS", "TTL e cache", "Zonas e delegação", "nslookup e dig",
         "DNS no Windows Server", "Segurança: DNSSEC e DNS sobre HTTPS"),
        "Use nslookup (ou dig) para consultar os registros A, MX e NS de um domínio conhecido e compare as "
        "respostas de dois servidores DNS diferentes.",
        (S("O que é DNS?", "https://www.cloudflare.com/pt-br/learning/dns/what-is-dns/", "Cloudflare Learning"),
         S("DNS no Windows e no Windows Server",
           "https://learn.microsoft.com/pt-br/windows-server/networking/dns/dns-overview", MS),
         S("RFC 1034 — Nomes de domínio: conceitos", "https://www.rfc-editor.org/info/rfc1034/",
           "RFC Editor (IETF)", EN)),
        ("ms-windows-server-network",),
    ),
    "dhcp": Guide(
        "O DHCP entrega automaticamente IP, máscara, gateway e DNS aos dispositivos da rede. Sem ele, cada "
        "máquina precisaria de configuração manual.",
        ("Processo DORA (Discover, Offer, Request, Ack)", "Escopos e intervalos", "Concessão (lease) e "
         "renovação", "Reservas por MAC", "Opções (gateway, DNS)", "Relay DHCP entre redes",
         "DHCP no Windows Server", "Problemas comuns (APIPA 169.254.x.x)"),
        "Rode ipconfig /all, anote o servidor DHCP e a validade da concessão; depois use ipconfig /release e "
        "/renew e observe o que mudou.",
        (S("O que é o DHCP Server no Windows Server?",
           "https://learn.microsoft.com/pt-br/windows-server/networking/technologies/dhcp/dhcp-top", MS),
         S("RFC 2131 — Dynamic Host Configuration Protocol", "https://www.rfc-editor.org/info/rfc2131/",
           "RFC Editor (IETF)", EN)),
        ("ms-windows-server-network",),
    ),
    "virtualizacao": Guide(
        "Virtualização roda várias máquinas virtuais (VMs) isoladas num mesmo computador físico. É a base da "
        "nuvem e o jeito mais seguro de montar laboratórios de estudo.",
        ("Hipervisor tipo 1 e tipo 2", "Criar VM: CPU, memória, disco", "Redes virtuais (NAT, bridge, interna)",
         "Snapshots", "Hyper-V", "VirtualBox", "Containers x VMs"),
        "Instale o VirtualBox (ou ative o Hyper-V), crie uma VM Linux, tire um snapshot, quebre algo de "
        "propósito e volte ao snapshot.",
        (S("O que é virtualização?", "https://www.redhat.com/pt-br/topics/virtualization/what-is-virtualization",
           "Red Hat"),
         S("Virtualização Hyper-V", "https://learn.microsoft.com/pt-br/windows-server/virtualization/hyper-v/overview",
           MS),
         S("Manual do VirtualBox", "https://www.virtualbox.org/manual/", "Oracle VirtualBox", EN)),
    ),
    "administracao-de-servidores": Guide(
        "Administrar servidores é manter serviços funcionando com segurança: instalar, atualizar, controlar "
        "acessos, monitorar, fazer backup e documentar mudanças.",
        ("Instalação e acesso remoto (SSH, RDP)", "Usuários e privilégios mínimos", "Atualizações", "Serviços "
         "e logs", "Armazenamento e cotas", "Backup e teste de restauração", "Monitoramento e alertas",
         "Documentação de mudanças"),
        "Monte um servidor Ubuntu numa VM, configure acesso SSH por chave, desative o login de root por senha "
        "e agende um backup de uma pasta com cron.",
        (S("Ubuntu Server documentation", "https://ubuntu.com/server/docs", "Ubuntu", EN),
         S("Documentação do Windows Server", "https://learn.microsoft.com/pt-br/windows-server/", MS)),
        ("lf-lfcs", "ms-windows-server"),
    ),
    "monitoramento": Guide(
        "Monitorar é medir o estado dos sistemas (CPU, memória, disco, latência, erros) e avisar antes que o "
        "usuário perceba o problema.",
        ("Métricas, logs e traces", "Coleta de métricas", "Painéis", "Alertas e limiares", "Logs centralizados",
         "SLI, SLO e disponibilidade", "Prometheus e Grafana", "Monitoramento em nuvem"),
        "Instale o Prometheus com o node_exporter numa VM Linux e crie no Grafana um painel de uso de CPU e "
        "disco.",
        (S("Overview do Prometheus", "https://prometheus.io/docs/introduction/overview/", "Prometheus", EN),
         S("Documentação do Grafana", "https://grafana.com/docs/grafana/latest/", "Grafana Labs", EN),
         S("Visão geral do Azure Monitor",
           "https://learn.microsoft.com/pt-br/azure/azure-monitor/fundamentals/overview", MS)),
    ),
    "troubleshooting": Guide(
        "Troubleshooting é resolver problemas com método: reproduzir, isolar a causa, testar uma hipótese por "
        "vez, corrigir e registrar o que foi feito.",
        ("Método: sintoma, hipótese, teste", "Ler logs e mensagens de erro", "Isolar camadas (rede, sistema, "
         "aplicação)", "Ferramentas do Windows (Eventos, Monitor de Recursos)", "Ferramentas do Linux "
         "(journalctl, dmesg, top)", "Rede (ping, traceroute, nslookup)", "Documentar a solução"),
        "Escolha um problema real que você já teve, escreva-o no formato sintoma → hipóteses → testes → "
        "causa → correção e registre como evidência.",
        (S("Documentação de solução de problemas da Microsoft", "https://learn.microsoft.com/pt-br/troubleshoot/",
           MS),
         S("journalctl(1) — ler os logs do systemd", "https://man7.org/linux/man-pages/man1/journalctl.1.html",
           "man7.org", EN)),
        ("netacad-os-basics",),
    ),
    # ------------------------------------------------------------ Cloud
    "microsoft-azure": Guide(
        "Azure é a nuvem da Microsoft: máquinas virtuais, bancos, redes, identidade (Entra ID) e serviços de "
        "IA, cobrados pelo uso.",
        ("Conceitos de nuvem e modelos de serviço", "Assinaturas, grupos de recursos e regiões",
         "Máquinas virtuais e App Service", "Armazenamento", "Rede virtual", "Microsoft Entra ID",
         "Custos e governança", "Preparação para o AZ-900"),
        "Faça o primeiro módulo da trilha AZ-900 no Microsoft Learn e, se criar uma conta, crie um grupo de "
        "recursos e apague-o em seguida (evita custos).",
        (S("Treinamento do Azure", "https://learn.microsoft.com/pt-br/training/azure/", MS), AZ_DOCS),
        ("ms-az900",),
    ),
    "amazon-web-services": Guide(
        "AWS é a maior nuvem pública: EC2 (servidores), S3 (arquivos), RDS (bancos), IAM (acesso) e centenas "
        "de serviços gerenciados.",
        ("Infraestrutura global: regiões e zonas", "IAM e conta root", "EC2", "S3", "VPC", "RDS",
         "Faturamento e nível gratuito", "Preparação para o Cloud Practitioner"),
        "Faça um curso introdutório gratuito no AWS Skill Builder. Se criar conta, ative MFA na conta root e "
        "um alerta de orçamento antes de qualquer outra coisa.",
        (S("O que é computação em nuvem?", "https://aws.amazon.com/pt/what-is-cloud-computing/",
           "Amazon Web Services"), AWS_DOCS),
        ("aws-skill-builder", "aws-ccp"),
    ),
    "google-cloud": Guide(
        "Google Cloud oferece computação, armazenamento, dados (BigQuery) e IA. Os conceitos são parecidos "
        "com os de Azure e AWS, com nomes próprios.",
        ("Projetos, faturamento e regiões", "IAM", "Compute Engine", "Cloud Storage", "Rede VPC", "Cloud Run",
         "BigQuery", "Laboratórios práticos"),
        "Leia 'O que é computação em nuvem' do Google e faça um laboratório introdutório no Google Skills.",
        (S("O que é computação em nuvem?", "https://cloud.google.com/learn/what-is-cloud-computing?hl=pt-br",
           "Google Cloud"), GCP_DOCS,
         S("Google Skills (laboratórios e cursos)", "https://www.skills.google/", "Google Cloud", EN)),
    ),
    "iaas-paas-e-saas": Guide(
        "IaaS, PaaS e SaaS dizem quem cuida de quê: em IaaS você gerencia o sistema operacional; em PaaS só "
        "a aplicação; em SaaS só usa o software pronto.",
        ("Definição de nuvem (NIST)", "IaaS: exemplos e responsabilidades", "PaaS", "SaaS",
         "Modelo de responsabilidade compartilhada", "Nuvem pública, privada e híbrida", "Custos de cada modelo"),
        "Monte uma tabela com 3 serviços que você usa (ex.: Gmail, um site hospedado, uma VM) e classifique "
        "cada um como IaaS, PaaS ou SaaS, dizendo o que fica sob sua responsabilidade.",
        (S("Comparação entre SaaS, PaaS e IaaS", "https://aws.amazon.com/pt/types-of-cloud-computing/",
           "Amazon Web Services"),
         S("O que é IaaS?", "https://azure.microsoft.com/pt-br/resources/cloud-computing-dictionary/what-is-iaas",
           "Microsoft Azure"), NIST_CLOUD),
        ("ms-az900", "aws-ccp"),
    ),
    "iam": Guide(
        "IAM (gestão de identidade e acesso) define quem pode fazer o quê em cada recurso. Erros de IAM estão "
        "entre as principais causas de vazamentos na nuvem.",
        ("Identidade, autenticação e autorização", "Usuários, grupos e funções (roles)", "Políticas e menor "
         "privilégio", "MFA", "Contas de serviço e chaves", "Auditoria de acessos", "IAM na AWS, Azure "
         "(Entra ID) e Google Cloud"),
        "Escreva uma política de 'somente leitura' para um bucket e explique por que ela segue o menor "
        "privilégio. Ative MFA em todas as suas contas importantes.",
        (S("O que é o IAM?", "https://docs.aws.amazon.com/pt_br/IAM/latest/UserGuide/introduction.html",
           "Amazon Web Services"),
         S("O que é Microsoft Entra?", "https://learn.microsoft.com/pt-br/entra/fundamentals/what-is-entra", MS),
         S("Visão geral do IAM", "https://docs.cloud.google.com/iam/docs/overview?hl=pt-br", "Google Cloud")),
    ),
    "redes-em-nuvem": Guide(
        "Na nuvem a rede é definida por software: redes virtuais, sub-redes, tabelas de rota, grupos de "
        "segurança e gateways controlam o tráfego entre recursos e a internet.",
        ("Rede virtual (VPC/VNet) e CIDR", "Sub-redes públicas e privadas", "Tabelas de rota e gateways",
         "Grupos de segurança e ACLs", "NAT", "Balanceadores de carga", "VPN e conexão com a rede local"),
        "Desenhe uma VPC com uma sub-rede pública (servidor web) e uma privada (banco), indicando quais "
        "portas cada grupo de segurança libera.",
        (S("O que é Amazon VPC?", "https://docs.aws.amazon.com/pt_br/vpc/latest/userguide/what-is-amazon-vpc.html",
           "Amazon Web Services"),
         S("O que é a Rede Virtual do Azure?",
           "https://learn.microsoft.com/pt-br/azure/virtual-network/virtual-networks-overview", MS),
         S("Redes VPC", "https://docs.cloud.google.com/vpc/docs/vpc?hl=pt-br", "Google Cloud")),
    ),
    "armazenamento-em-nuvem": Guide(
        "Armazenamento em nuvem guarda arquivos (objetos), discos de VMs e compartilhamentos com alta "
        "durabilidade, pagando pelo espaço e pelo acesso.",
        ("Objetos, blocos e arquivos", "Buckets e containers", "Classes de armazenamento e custo",
         "Controle de acesso e links temporários", "Versionamento e ciclo de vida", "Criptografia",
         "Backup e replicação"),
        "Compare em uma tabela S3, Azure Blob Storage e Cloud Storage: unidade de organização, classes "
        "de custo e como tornar um arquivo privado.",
        (S("O que é o Amazon S3?", "https://docs.aws.amazon.com/pt_br/AmazonS3/latest/userguide/Welcome.html",
           "Amazon Web Services"),
         S("Introdução ao Armazenamento do Azure",
           "https://learn.microsoft.com/pt-br/azure/storage/common/storage-introduction", MS),
         S("Visão geral do Cloud Storage", "https://docs.cloud.google.com/storage/docs/introduction?hl=pt-br",
           "Google Cloud")),
    ),
    "computacao-em-nuvem": Guide(
        "Computação em nuvem é usar servidores, armazenamento e serviços pela internet, sob demanda, pagando "
        "pelo uso em vez de comprar equipamentos.",
        ("Características essenciais (NIST)", "Máquinas virtuais", "Escalabilidade e elasticidade",
         "Containers e serverless", "Regiões e disponibilidade", "Custos e economia", "Segurança compartilhada"),
        "Explique com suas palavras as 5 características essenciais da nuvem do NIST e dê um exemplo de "
        "serviço para cada uma.",
        (NIST_CLOUD,
         S("O que é o Amazon EC2?", "https://docs.aws.amazon.com/pt_br/AWSEC2/latest/UserGuide/concepts.html",
           "Amazon Web Services"),
         S("Máquinas virtuais no Azure", "https://learn.microsoft.com/pt-br/azure/virtual-machines/overview", MS)),
        ("ms-az900", "aws-ccp"),
    ),
    "servicos-gerenciados": Guide(
        "Serviços gerenciados entregam bancos, aplicações e filas prontos: o provedor cuida de servidores, "
        "atualizações e backups, e você cuida dos dados e da configuração.",
        ("O que o provedor gerencia e o que fica com você", "Bancos gerenciados (RDS, Azure SQL)",
         "Hospedagem de aplicações (App Service, Cloud Run)", "Filas e mensagens", "Escalonamento automático",
         "Custos e limites", "Aprisionamento ao fornecedor (lock-in)"),
        "Liste o que você teria que fazer para manter um PostgreSQL numa VM e compare com um banco gerenciado.",
        (S("O que é o Amazon RDS?", "https://docs.aws.amazon.com/pt_br/AmazonRDS/latest/UserGuide/Welcome.html",
           "Amazon Web Services"),
         S("Visão geral do Azure App Service", "https://learn.microsoft.com/pt-br/azure/app-service/overview", MS),
         S("O que é o Cloud Run", "https://docs.cloud.google.com/run/docs/overview/what-is-cloud-run?hl=pt-br",
           "Google Cloud")),
    ),
    # ------------------------------------------------------------ Desenvolvimento
    "python": Guide(
        "Python é uma linguagem simples de ler, usada em automação, dados, web, IA e scripts de "
        "infraestrutura. É uma ótima primeira linguagem.",
        ("Sintaxe, variáveis e tipos", "Condições e laços", "Funções", "Listas, dicionários e conjuntos",
         "Arquivos e exceções", "Módulos e pip", "Orientação a objetos", "Testes"),
        "Escreva um script que leia um arquivo de texto e mostre as 10 palavras mais frequentes.",
        (S("O tutorial do Python", "https://docs.python.org/pt-br/3/tutorial/index.html",
           "Documentação oficial do Python"), CS50),
        ("netacad-python-1", "netacad-python-2", "ms-python-1", "kaggle-python", "fcc-python", "pi-pcep"),
    ),
    "java": Guide(
        "Java é uma linguagem orientada a objetos muito usada em sistemas corporativos, back-end e Android. "
        "O código roda na JVM, em qualquer sistema.",
        ("JDK, compilação e execução", "Tipos, variáveis e operadores", "Controle de fluxo", "Classes e objetos",
         "Herança e interfaces", "Coleções (List, Map)", "Exceções", "Build com Maven ou Gradle"),
        "Instale o JDK, compile e rode um programa que leia números e mostre a média, usando uma classe sua.",
        (S("Tutoriais do Dev.java", "https://dev.java/learn/", "Oracle (dev.java)", EN),
         S("The Java Tutorials", "https://docs.oracle.com/javase/tutorial/", "Oracle", EN)),
    ),
    "javascript": Guide(
        "JavaScript é a linguagem dos navegadores e, com Node.js, também do servidor. É obrigatória para "
        "desenvolvimento web.",
        ("Variáveis (let, const) e tipos", "Funções e arrow functions", "Arrays e objetos", "DOM e eventos",
         "Assincronia: promises e async/await", "fetch e APIs", "Módulos", "Node.js básico"),
        "Crie uma página com um campo de texto e um botão que adiciona itens a uma lista, sem bibliotecas.",
        (S("Guia JavaScript", "https://developer.mozilla.org/pt-BR/docs/Web/JavaScript/Guide", "MDN Web Docs"),
         S("The Modern JavaScript Tutorial", "https://javascript.info/", "javascript.info", EN),
         S("Currículo gratuito com certificados", "https://www.freecodecamp.org/learn/", "freeCodeCamp", EN)),
    ),
    "c-lang": Guide(
        "C é uma linguagem de baixo nível usada em sistemas operacionais, embarcados e bibliotecas de alto "
        "desempenho. Ensina como a memória realmente funciona.",
        ("Compilação (gcc) e estrutura do programa", "Tipos e operadores", "Controle de fluxo", "Funções",
         "Arrays e strings", "Ponteiros", "Memória dinâmica (malloc/free)", "Structs e arquivos"),
        "Escreva em C uma função que inverta uma string usando ponteiros e teste com várias entradas.",
        (S("Documentação da linguagem C", "https://learn.microsoft.com/pt-br/cpp/c-language/", MS),
         S("Referência de C", "https://en.cppreference.com/c", "cppreference.com", EN), CS50),
    ),
    "cpp": Guide(
        "C++ estende C com orientação a objetos, templates e uma biblioteca padrão rica. É usado em jogos, "
        "motores gráficos, sistemas de alto desempenho e software embarcado.",
        ("Compilação e estrutura", "Tipos, referências e ponteiros", "Classes, construtores e RAII",
         "Herança e polimorfismo", "Templates", "STL: vector, map, algoritmos", "Smart pointers",
         "Build com CMake"),
        "Implemente uma classe Pilha com std::vector, com push, pop e top, e escreva um main que a teste.",
        (S("Documentação do C++", "https://learn.microsoft.com/pt-br/cpp/cpp/", MS),
         S("Learn C++", "https://www.learncpp.com/", "LearnCpp.com", EN),
         S("Referência de C++", "https://en.cppreference.com/cpp", "cppreference.com", EN)),
    ),
    "csharp": Guide(
        "C# é a linguagem principal do .NET, usada em aplicações web (ASP.NET), desktop, jogos (Unity) e "
        "serviços em nuvem.",
        ("SDK do .NET e dotnet CLI", "Tipos e variáveis", "Controle de fluxo", "Classes, propriedades e "
         "interfaces", "Coleções e LINQ", "Exceções", "async/await", "Testes com xUnit"),
        "Crie um app de console com 'dotnet new console' que leia nomes e mostre a lista ordenada usando LINQ.",
        (S("Um tour pelo C#", "https://learn.microsoft.com/pt-br/dotnet/csharp/tour-of-csharp/", MS),
         S("Guia do C#", "https://learn.microsoft.com/pt-br/dotnet/csharp/", MS),
         S("Aprenda C# (cursos e vídeos gratuitos)", "https://dotnet.microsoft.com/pt-br/learn/csharp",
           "Microsoft .NET")),
    ),
    "php": Guide(
        "PHP é uma linguagem de servidor para web, usada em muitos sites e sistemas (como WordPress e "
        "Laravel).",
        ("Instalação e servidor embutido", "Sintaxe, variáveis e arrays", "Funções", "Formulários e $_GET/$_POST",
         "Sessões e cookies", "Banco de dados com PDO", "Orientação a objetos", "Composer"),
        "Crie uma página PHP com um formulário que salva recados num banco SQLite usando PDO e consultas "
        "preparadas.",
        (S("Um simples tutorial", "https://www.php.net/manual/pt_BR/tutorial.php", "Manual oficial do PHP"),
         S("Manual do PHP", "https://www.php.net/manual/pt_BR/", "Manual oficial do PHP"),
         S("PHP: The Right Way", "https://phptherightway.com/", "PHP The Right Way", EN)),
    ),
    "desenvolvimento-web": Guide(
        "Desenvolvimento web é construir sites e aplicações: HTML estrutura, CSS estiliza, JavaScript dá "
        "comportamento e o servidor guarda e entrega os dados.",
        ("Como a web funciona (HTTP, navegador)", "HTML semântico", "CSS: layout com flexbox e grid",
         "Design responsivo", "JavaScript e DOM", "Acessibilidade", "Consumo de APIs", "Publicação do site"),
        "Faça uma página pessoal responsiva só com HTML e CSS e publique no GitHub Pages.",
        (S("Aprendendo desenvolvimento web", "https://developer.mozilla.org/pt-BR/docs/Learn_web_development",
           "MDN Web Docs"),
         S("Aprenda sobre desenvolvimento para a Web", "https://web.dev/learn?hl=pt-br", "web.dev (Google)"),
         S("Currículo gratuito com certificados", "https://www.freecodecamp.org/learn/", "freeCodeCamp", EN)),
    ),
    "apis-rest": Guide(
        "APIs REST expõem dados e ações por HTTP, usando URLs para recursos e métodos (GET, POST, PUT, DELETE) "
        "para operações. É como sistemas conversam entre si.",
        ("HTTP: métodos, cabeçalhos e status", "Recursos e URLs", "JSON", "Idempotência", "Paginação e filtros",
         "Autenticação (tokens)", "Versionamento", "Documentação (OpenAPI)"),
        "Use curl ou o navegador para consumir uma API pública e explique o método, o status e os cabeçalhos "
        "da resposta. Depois crie uma API mínima com 2 rotas.",
        (S("HTTP", "https://developer.mozilla.org/pt-BR/docs/Web/HTTP", "MDN Web Docs"),
         S("Práticas recomendadas de design de API Web",
           "https://learn.microsoft.com/pt-br/azure/architecture/best-practices/api-design", MS),
         S("RFC 9110 — HTTP Semantics", "https://www.rfc-editor.org/info/rfc9110/", "RFC Editor (IETF)", EN)),
    ),
    "algoritmos": Guide(
        "Algoritmos são passos precisos para resolver problemas. Estudar algoritmos ensina a pensar em "
        "eficiência: quanto tempo e memória uma solução gasta.",
        ("Pensamento algorítmico", "Complexidade (notação O)", "Busca linear e binária", "Ordenação",
         "Recursão", "Dividir para conquistar", "Grafos (BFS, DFS)", "Programação dinâmica"),
        "Implemente a busca binária e meça quantos passos ela leva numa lista de 1 milhão de números, "
        "comparando com a busca linear.",
        (S("Algoritmos", "https://www.khanacademy.org/computing/computer-science/algorithms", "Khan Academy", EN),
         MIT_ALGO, CS50),
    ),
    "estruturas-de-dados": Guide(
        "Estruturas de dados organizam informação para que as operações certas fiquem rápidas: listas, "
        "pilhas, filas, tabelas hash, árvores e grafos.",
        ("Arrays e listas", "Pilhas e filas", "Tabelas hash (dicionários)", "Listas ligadas", "Árvores e "
         "árvores de busca", "Heaps", "Grafos", "Escolher a estrutura certa"),
        "Implemente uma fila com duas pilhas e explique o custo de cada operação.",
        (S("Estruturas de dados (tutorial do Python)",
           "https://docs.python.org/pt-br/3/tutorial/datastructures.html", "Documentação oficial do Python"),
         S("VisuAlgo — estruturas e algoritmos animados", "https://visualgo.net/en", "VisuAlgo", EN), MIT_ALGO),
    ),
    "testes-de-software": Guide(
        "Testes automatizados verificam que o código faz o que deveria e continua fazendo depois de cada "
        "mudança. São a rede de segurança para evoluir um sistema.",
        ("Por que testar", "Testes unitários", "Asserções e casos de borda", "Fixtures e dublês (mocks)",
         "Testes de integração", "Pirâmide de testes", "Cobertura", "Testes no CI"),
        "Escreva 5 testes com pytest para uma função sua, incluindo um caso de erro esperado.",
        (S("unittest — framework de testes", "https://docs.python.org/pt-br/3/library/unittest.html",
           "Documentação oficial do Python"),
         S("Documentação do pytest", "https://docs.pytest.org/en/stable/", "pytest", EN),
         S("The Practical Test Pyramid", "https://martinfowler.com/articles/practical-test-pyramid.html",
           "martinfowler.com", EN)),
    ),
    # ------------------------------------------------------------ Dados
    "sql": Guide(
        "SQL é a linguagem dos bancos de dados relacionais: consultar, filtrar, juntar e alterar dados em "
        "tabelas. Aparece em quase toda vaga de TI.",
        ("Tabelas, linhas e colunas", "SELECT, WHERE e ORDER BY", "Funções de agregação e GROUP BY", "JOINs",
         "Subconsultas", "INSERT, UPDATE e DELETE", "Chaves e restrições", "Índices e transações"),
        "Crie um banco SQLite com duas tabelas (clientes e pedidos) e escreva consultas com JOIN e GROUP BY.",
        (S("Tutorial do PostgreSQL", "https://www.postgresql.org/docs/current/tutorial.html", "PostgreSQL", EN),
         S("SELECT (Transact-SQL)", "https://learn.microsoft.com/pt-br/sql/t-sql/queries/select-transact-sql", MS)),
        ("kaggle-intro-sql", "ms-tsql", "fcc-relational-db"),
    ),
    "postgresql": Guide(
        "PostgreSQL é um banco relacional livre e robusto, com tipos avançados (JSON, arrays), extensões e "
        "forte conformidade com o padrão SQL.",
        ("Instalação e psql", "Bancos, esquemas e tabelas", "Tipos de dados", "Restrições", "Consultas e JOINs",
         "Índices e EXPLAIN", "Transações", "Usuários, permissões e backup (pg_dump)"),
        "Instale o PostgreSQL, siga a Parte I do tutorial oficial e faça um backup com pg_dump.",
        (S("Tutorial do PostgreSQL", "https://www.postgresql.org/docs/current/tutorial.html", "PostgreSQL", EN),
         PG_DOCS),
        ("fcc-relational-db",),
    ),
    "mysql": Guide(
        "MySQL é um dos bancos relacionais mais usados na web, presente em hospedagens e em sistemas como "
        "WordPress.",
        ("Instalação e cliente mysql", "Bancos e tabelas", "Tipos de dados", "Consultas", "Índices",
         "Usuários e permissões", "Motor InnoDB e transações", "Backup (mysqldump)"),
        "Siga o tutorial oficial do MySQL: crie um banco, uma tabela, carregue dados e faça consultas.",
        (S("Tutorial do MySQL 8.4", "https://dev.mysql.com/doc/refman/8.4/en/tutorial.html", "Oracle MySQL", EN),),
    ),
    "modelagem-de-dados": Guide(
        "Modelar dados é decidir quais tabelas, colunas e relacionamentos representam o negócio, evitando "
        "repetição e mantendo a integridade.",
        ("Entidades, atributos e relacionamentos", "Diagrama entidade-relacionamento", "Chaves primárias e "
         "estrangeiras", "Cardinalidade (1:1, 1:N, N:N)", "Normalização", "Restrições", "Modelo dimensional "
         "(esquema estrela)"),
        "Modele um sistema de biblioteca (livros, autores, empréstimos) com um diagrama ER e crie as tabelas "
        "com chaves estrangeiras.",
        (MS_NORMAL,
         S("Restrições (constraints)", "https://www.postgresql.org/docs/current/ddl-constraints.html",
           "PostgreSQL", EN),
         S("Esquema em estrela", "https://learn.microsoft.com/pt-br/power-bi/guidance/star-schema", MS)),
    ),
    "normalizacao": Guide(
        "Normalização organiza tabelas para eliminar repetição e anomalias de inserção, alteração e exclusão, "
        "seguindo as formas normais.",
        ("Dependência funcional", "1ª forma normal", "2ª forma normal", "3ª forma normal", "Forma normal de "
         "Boyce-Codd", "Quando desnormalizar"),
        "Pegue uma planilha com dados repetidos (ex.: pedidos com nome e endereço do cliente em cada linha) e "
        "normalize até a 3FN.",
        (MS_NORMAL,
         S("Restrições (constraints)", "https://www.postgresql.org/docs/current/ddl-constraints.html",
           "PostgreSQL", EN)),
    ),
    "consultas-sql": Guide(
        "Escrever boas consultas é combinar filtros, junções, agregações e subconsultas para responder "
        "perguntas sobre os dados de forma correta e legível.",
        ("SELECT e filtros", "JOINs internos e externos", "GROUP BY e HAVING", "Subconsultas", "CTEs (WITH)",
         "Funções de janela", "NULL e suas armadilhas"),
        "Resolva os exercícios do curso Intro to SQL do Kaggle e reescreva uma consulta com subconsulta usando "
        "uma CTE.",
        (S("Consultas (Queries)", "https://www.postgresql.org/docs/current/queries.html", "PostgreSQL", EN),
         S("SELECT (Transact-SQL)", "https://learn.microsoft.com/pt-br/sql/t-sql/queries/select-transact-sql", MS)),
        ("kaggle-intro-sql", "ms-tsql"),
    ),
    "otimizacao-de-consultas": Guide(
        "Otimizar consultas é fazer o banco ler menos dados: índices certos, planos de execução e consultas "
        "escritas para usar esses índices.",
        ("Como o banco executa uma consulta", "EXPLAIN e planos", "Índices B-tree", "Índices compostos",
         "Seletividade", "Estatísticas", "Armadilhas (funções em colunas, LIKE '%x')"),
        "Crie uma tabela com 100 mil linhas, rode EXPLAIN ANALYZE numa busca, crie um índice e compare os "
        "tempos.",
        (S("Usando EXPLAIN", "https://www.postgresql.org/docs/current/using-explain.html", "PostgreSQL", EN),
         S("Índices", "https://www.postgresql.org/docs/current/indexes.html", "PostgreSQL", EN),
         S("Use The Index, Luke", "https://use-the-index-luke.com/", "Markus Winand", EN)),
    ),
    "etl": Guide(
        "ETL (extrair, transformar, carregar) move dados de várias fontes para um destino de análise, "
        "limpando e padronizando no caminho.",
        ("Fontes de dados", "Extração", "Limpeza e transformação", "Carga incremental x completa", "ELT",
         "Agendamento e orquestração", "Qualidade e monitoramento de dados"),
        "Escreva um script que leia um CSV público, limpe colunas, converta datas e carregue o resultado numa "
        "tabela SQLite.",
        (S("ETL (extração, transformação, carregamento)",
           "https://learn.microsoft.com/pt-br/azure/architecture/data-guide/relational-data/etl", MS),
         S("O que é ETL?", "https://aws.amazon.com/pt/what-is/etl/", "Amazon Web Services")),
    ),
    "engenharia-de-dados": Guide(
        "Engenharia de dados constrói e mantém os pipelines e plataformas que levam dados brutos até quem "
        "analisa: data lakes, data warehouses e processamento em lote ou em tempo real.",
        ("SQL avançado", "Python para dados", "Modelagem dimensional", "Pipelines e orquestração",
         "Data lake e data warehouse", "Processamento distribuído", "Qualidade de dados", "Nuvem para dados"),
        "Siga o primeiro módulo do Data Engineering Zoomcamp (gratuito) montando o ambiente com Docker e "
        "PostgreSQL.",
        (S("Treinamento para Engenheiros de Dados",
           "https://learn.microsoft.com/pt-br/training/career-paths/data-engineer", MS),
         S("Data Engineering Zoomcamp (gratuito)", "https://github.com/DataTalksClub/data-engineering-zoomcamp",
           "DataTalks.Club", EN)),
    ),
    "analise-de-dados": Guide(
        "Análise de dados transforma dados em respostas: limpar, explorar, resumir e visualizar para apoiar "
        "decisões.",
        ("Perguntas de negócio", "Planilhas e SQL", "Python com pandas", "Limpeza de dados", "Estatística "
         "descritiva", "Visualização", "Painéis (Power BI)", "Comunicar resultados"),
        "Pegue um conjunto de dados público, responda 3 perguntas com pandas e mostre cada resposta num "
        "gráfico.",
        (S("Kaggle Learn: Pandas", "https://www.kaggle.com/learn/pandas", "Kaggle", EN),
         S("Getting started com pandas", "https://pandas.pydata.org/docs/getting_started/index.html", "pandas",
           EN),
         S("O que é o Power BI?", "https://learn.microsoft.com/pt-br/power-bi/fundamentals/power-bi-overview", MS)),
        ("kaggle-python", "kaggle-intro-sql"),
    ),
}

GUIDES: dict[str, Guide] = {**GUIDES_A, **GUIDES_B}


def guide_for(discipline_code: str) -> Guide | None:
    return GUIDES.get(discipline_code)
