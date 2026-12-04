"""Guias de estudo — parte 2: Cibersegurança, DevOps, IA, Arquitetura e Competências profissionais."""

from __future__ import annotations

from hunter_system.content.guide_types import EN, MS, Guide, S

OWASP_CS = S("OWASP Cheat Sheet Series", "https://cheatsheetseries.owasp.org/", "OWASP", EN)
NETACAD_DEF = S("Network Defense (curso gratuito, 27 h, há versão em português)",
                "https://www.netacad.com/courses/network-defense", "Cisco Networking Academy", EN)
NIST_CSF = S("Cybersecurity Framework", "https://www.nist.gov/cyberframework", "NIST", EN)
AZ_STYLES = S("Estilos de arquitetura", "https://learn.microsoft.com/pt-br/azure/architecture/guide/architecture-styles/",
              MS)
AZ_PATTERNS = S("Padrões de design de nuvem", "https://learn.microsoft.com/pt-br/azure/architecture/patterns/", MS)
TWELVE = S("The Twelve-Factor App", "https://12factor.net/pt_br/", "12factor.net")
TECH_WRITING = S("Technical Writing (cursos gratuitos)", "https://developers.google.com/tech-writing",
                 "Google for Developers", EN)
SKILLSBUILD = S("IBM SkillsBuild (trilhas gratuitas)", "https://skillsbuild.org/", "IBM", EN)
EV = S("Escola Virtual (cursos gratuitos com certificado)", "https://www.ev.org.br/", "Fundação Bradesco")
LMSTUDIO = S("Documentação do LM Studio", "https://lmstudio.ai/docs/app", "LM Studio", EN)

GUIDES_B: dict[str, Guide] = {
    # ------------------------------------------------------------ Cibersegurança
    "fundamentos-de-seguranca": Guide(
        "Segurança da informação protege a confidencialidade, a integridade e a disponibilidade (tríade CIA) "
        "de dados e sistemas, combinando tecnologia, processos e pessoas.",
        ("Tríade CIA", "Ameaças, vulnerabilidades e riscos", "Tipos de ataque (phishing, malware, ransomware)",
         "Autenticação e MFA", "Defesa em profundidade", "Backups", "Frameworks (NIST CSF)",
         "Resposta a incidentes"),
        "Faça o curso Introduction to Cybersecurity da Cisco e aplique em você: ative MFA nas contas "
        "principais e confira se seus backups restauram.",
        (NIST_CSF,
         S("Introduction to Cybersecurity (curso gratuito)",
           "https://www.netacad.com/courses/introduction-to-cybersecurity", "Cisco Networking Academy", EN)),
        ("netacad-intro-cyber", "ibm-skillsbuild"),
    ),
    "seguranca-de-redes": Guide(
        "Segurança de redes controla e monitora o tráfego para impedir acessos indevidos: firewalls, "
        "segmentação, VPNs, detecção de intrusão e análise de logs.",
        ("Firewalls e regras", "Segmentação e VLANs", "VPN", "IDS/IPS", "Proteção de Wi-Fi", "Logs de rede",
         "Zero Trust", "Segurança de rede na nuvem"),
        "Liste as portas abertas no seu computador (netstat -an ou ss -tulpn) e explique para que serve cada "
        "uma; feche o que não usa.",
        (S("O que é um firewall?", "https://www.cloudflare.com/pt-br/learning/security/what-is-a-firewall/",
           "Cloudflare Learning"),
         S("Práticas recomendadas de segurança de rede no Azure",
           "https://learn.microsoft.com/pt-br/azure/security/fundamentals/network-best-practices", MS),
         NETACAD_DEF),
        ("netacad-intro-cyber",),
    ),
    "seguranca-de-sistemas": Guide(
        "Segurança de sistemas é endurecer (hardening) servidores e estações: atualizações, contas mínimas, "
        "serviços desligados, permissões corretas e registro de eventos.",
        ("Atualizações e correções", "Contas e privilégio mínimo", "Desativar serviços desnecessários",
         "Permissões de arquivos", "Antivírus e EDR", "Logs e auditoria", "Benchmarks CIS",
         "Criptografia de disco"),
        "Escolha um checklist do CIS Benchmark para o seu sistema e aplique 5 itens numa VM de teste, "
        "anotando o antes e o depois.",
        (S("CIS Benchmarks", "https://www.cisecurity.org/cis-benchmarks", "Center for Internet Security", EN),
         S("Documentação de Segurança do Windows", "https://learn.microsoft.com/pt-br/windows/security/", MS),
         S("Ubuntu Security", "https://ubuntu.com/security", "Ubuntu", EN)),
    ),
    "controle-de-acesso": Guide(
        "Controle de acesso garante que cada pessoa ou sistema acesse só o que precisa. Falhas de controle de "
        "acesso são o risco número 1 da lista OWASP Top 10 de 2021.",
        ("Identificação, autenticação e autorização", "Menor privilégio", "RBAC (papéis)", "ABAC (atributos)",
         "MFA", "Revisão periódica de acessos", "Falhas comuns em aplicações web"),
        "Desenhe os papéis de um sistema simples (aluno, professor, administrador) e escreva quais ações cada "
        "papel pode executar.",
        (S("A01 — Broken Access Control (OWASP Top 10:2021)",
           "https://top10.owasp.org/2021/A01_2021-Broken_Access_Control/", "OWASP", EN),
         S("Role Based Access Control", "https://csrc.nist.gov/projects/role-based-access-control", "NIST", EN),
         S("O que é Microsoft Entra?", "https://learn.microsoft.com/pt-br/entra/fundamentals/what-is-entra", MS)),
    ),
    "criptografia": Guide(
        "Criptografia protege dados em trânsito e em repouso. Na prática, use bibliotecas e protocolos "
        "prontos (TLS, AES, hash de senha) em vez de inventar algoritmos.",
        ("Criptografia simétrica (AES)", "Assimétrica (RSA, curvas elípticas)", "Hash (SHA-256) e integridade",
         "Hash de senhas (bcrypt, Argon2)", "Assinaturas digitais", "TLS e certificados", "Gestão de chaves"),
        "Calcule o SHA-256 de um arquivo (Get-FileHash ou sha256sum), altere um byte e compare. Depois "
        "explique por que senhas não devem ser guardadas só com SHA-256.",
        (S("O que é criptografia?", "https://www.cloudflare.com/pt-br/learning/ssl/what-is-encryption/",
           "Cloudflare Learning"),
         S("Cryptographic Storage Cheat Sheet",
           "https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html", "OWASP", EN),
         S("pyca/cryptography", "https://cryptography.io/en/latest/", "Python Cryptographic Authority", EN)),
    ),
    "analise-de-vulnerabilidades": Guide(
        "Análise de vulnerabilidades encontra e prioriza falhas conhecidas em sistemas e aplicações, usando "
        "bases públicas (CVE, NVD) e ferramentas de varredura — sempre em ambientes autorizados.",
        ("CVE e NVD", "Pontuação CVSS", "OWASP Top 10", "Varredura de vulnerabilidades", "Dependências "
         "vulneráveis", "Priorização e correção", "Ética e autorização"),
        "Escolha uma biblioteca que você usa, procure suas CVEs no NVD e verifique se a sua versão está "
        "afetada.",
        (S("CVE Program", "https://www.cve.org/", "MITRE / CVE", EN),
         S("National Vulnerability Database", "https://nvd.nist.gov/", "NIST", EN),
         S("OWASP Top 10", "https://owasp.org/projects/top-ten", "OWASP", EN)),
    ),
    "seguranca-defensiva": Guide(
        "Segurança defensiva (blue team) detecta, investiga e responde a ataques: monitoramento, análise de "
        "alertas, caça a ameaças e resposta a incidentes.",
        ("Logs e SIEM", "Táticas e técnicas de ataque (MITRE ATT&CK)", "Análise de alertas",
         "Resposta a incidentes", "Forense básica", "Endurecimento contínuo", "Comunicação do incidente"),
        "Escolha uma técnica do MITRE ATT&CK (ex.: força bruta) e descreva quais logs mostrariam esse ataque "
        "no Windows ou no Linux.",
        (S("MITRE ATT&CK", "https://attack.mitre.org/", "MITRE", EN),
         S("Treinamento para Analistas de Operações de Segurança",
           "https://learn.microsoft.com/pt-br/training/career-paths/security-operations-analyst", MS),
         NETACAD_DEF),
    ),
    "boas-praticas-de-seguranca": Guide(
        "Boas práticas de segurança são hábitos que evitam a maioria dos incidentes: senhas fortes e "
        "únicas, MFA, atualizações, backups e desenvolvimento seguro.",
        ("Gerenciador de senhas e MFA", "Atualizações automáticas", "Backups 3-2-1", "Phishing",
         "Validação de entrada", "Segredos fora do código", "Registro e monitoramento", "Revisão de código"),
        "Faça um checklist pessoal com 10 boas práticas e marque quais você já cumpre; corrija pelo menos "
        "duas hoje.",
        (OWASP_CS, NIST_CSF),
        ("netacad-intro-cyber",),
    ),
    # ------------------------------------------------------------ DevOps
    "git": Guide(
        "Git registra o histórico do código, permite voltar no tempo e trabalhar em paralelo com branches. "
        "É a ferramenta básica de qualquer pessoa desenvolvedora.",
        ("Repositório, commit e histórico", "Staging (add) e status", "Branches e merge", "Conflitos",
         "Repositórios remotos (push, pull)", "Desfazer mudanças com segurança", ".gitignore", "Rebase"),
        "Crie um repositório, faça 3 commits, crie um branch, gere um conflito de propósito e resolva.",
        (S("Pro Git (livro oficial, em português)", "https://git-scm.com/book/pt-br/v2",
           "Pro Git (livro oficial do Git)"),),
        ("ms-intro-git",),
    ),
    "github": Guide(
        "GitHub hospeda repositórios Git e adiciona colaboração: issues, pull requests, revisão de código, "
        "Actions (CI/CD) e Pages.",
        ("Conta, repositórios e README", "Clonar, push e pull", "Issues", "Pull requests e revisão", "Forks",
         "GitHub Actions", "GitHub Pages", "Segurança (2FA, Dependabot)"),
        "Publique um projeto seu com README e abra um pull request para você mesmo, revisando as mudanças.",
        (S("Introdução à documentação do GitHub", "https://docs.github.com/pt/get-started", "GitHub Docs"),
         S("GitHub Learn (cursos práticos)", "https://learn.github.com/skills", "GitHub", EN)),
        ("ms-intro-git",),
    ),
    "docker": Guide(
        "Docker empacota uma aplicação com tudo o que ela precisa num container, que roda igual em qualquer "
        "máquina.",
        ("Containers x máquinas virtuais", "Imagens e containers", "Dockerfile", "Volumes", "Redes",
         "Docker Compose", "Registro de imagens", "Boas práticas (imagens pequenas, sem segredos)"),
        "Escreva um Dockerfile para um script Python seu, construa a imagem e rode o container.",
        (S("Docker Learn", "https://docs.docker.com/learn/", "Docker Docs", EN),
         S("What is a container?", "https://docs.docker.com/learn/content/what-is-a-container/", "Docker Docs", EN)),
    ),
    "ci-cd": Guide(
        "CI/CD automatiza testes e entregas: a cada mudança o código é compilado e testado (integração "
        "contínua) e pode ir para produção automaticamente (entrega contínua).",
        ("Integração contínua", "Pipelines e etapas", "Testes automáticos no pipeline", "Artefatos",
         "Entrega e implantação contínuas", "Ambientes e aprovações", "Segredos no pipeline"),
        "Crie um workflow do GitHub Actions que rode os testes do seu projeto a cada push.",
        (S("Documentação do GitHub Actions", "https://docs.github.com/pt/actions", "GitHub Docs"),
         S("Usar integração contínua",
           "https://learn.microsoft.com/pt-br/devops/develop/what-is-continuous-integration", MS),
         S("Get started with GitLab CI/CD", "https://docs.gitlab.com/ci/", "GitLab Docs", EN)),
    ),
    "terraform": Guide(
        "Terraform descreve infraestrutura em arquivos de código (HCL) e cria, altera ou destrói os recursos "
        "para que fiquem iguais ao descrito.",
        ("Infraestrutura como código", "Providers e recursos", "init, plan, apply e destroy", "Variáveis e "
         "outputs", "Estado (state)", "Módulos", "Boas práticas de estado remoto"),
        "Siga o tutorial 'Get Started' do Terraform usando o provider Docker (não precisa de conta na nuvem).",
        (S("Tutoriais do Terraform", "https://developer.hashicorp.com/terraform/tutorials", "HashiCorp", EN),
         S("Terraform overview", "https://developer.hashicorp.com/terraform/docs", "HashiCorp", EN)),
    ),
    "powershell": Guide(
        "PowerShell é o shell e a linguagem de automação da Microsoft. Trabalha com objetos, não só texto, e "
        "administra Windows, Azure e Microsoft 365.",
        ("Cmdlets e o padrão Verbo-Substantivo", "Get-Help e Get-Command", "Pipeline de objetos",
         "Filtrar e selecionar (Where-Object, Select-Object)", "Variáveis e laços", "Scripts e funções",
         "Módulos", "Política de execução"),
        "Escreva um script que liste os 5 processos que mais usam memória e salve o resultado em CSV.",
        (S("O que é o PowerShell?", "https://learn.microsoft.com/pt-br/powershell/scripting/overview", MS),
         S("Introdução ao PowerShell (PowerShell 101)",
           "https://learn.microsoft.com/pt-br/powershell/scripting/learn/ps101/01-getting-started", MS)),
    ),
    "shell-script": Guide(
        "Shell script automatiza tarefas no terminal Linux (bash): juntar comandos, tomar decisões, repetir "
        "ações e agendar rotinas.",
        ("Shebang e permissão de execução", "Variáveis e aspas", "Condições (if, test)", "Laços (for, while)",
         "Argumentos e códigos de saída", "Funções", "Pipes e redirecionamento", "Agendamento com cron"),
        "Escreva um script que faça backup compactado de uma pasta com a data no nome e valide-o no "
        "ShellCheck.",
        (S("bash(1) — manual do bash", "https://man7.org/linux/man-pages/man1/bash.1.html", "man7.org", EN),
         S("ShellCheck (análise de scripts)", "https://www.shellcheck.net/", "ShellCheck", EN),
         S("The Linux command line for beginners", "https://ubuntu.com/tutorials/command-line-for-beginners",
           "Ubuntu", EN)),
    ),
    "automacao-de-infraestrutura": Guide(
        "Automação de infraestrutura substitui configurações manuais por código versionado e repetível: "
        "provisionar (Terraform), configurar (Ansible) e entregar (CI/CD).",
        ("Infraestrutura como código", "Provisionamento x configuração", "Idempotência", "Ansible",
         "Terraform", "Versionamento e revisão", "Testes de infraestrutura"),
        "Escreva um playbook Ansible que instale e inicie o nginx numa VM, e rode-o duas vezes para ver a "
        "idempotência.",
        (S("O que é a infraestrutura como código (IaC)?",
           "https://learn.microsoft.com/pt-br/devops/deliver/what-is-infrastructure-as-code", MS),
         S("Documentação do Ansible", "https://docs.ansible.com/", "Ansible", EN),
         S("Tutoriais do Terraform", "https://developer.hashicorp.com/terraform/tutorials", "HashiCorp", EN)),
    ),
    # ------------------------------------------------------------ Inteligência Artificial
    "fundamentos-de-ia": Guide(
        "Inteligência Artificial reúne técnicas para que computadores realizem tarefas como reconhecer "
        "padrões, prever valores e gerar texto. Entender o básico ajuda a usar IA com senso crítico.",
        ("O que é e o que não é IA", "Aprendizado de máquina", "Dados de treino e viés", "Visão computacional "
         "e linguagem natural", "IA generativa", "Limitações e alucinações", "Ética e privacidade"),
        "Faça o curso gratuito Elements of AI e escreva um parágrafo sobre um uso de IA no seu dia a dia, "
        "com um risco e um benefício.",
        (S("Elements of AI (curso gratuito)", "https://www.elementsofai.com/", "Universidade de Helsinque", EN),
         S("Introdução aos conceitos de IA",
           "https://learn.microsoft.com/pt-br/training/modules/get-started-ai-fundamentals/", MS)),
        ("ibm-skillsbuild",),
    ),
    "machine-learning": Guide(
        "Machine Learning treina modelos a partir de exemplos para prever ou classificar dados novos, em vez "
        "de programar regras manualmente.",
        ("Aprendizado supervisionado e não supervisionado", "Dados de treino, validação e teste",
         "Regressão", "Classificação", "Overfitting", "Métricas", "scikit-learn", "Redes neurais"),
        "Siga o curso Intro to Machine Learning do Kaggle e treine seu primeiro modelo de árvore de decisão.",
        (S("Curso intensivo de Machine Learning", "https://developers.google.com/machine-learning/crash-course?hl=pt-br",
           "Google for Developers"),
         S("Kaggle Learn: Intro to Machine Learning", "https://www.kaggle.com/learn/intro-to-machine-learning",
           "Kaggle", EN),
         S("Getting Started com scikit-learn", "https://scikit-learn.org/stable/getting_started.html",
           "scikit-learn", EN)),
    ),
    "llms": Guide(
        "LLMs (grandes modelos de linguagem) preveem o próximo trecho de texto e, por isso, conseguem "
        "conversar, resumir e gerar código — mas também erram com confiança.",
        ("Tokens e contexto", "Pré-treino e ajuste fino", "Transformers e atenção", "Temperatura e "
         "amostragem", "Alucinações", "RAG (busca + geração)", "Modelos abertos x fechados", "Avaliação"),
        "Leia a introdução a LLMs do Google e teste o mesmo pedido com temperaturas diferentes num modelo "
        "local, comparando as respostas.",
        (S("Introdução aos modelos de linguagem grandes",
           "https://developers.google.com/machine-learning/crash-course/llm?hl=pt-br", "Google for Developers"),
         S("LLM Course (gratuito)", "https://huggingface.co/learn/llm-course/chapter1/1", "Hugging Face", EN)),
    ),
    "engenharia-de-prompts": Guide(
        "Engenharia de prompts é escrever instruções claras para modelos de linguagem: contexto, tarefa, "
        "formato e exemplos, e testar as respostas.",
        ("Instruções claras e específicas", "Contexto e papel", "Exemplos (few-shot)", "Formato de saída",
         "Dividir tarefas em etapas", "Avaliar e iterar", "Riscos: injeção de prompt"),
        "Escreva um prompt que gere 5 perguntas de múltipla escolha sobre um tema seu em JSON, e melhore até "
        "o formato sair certo 3 vezes seguidas.",
        (S("Guia de Engenharia de Prompt", "https://www.promptingguide.ai/pt", "Prompt Engineering Guide"),
         S("Prompt engineering overview",
           "https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/overview", "Anthropic", EN),
         S("Prompt engineering", "https://developers.openai.com/api/docs/guides/prompt-engineering", "OpenAI",
           EN)),
    ),
    "integracao-com-apis-de-ia": Guide(
        "Integrar APIs de IA é chamar modelos por HTTP a partir do seu programa, tratando chaves, limites, "
        "erros e custos com cuidado.",
        ("Formato de requisição de chat", "Chaves de API e segurança", "Tratamento de erros e tempo limite",
         "Streaming", "Saída estruturada (JSON)", "Custos e limites", "APIs compatíveis (servidores locais)"),
        "Com o LM Studio aberto, envie uma requisição de chat pela API local com curl ou Python e mostre a "
        "resposta.",
        (S("Documentação para desenvolvedores do LM Studio", "https://lmstudio.ai/docs/developer", "LM Studio",
           EN),
         S("Prompt engineering overview",
           "https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/overview", "Anthropic", EN)),
    ),
    "execucao-de-modelos-locais": Guide(
        "Rodar modelos localmente (LM Studio, Ollama) mantém os dados no seu computador e funciona offline. "
        "O limite é a memória: modelos menores e quantizados cabem em máquinas comuns.",
        ("Requisitos de memória (RAM/VRAM)", "Quantização e formato GGUF", "LM Studio", "Ollama",
         "Servidor local e API", "Escolha de modelo", "Desempenho e contexto"),
        "Baixe um modelo pequeno no LM Studio, ligue o servidor local e conecte-o ao Agente de IA do SYSTEM.",
        (LMSTUDIO,
         S("Ollama", "https://github.com/ollama/ollama", "Ollama", EN),
         S("GGUF", "https://huggingface.co/docs/hub/gguf", "Hugging Face", EN)),
    ),
    "aplicacoes-com-ia": Guide(
        "Aplicações com IA combinam modelos com dados e regras do seu sistema: assistentes, busca semântica, "
        "classificação e geração de conteúdo, sempre com revisão humana onde importa.",
        ("Casos de uso e limites", "RAG e busca semântica", "Ferramentas (tool use)", "Avaliação de qualidade",
         "Privacidade e consentimento", "Custos e latência", "Experiência do usuário"),
        "Desenhe uma funcionalidade de IA para um projeto seu: entrada, prompt, saída esperada e como o "
        "usuário revisa o resultado.",
        (S("Hugging Face Learn", "https://huggingface.co/learn", "Hugging Face", EN), LMSTUDIO),
    ),
    # ------------------------------------------------------------ Arquitetura
    "arquitetura-em-camadas": Guide(
        "Arquitetura em camadas separa apresentação, regras de negócio e acesso a dados, para que cada parte "
        "mude sem quebrar as outras.",
        ("Camadas e responsabilidades", "Dependências em uma direção", "N camadas físicas x lógicas",
         "Interfaces entre camadas", "Testes por camada", "Quando a separação atrapalha"),
        "Desenhe as camadas de um sistema que você conhece (ou do próprio SYSTEM: interface, controladores, "
        "serviços, persistência) e explique o que cada uma pode chamar.",
        (S("Estilo de arquitetura de N camadas",
           "https://learn.microsoft.com/pt-br/azure/architecture/guide/architecture-styles/n-tier", MS),
         S("Presentation Domain Data Layering",
           "https://martinfowler.com/bliki/PresentationDomainDataLayering.html", "martinfowler.com", EN)),
    ),
    "monolitos": Guide(
        "Um monólito é uma aplicação implantada como uma única unidade. Bem organizado internamente, é "
        "simples de desenvolver, testar e operar — e costuma ser o melhor começo.",
        ("Vantagens e limites", "Monólito modular", "Fronteiras internas", "Banco compartilhado",
         "Escalar um monólito", "Quando dividir"),
        "Liste os módulos de um sistema monolítico que você conhece e aponte onde estariam as fronteiras se "
        "um dia fosse dividido.",
        (S("Monolith First", "https://martinfowler.com/bliki/MonolithFirst.html", "martinfowler.com", EN),
         AZ_STYLES),
    ),
    "microsservicos": Guide(
        "Microsserviços dividem um sistema em serviços pequenos e independentes, cada um com seus dados, que "
        "se comunicam pela rede. Ganha-se independência; paga-se em complexidade operacional.",
        ("Serviços por capacidade de negócio", "Banco por serviço", "Comunicação síncrona e assíncrona",
         "API gateway", "Observabilidade", "Consistência eventual", "Implantação independente"),
        "Compare em uma tabela monólito e microsserviços para um sistema pequeno: esforço de deploy, testes, "
        "custo e equipe necessária.",
        (S("Estilo de arquitetura de microsserviços",
           "https://learn.microsoft.com/pt-br/azure/architecture/guide/architecture-styles/microservices", MS),
         S("Microservices", "https://martinfowler.com/articles/microservices.html", "martinfowler.com", EN),
         S("Microservices.io", "https://microservices.io/", "Chris Richardson", EN)),
    ),
    "sistemas-distribuidos": Guide(
        "Sistemas distribuídos rodam em várias máquinas que cooperam pela rede. Falhas parciais, atrasos e "
        "concorrência tornam tudo mais difícil do que num único computador.",
        ("Falhas parciais e tempo limite", "Replicação", "Consistência e o teorema CAP", "Consenso (Raft)",
         "Particionamento", "Mensageria", "Idempotência e tentativas"),
        "Explique com um exemplo o que acontece quando uma requisição dá tempo limite: o servidor executou ou "
        "não? Como a idempotência resolve?",
        (S("6.5840 Distributed Systems", "https://pdos.csail.mit.edu/6.824/", "MIT", EN), AZ_PATTERNS),
    ),
    "design-patterns": Guide(
        "Padrões de projeto são soluções conhecidas para problemas recorrentes de design orientado a objetos, "
        "com nomes que facilitam a conversa entre desenvolvedores.",
        ("Criacionais (Factory, Builder, Singleton)", "Estruturais (Adapter, Decorator, Facade)",
         "Comportamentais (Strategy, Observer, Command)", "Quando não usar", "Padrões de nuvem"),
        "Refatore um trecho com vários if/else para o padrão Strategy e compare a legibilidade.",
        (S("Padrões de Projeto", "https://refactoring.guru/pt-br/design-patterns", "Refactoring.Guru"),
         AZ_PATTERNS),
    ),
    "solid": Guide(
        "SOLID são cinco princípios de design orientado a objetos que deixam o código mais fácil de mudar: "
        "responsabilidade única, aberto/fechado, substituição de Liskov, segregação de interfaces e inversão "
        "de dependência.",
        ("Responsabilidade única", "Aberto/fechado", "Substituição de Liskov", "Segregação de interfaces",
         "Inversão de dependência", "Equilíbrio: não exagerar nas abstrações"),
        "Escolha uma classe grande de um projeto seu e divida-a seguindo a responsabilidade única.",
        (S("Princípios arquitetônicos",
           "https://learn.microsoft.com/pt-br/dotnet/architecture/modern-web-apps-azure/architectural-principles",
           MS),
         S("Padrões de Projeto", "https://refactoring.guru/pt-br/design-patterns", "Refactoring.Guru")),
    ),
    "escalabilidade": Guide(
        "Escalabilidade é a capacidade de atender mais carga adicionando recursos, sem reescrever o sistema. "
        "Envolve medir gargalos, cache, filas e escalar vertical ou horizontalmente.",
        ("Medir antes de otimizar", "Escala vertical x horizontal", "Aplicações sem estado", "Cache",
         "Balanceamento de carga", "Filas e processamento assíncrono", "Banco de dados: réplicas e partições"),
        "Identifique o gargalo de um sistema seu (CPU, banco, rede) com uma medição simples e proponha uma "
        "melhoria.",
        (S("Eficiência de desempenho (Azure Well-Architected)",
           "https://learn.microsoft.com/pt-br/azure/well-architected/performance-efficiency/", MS),
         S("AWS Well-Architected", "https://aws.amazon.com/pt/architecture/well-architected/",
           "Amazon Web Services"), TWELVE),
    ),
    "manutencao-de-software": Guide(
        "Manter software é corrigir, adaptar e melhorar código existente sem quebrá-lo: refatoração, testes, "
        "controle da dívida técnica e documentação.",
        ("Código legível", "Refatoração com testes", "Dívida técnica", "Atualização de dependências",
         "Versionamento semântico", "Documentação e changelog", "Revisão de código"),
        "Refatore uma função longa sua em funções menores, mantendo os testes passando.",
        (S("Refatoração", "https://refactoring.guru/pt-br/refactoring", "Refactoring.Guru"),
         S("Technical Debt", "https://martinfowler.com/bliki/TechnicalDebt.html", "martinfowler.com", EN),
         TWELVE),
    ),
    # ------------------------------------------------------------ Competências profissionais
    "ingles-tecnico": Guide(
        "Inglês técnico é ler documentação, mensagens de erro e fóruns em inglês, e escrever commits e "
        "issues de forma clara. A maior parte do material de TI está em inglês.",
        ("Vocabulário de TI", "Leitura de documentação", "Mensagens de erro", "Escrita de commits e issues",
         "Compreensão de vídeos e palestras", "Conversação em reuniões"),
        "Leia uma página de documentação em inglês por dia e anote 5 termos novos com exemplos.",
        (S("BBC Learning English", "https://www.bbc.co.uk/learningenglish", "BBC", EN), TECH_WRITING),
    ),
    "documentacao": Guide(
        "Documentar é explicar o sistema para quem vem depois (inclusive você): README, guias, referência de "
        "API e decisões de arquitetura.",
        ("Público e objetivo", "README", "Tutoriais, guias, referência e explicação (Diátaxis)",
         "Escrita clara e concisa", "Exemplos que funcionam", "Manter atualizado", "Registro de decisões (ADR)"),
        "Reescreva o README de um projeto seu com: o que é, como instalar, como usar e como contribuir.",
        (TECH_WRITING,
         S("Software documentation guide", "https://www.writethedocs.org/guide/", "Write the Docs", EN),
         S("Diátaxis", "https://diataxis.fr/", "Diátaxis", EN)),
    ),
    "comunicacao": Guide(
        "Comunicação em TI é explicar problemas e soluções com clareza para públicos técnicos e não técnicos, "
        "por escrito e em conversa.",
        ("Escrita clara", "Adaptar ao público", "Relatar problemas (contexto, passos, esperado x obtido)",
         "Apresentações curtas", "Escuta ativa", "Feedback"),
        "Escreva um relato de problema no formato: contexto, passos para reproduzir, resultado esperado e "
        "obtido.",
        (S("Technical Writing One", "https://developers.google.com/tech-writing/one", "Google for Developers",
           EN), EV),
        ("ev-bradesco",),
    ),
    "resolucao-de-problemas": Guide(
        "Resolver problemas é dividir um desafio grande em partes, levantar hipóteses e testar, aprendendo com "
        "cada tentativa — a habilidade central da programação e do suporte.",
        ("Entender o problema", "Dividir em partes", "Exemplos e casos de borda", "Pseudocódigo",
         "Testar hipóteses", "Depuração", "Revisar a solução"),
        "Resolva um problema do CS50 escrevendo antes, em português, os passos da solução.",
        (S("CS50x — Introdução à Ciência da Computação (Harvard, gratuito)", "https://cs50.harvard.edu/x/",
           "Harvard University", EN),
         S("Algoritmos", "https://www.khanacademy.org/computing/computer-science/algorithms", "Khan Academy", EN)),
    ),
    "pensamento-critico": Guide(
        "Pensamento crítico é avaliar informações e argumentos antes de aceitar: checar fontes, separar fatos "
        "de opiniões e reconhecer vieses — essencial também para usar IA com segurança.",
        ("Fatos, opiniões e evidências", "Avaliar fontes", "Vieses cognitivos", "Argumentos e falácias",
         "Decisão com dados", "Checar respostas de IA"),
        "Pegue uma resposta de IA sobre um tema técnico e confira cada afirmação em uma fonte oficial.",
        (SKILLSBUILD, EV),
        ("ibm-skillsbuild", "ev-bradesco"),
    ),
    "gestao-de-projetos": Guide(
        "Gestão de projetos organiza escopo, prazo, pessoas e riscos para entregar resultados. Em TI, métodos "
        "ágeis como Scrum e Kanban são os mais comuns.",
        ("Escopo e objetivos", "Métodos ágeis", "Scrum: papéis, eventos e artefatos", "Kanban", "Estimativas",
         "Riscos", "Acompanhamento e retrospectiva"),
        "Organize um projeto seu num quadro Kanban (a fazer, fazendo, feito) por duas semanas e faça uma "
        "retrospectiva no fim.",
        (S("O que significa ágil?", "https://www.atlassian.com/br/agile", "Atlassian"),
         S("Scrum Guides", "https://scrumguides.org/", "Scrum.org / Scrum Inc.", EN)),
    ),
    "trabalho-em-equipe": Guide(
        "Trabalho em equipe em TI envolve combinar responsabilidades, revisar o trabalho dos colegas, "
        "compartilhar conhecimento e resolver conflitos com respeito.",
        ("Papéis e acordos", "Comunicação assíncrona", "Revisão de código respeitosa", "Compartilhar "
         "conhecimento", "Conflitos", "Retrospectivas"),
        "Use uma 'jogada' do Team Playbook da Atlassian (por exemplo, papéis e responsabilidades) com um "
        "grupo de estudo ou de trabalho.",
        (S("Team Playbook", "https://www.atlassian.com/br/team-playbook", "Atlassian"),
         S("Scrum Guides", "https://scrumguides.org/", "Scrum.org / Scrum Inc.", EN)),
    ),
}
