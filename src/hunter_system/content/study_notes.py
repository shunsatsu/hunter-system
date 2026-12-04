"""Material de revisão próprio do SYSTEM (versão 0.2.0): um resumo por habilidade do conteúdo inicial.

Texto original, escrito para este projeto. Não substitui a documentação oficial (veja
study_sources.py): serve para revisar rápido o essencial antes do questionário.

Formato de cada nota:
    summary  – o que é e para que serve (1 parágrafo)
    points   – pontos-chave
    example  – exemplo curto (código ou comandos)
    pitfalls – erros comuns
    check    – pergunta de autoverificação (resposta no fim, depois de "→")
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Note:
    summary: str
    points: tuple[str, ...]
    example: str
    pitfalls: tuple[str, ...]
    check: str


NOTES: dict[str, Note] = {
    # ================================================================== PYTHON
    "python.basics": Note(
        "Um programa Python é uma sequência de instruções executadas de cima para baixo. Variáveis são nomes que "
        "apontam para valores; o tipo pertence ao valor, não ao nome. Os tipos básicos são int (inteiros), float "
        "(números com parte decimal), str (texto) e bool (True/False).",
        (
            "Atribuição usa = ; comparação usa == .",
            "/ sempre devolve float; // é divisão inteira; % é o resto; ** é potência.",
            "input() sempre devolve str: converta com int() ou float() antes de fazer contas.",
            "print() aceita vários valores separados por vírgula e os separa com espaço.",
            "Nomes de variáveis: letras, dígitos e _, sem começar com dígito; use snake_case.",
            "type(x) mostra o tipo de um valor; isinstance(x, int) testa o tipo.",
        ),
        'nome = input("Seu nome: ")\n'
        'ano = int(input("Ano de nascimento: "))\n'
        "idade = 2026 - ano\n"
        'print(f"Olá, {nome}! Você tem cerca de {idade} anos.")',
        (
            'Somar texto com número: "10" + 5 gera TypeError.',
            "Esquecer de converter o resultado de input() antes de calcular.",
            "Usar = dentro de um if quando queria comparar (==).",
        ),
        "Qual é o resultado de 7 // 2 e de 7 / 2? → 3 (int) e 3.5 (float).",
    ),
    "python.strings": Note(
        "Strings (str) são sequências imutáveis de caracteres. Você acessa partes delas por índice e fatiamento e "
        "cria versões novas com métodos como upper(), strip() e replace(). As f-strings são o jeito moderno de "
        "montar textos com valores.",
        (
            "Índices começam em 0; índices negativos contam do fim (s[-1] é o último caractere).",
            "Fatiamento s[início:fim] inclui o início e exclui o fim; s[::-1] inverte.",
            "Métodos devolvem uma string NOVA: s.upper() não altera s.",
            "split() quebra em lista; ' '.join(lista) junta de volta.",
            "strip() remove espaços das pontas; útil ao ler entrada do usuário.",
            'f-strings: f"{valor:.2f}" formata com 2 casas decimais.',
        ),
        'frase = "  aprender python todo dia  "\n'
        "limpa = frase.strip()\n"
        "palavras = limpa.split()          # ['aprender', 'python', 'todo', 'dia']\n"
        'titulo = " ".join(p.capitalize() for p in palavras)\n'
        'print(f"{titulo} ({len(palavras)} palavras)")',
        (
            's[0] = "X" gera TypeError: strings não mudam; crie outra string.',
            "Esquecer que o fim do fatiamento é exclusivo.",
            "Chamar um método e não guardar o resultado.",
        ),
        'O que "python"[1:4] devolve? → "yth".',
    ),
    "python.control": Note(
        "Estruturas de controle decidem o que executar (if/elif/else) e quantas vezes (for e while). Em Python, o "
        "bloco é definido pela indentação, não por chaves.",
        (
            "if/elif/else: só o primeiro ramo verdadeiro executa.",
            "for percorre qualquer iterável: listas, strings, range(início, fim, passo).",
            "range(5) gera 0, 1, 2, 3, 4 (o fim não entra).",
            "while repete enquanto a condição for verdadeira; garanta que ela vai mudar.",
            "break sai do laço; continue pula para a próxima volta.",
            "O else de um laço roda quando o laço termina SEM break.",
        ),
        "for n in range(1, 16):\n"
        "    if n % 15 == 0:\n"
        '        print("FizzBuzz")\n'
        "    elif n % 3 == 0:\n"
        '        print("Fizz")\n'
        "    elif n % 5 == 0:\n"
        '        print("Buzz")\n'
        "    else:\n"
        "        print(n)",
        (
            "Laço while infinito por esquecer de atualizar a variável de controle.",
            "Misturar tabs e espaços na indentação.",
            "Testar condições na ordem errada (a mais específica deve vir primeiro).",
        ),
        "Quantas vezes o corpo de for i in range(2, 10, 3) executa? → 3 (i = 2, 5, 8).",
    ),
    "python.collections": Note(
        "Python tem quatro coleções nativas principais: list (sequência mutável), tuple (sequência imutável), dict "
        "(pares chave → valor) e set (itens únicos, sem ordem). Escolher a certa deixa o código mais simples e rápido.",
        (
            "list: ordem importa e o conteúdo muda — append, insert, remove, pop, sort.",
            "tuple: dados fixos, como coordenadas; pode ser chave de dict.",
            "dict: busca por chave em tempo constante; d.get(chave, padrão) evita KeyError.",
            "set: remove duplicatas e testa pertinência rápido; tem união (|) e interseção (&).",
            "Chaves de dict e itens de set precisam ser imutáveis (hashable).",
            "Copiar com b = a NÃO copia: os dois nomes apontam para a mesma lista; use a.copy().",
        ),
        'notas = {"ana": [8, 9], "bia": [7]}\n'
        'notas.setdefault("caio", []).append(10)\n'
        "medias = {nome: sum(v) / len(v) for nome, v in notas.items()}\n"
        "aprovados = {n for n, m in medias.items() if m >= 7}\n"
        "print(sorted(aprovados))",
        (
            "Alterar uma lista enquanto a percorre com for.",
            "Usar lista para testar 'x in coleção' muitas vezes (set é muito mais rápido).",
            "Achar que dict.keys() é uma lista (é uma visão; use list() se precisar indexar).",
        ),
        "Qual coleção usar para guardar CPFs já vistos e checar repetição? → set.",
    ),
    "python.functions": Note(
        "Funções dão nome a um bloco de código reutilizável. Recebem parâmetros, podem devolver um valor com return "
        "e têm escopo próprio: variáveis criadas dentro delas não existem fora.",
        (
            "def nome(parâmetros): ... ; sem return explícito, a função devolve None.",
            "Valores padrão: def f(x, vezes=1). Nunca use lista ou dict como padrão (são compartilhados).",
            "Argumentos nomeados deixam a chamada clara: f(x=3, vezes=2).",
            "*args recebe posicionais extras (tupla); **kwargs recebe nomeados extras (dict).",
            "Escopo LEGB: local, envolvente, global, embutido.",
            "Docstring (string logo após o def) documenta o que a função faz.",
        ),
        "def media(*valores, casas=1):\n"
        '    """Média dos valores, arredondada."""\n'
        "    if not valores:\n"
        "        return None\n"
        "    return round(sum(valores) / len(valores), casas)\n\n"
        "print(media(7, 8, 10))          # 8.3\n"
        "print(media(7, 8, 10, casas=2)) # 8.33",
        (
            "def f(itens=[]) — a mesma lista é reaproveitada em todas as chamadas.",
            "Confundir print (mostra) com return (devolve).",
            "Modificar variável global dentro da função sem perceber.",
        ),
        "O que uma função sem return devolve? → None.",
    ),
    "python.comprehensions": Note(
        "Compreensões criam listas, dicts e sets a partir de outro iterável numa só expressão. Expressões geradoras "
        "são parecidas, mas produzem os valores sob demanda (avaliação preguiçosa), sem montar tudo na memória.",
        (
            "Lista: [expr for x in itens if condição].",
            "Dict: {chave: valor for ...}; set: {expr for ...}.",
            "Gerador: (expr for x in itens) — ideal para sum(), any(), all(), max().",
            "Um gerador só pode ser percorrido uma vez.",
            "Prefira laço normal quando a lógica tiver vários passos: legibilidade primeiro.",
        ),
        "nums = range(1, 11)\n"
        "pares = [n for n in nums if n % 2 == 0]\n"
        "quadrados = {n: n * n for n in pares}\n"
        "total = sum(n * n for n in nums)   # gerador: não cria lista\n"
        "print(pares, quadrados, total)",
        (
            "Compreensões aninhadas demais (difíceis de ler).",
            "Usar compreensão só pelo efeito colateral (ex.: [print(x) for x in itens]).",
            "Tentar reutilizar um gerador já consumido.",
        ),
        "Qual é a diferença entre [x for x in r] e (x for x in r)? → a primeira cria a lista inteira; a segunda é um gerador preguiçoso.",
    ),
    "python.files": Note(
        "Ler e gravar arquivos é a forma mais simples de persistir dados. O bloco with garante que o arquivo seja "
        "fechado mesmo se der erro. Exceções sinalizam falhas e são tratadas com try/except.",
        (
            'open(caminho, "r"|"w"|"a", encoding="utf-8"); "w" apaga o conteúdo anterior.',
            "with open(...) as f: fecha o arquivo automaticamente.",
            "Ler: f.read(), f.readlines() ou percorrer f linha a linha.",
            "try/except captura exceções específicas: FileNotFoundError, ValueError, KeyError…",
            "else roda se não houve exceção; finally roda sempre.",
            "raise lança uma exceção; não capture Exception genérica sem motivo.",
        ),
        "from pathlib import Path\n\n"
        'arquivo = Path("notas.txt")\n'
        "try:\n"
        '    with arquivo.open(encoding="utf-8") as f:\n'
        "        notas = [float(linha) for linha in f if linha.strip()]\n"
        "except FileNotFoundError:\n"
        "    notas = []\n"
        "except ValueError as erro:\n"
        '    print(f"Linha inválida: {erro}")\n'
        "    notas = []\n"
        'print(f"{len(notas)} notas lidas")',
        (
            "Esquecer encoding=\"utf-8\" no Windows e corromper acentos.",
            "Usar except: sem tipo e esconder erros reais.",
            "Abrir com \"w\" quando queria acrescentar (\"a\").",
        ),
        "Quando o bloco finally executa? → sempre, com ou sem exceção.",
    ),
    "python.modules": Note(
        "Módulos são arquivos .py; pacotes são pastas de módulos. import reaproveita código. Ambientes virtuais (venv) "
        "isolam as bibliotecas de cada projeto, e o pip instala pacotes dentro deles.",
        (
            "import math / from math import sqrt / import numpy as np.",
            'if __name__ == "__main__": roda só quando o arquivo é executado diretamente, não ao ser importado.',
            "python -m venv .venv cria o ambiente; ative-o antes de instalar pacotes.",
            "pip install pacote; pip freeze > requirements.txt registra as versões.",
            "Nunca versione a pasta .venv no Git: ela é recriável.",
        ),
        "# Windows (PowerShell)\n"
        "py -m venv .venv\n"
        ".\\.venv\\Scripts\\Activate.ps1\n"
        "pip install requests\n"
        "pip freeze > requirements.txt",
        (
            "Instalar pacotes no Python global e misturar versões entre projetos.",
            "Dar ao seu arquivo o nome de um módulo padrão (ex.: random.py) e quebrar o import.",
            "Esquecer de ativar o venv antes do pip install.",
        ),
        "Para que serve if __name__ == \"__main__\"? → para executar código só quando o arquivo é o programa principal.",
    ),
    "python.oop": Note(
        "Orientação a objetos agrupa dados (atributos) e comportamento (métodos) em classes. Cada objeto é uma "
        "instância da classe. Herança reaproveita e especializa comportamento.",
        (
            "class Conta: define a classe; Conta() cria uma instância.",
            "__init__ inicializa os atributos; self é a própria instância.",
            "Métodos são funções da classe que recebem self.",
            "Herança: class Poupanca(Conta); super().__init__(...) chama o pai.",
            "Encapsulamento por convenção: _atributo indica uso interno.",
            "Prefira composição (ter um objeto) a herança quando não for 'é um'.",
        ),
        "class Conta:\n"
        "    def __init__(self, titular, saldo=0.0):\n"
        "        self.titular = titular\n"
        "        self._saldo = saldo\n\n"
        "    def depositar(self, valor):\n"
        "        if valor <= 0:\n"
        '            raise ValueError("Valor deve ser positivo")\n'
        "        self._saldo += valor\n\n"
        "    @property\n"
        "    def saldo(self):\n"
        "        return self._saldo\n\n"
        'c = Conta("Ana")\n'
        "c.depositar(50)\n"
        "print(c.saldo)",
        (
            "Esquecer self nos parâmetros do método.",
            "Criar atributos de classe mutáveis compartilhados por todas as instâncias.",
            "Herança profunda demais para reaproveitar pouca coisa.",
        ),
        "O que super().__init__() faz numa subclasse? → executa a inicialização da classe pai.",
    ),
    "python.testing": Note(
        "Testes automatizados verificam que o código faz o que deveria e avisam quando uma mudança quebra algo. "
        "Com pytest, um teste é uma função test_* com assert.",
        (
            "Arquivos test_*.py e funções test_* são descobertos automaticamente pelo pytest.",
            "assert expressão — se for falsa, o teste falha mostrando os valores.",
            "pytest.raises(TipoDeErro) verifica que uma exceção acontece.",
            "Fixtures preparam dados ou recursos reutilizáveis (ex.: tmp_path, uma pasta temporária).",
            "Teste comportamento, não detalhes internos; um teste deve ter um motivo para falhar.",
            "Rode com: python -m pytest -q.",
        ),
        "import pytest\n"
        "from conta import Conta\n\n"
        "def test_deposito_soma_ao_saldo():\n"
        '    c = Conta("Ana")\n'
        "    c.depositar(30)\n"
        "    assert c.saldo == 30\n\n"
        "def test_deposito_negativo_falha():\n"
        "    with pytest.raises(ValueError):\n"
        '        Conta("Ana").depositar(-5)',
        (
            "Testes que dependem da ordem de execução ou de dados reais do usuário.",
            "Testar só o 'caminho feliz' e esquecer os erros.",
            "Comparar floats com == (use pytest.approx).",
        ),
        "Como verificar que uma função lança ValueError? → with pytest.raises(ValueError): ...",
    ),
    # ================================================================== LINUX
    "linux.fs": Note(
        "No Linux tudo fica numa única árvore que começa em / (raiz). Cada diretório tem um papel definido pelo "
        "padrão FHS, e saber onde as coisas ficam acelera qualquer diagnóstico.",
        (
            "/etc: configurações do sistema (texto).",
            "/home: pastas dos usuários; /root: pasta do administrador.",
            "/var: dados que mudam — logs em /var/log, filas, caches.",
            "/usr: programas e bibliotecas instalados; /usr/bin tem a maioria dos comandos.",
            "/tmp: temporários, podem ser apagados no reinício.",
            "/dev: dispositivos; /proc e /sys: informações do kernel em forma de arquivos.",
        ),
        "ls /\n"
        "ls /etc | head\n"
        "du -sh /var/log\n"
        "cat /etc/os-release",
        (
            "Guardar dados importantes em /tmp.",
            "Editar arquivos de /etc sem fazer cópia de segurança antes.",
            "Confundir /root (pasta do root) com / (raiz).",
        ),
        "Onde ficam normalmente os logs do sistema? → em /var/log.",
    ),
    "linux.terminal": Note(
        "O terminal é onde você conversa com o shell (normalmente o bash). Você navega pela árvore de diretórios com "
        "poucos comandos e encontra ajuda dentro do próprio sistema.",
        (
            "pwd mostra onde você está; cd muda de diretório; ls lista.",
            "Caminho absoluto começa em / ; relativo parte do diretório atual.",
            ". é o diretório atual; .. é o pai; ~ é a sua pasta pessoal.",
            "ls -la mostra arquivos ocultos (começam com .) e detalhes.",
            "man comando abre o manual; comando --help mostra um resumo.",
            "Tab completa nomes; seta para cima repete comandos; Ctrl+C interrompe.",
        ),
        "pwd\n"
        "cd /var/log\n"
        "ls -la\n"
        "cd ~\n"
        "man ls",
        (
            "Esquecer que nomes são sensíveis a maiúsculas (Docs ≠ docs).",
            "Espaços em nomes sem aspas: cd Meus Arquivos falha; use cd \"Meus Arquivos\".",
            "Rodar comandos copiados da internet sem entender o que fazem.",
        ),
        "Como voltar para a pasta pessoal de qualquer lugar? → cd ~ (ou só cd).",
    ),
    "linux.files": Note(
        "Gerenciar arquivos no terminal é rápido e scriptável: criar, copiar, mover, renomear, apagar e localizar.",
        (
            "mkdir -p a/b/c cria a árvore inteira.",
            "cp origem destino; cp -r copia pastas.",
            "mv move E renomeia.",
            "rm apaga sem lixeira; rm -r apaga pastas — confira antes.",
            "touch cria arquivo vazio; find procura por nome, tipo, tamanho e data.",
            "Curingas: *.log, arquivo?.txt.",
        ),
        "mkdir -p projeto/docs\n"
        "cp notas.txt projeto/docs/\n"
        "mv projeto/docs/notas.txt projeto/docs/leia-me.txt\n"
        'find . -name "*.log" -mtime -7\n'
        "rm -i lixo.tmp",
        (
            "rm -rf com caminho errado: não há como desfazer.",
            "mv sobrescreve o destino sem avisar (use -i para confirmar).",
            "Esquecer o -r ao copiar diretórios.",
        ),
        "Qual comando renomeia um arquivo? → mv nome-antigo nome-novo.",
    ),
    "linux.text": Note(
        "Boa parte da administração Linux é ler e filtrar texto: logs, configurações e saídas de comandos. Pipes (|) "
        "ligam comandos pequenos em cadeias poderosas.",
        (
            "cat mostra; less pagina (q sai, / busca).",
            "head -n 20 e tail -n 20 mostram o começo e o fim; tail -f acompanha em tempo real.",
            "grep padrão arquivo filtra linhas; -i ignora maiúsculas, -r busca em pastas, -v inverte.",
            "> grava a saída num arquivo (sobrescreve); >> acrescenta; 2> redireciona erros.",
            "sort ordena; uniq -c conta repetições (precisa de entrada ordenada); cut -d: -f1 recorta colunas.",
            "wc -l conta linhas.",
        ),
        "grep -i error /var/log/syslog | tail -n 20\n"
        "cut -d: -f1 /etc/passwd | sort | head\n"
        "cat acessos.log | cut -d' ' -f1 | sort | uniq -c | sort -rn | head",
        (
            "Usar > quando queria >> e perder o conteúdo do arquivo.",
            "uniq sem sort antes (só junta linhas repetidas vizinhas).",
            "Abrir arquivo gigante com cat em vez de less.",
        ),
        "Como ver as 10 últimas linhas de um log e continuar acompanhando? → tail -n 10 -f arquivo.",
    ),
    "linux.users": Note(
        "O Linux é multiusuário: cada processo e arquivo pertence a um usuário e a um grupo. Grupos facilitam dar "
        "permissões a várias pessoas de uma vez. sudo permite executar um comando como administrador.",
        (
            "/etc/passwd lista as contas; /etc/group, os grupos; as senhas (hash) ficam em /etc/shadow.",
            "id mostra seu UID, GID e grupos; whoami, o usuário atual.",
            "useradd -m cria usuário com pasta pessoal; passwd define a senha.",
            "usermod -aG grupo usuário ADICIONA a um grupo (sem -a, substitui todos).",
            "sudo comando executa como root e registra no log.",
            "Princípio do menor privilégio: use root só quando precisar.",
        ),
        "sudo useradd -m -s /bin/bash maria\n"
        "sudo passwd maria\n"
        "sudo usermod -aG developers maria\n"
        "id maria",
        (
            "usermod -G sem -a remove o usuário dos outros grupos.",
            "Trabalhar logado como root o tempo todo.",
            "Esquecer que a mudança de grupo vale só no próximo login.",
        ),
        "Qual opção do usermod adiciona um grupo sem remover os outros? → -aG.",
    ),
    "linux.perms": Note(
        "Cada arquivo tem permissões de leitura (r), escrita (w) e execução (x) para três classes: dono (u), grupo (g) "
        "e outros (o). Elas controlam quem pode ver, alterar ou rodar algo.",
        (
            "ls -l mostra algo como -rwxr-x--- (tipo + dono + grupo + outros).",
            "Octal: r=4, w=2, x=1 → 755 = rwxr-xr-x; 640 = rw-r-----.",
            "chmod u+x script.sh (simbólico) ou chmod 750 script.sh (octal).",
            "Em diretórios, x significa poder entrar (cd) e r, listar.",
            "chown usuário:grupo arquivo muda dono e grupo.",
            "umask define as permissões padrão de arquivos novos (022 é comum).",
        ),
        "ls -l deploy.sh\n"
        "chmod 750 deploy.sh\n"
        "sudo chown maria:developers deploy.sh\n"
        "umask",
        (
            "chmod 777 para 'resolver' um problema: abre o arquivo para todo mundo.",
            "Esquecer o x no diretório e não conseguir entrar nele.",
            "Mudar permissões recursivamente (-R) sem conferir o alvo.",
        ),
        "O que significa a permissão 644? → dono lê e escreve; grupo e outros só leem.",
    ),
    "linux.processes": Note(
        "Todo programa em execução é um processo com um número (PID). Você pode listar, acompanhar, mudar a "
        "prioridade e encerrar processos.",
        (
            "ps aux lista todos os processos; ps -ef é outro formato comum.",
            "top (ou htop) mostra uso de CPU e memória em tempo real.",
            "kill PID envia SIGTERM (pede para encerrar); kill -9 envia SIGKILL (força — último recurso).",
            "comando & roda em segundo plano; jobs, fg e bg controlam as tarefas do shell.",
            "nice e renice ajustam a prioridade (valores maiores = menor prioridade).",
            "pgrep nome encontra o PID pelo nome.",
        ),
        "ps aux | grep nginx\n"
        "pgrep -a python\n"
        "kill 4321\n"
        "nice -n 10 ./backup.sh &\n"
        "top",
        (
            "Usar kill -9 primeiro e impedir que o programa salve o estado.",
            "Matar processos pelo nome sem conferir quais são (ex.: pkill python).",
            "Confundir o PID do grep com o do processo procurado.",
        ),
        "Qual sinal o kill envia por padrão? → SIGTERM (15).",
    ),
    "linux.services": Note(
        "Serviços (daemons) rodam em segundo plano: servidor web, banco, SSH. Na maioria das distribuições atuais, "
        "o systemd os gerencia com systemctl, e o journalctl mostra os logs.",
        (
            "systemctl status nome mostra se está ativo e as últimas linhas de log.",
            "start/stop/restart atuam agora; enable/disable decidem se inicia no boot.",
            "enable --now habilita e inicia de uma vez.",
            "systemctl list-units --type=service --state=running lista os ativos.",
            "journalctl -u nome -e mostra o log do serviço, indo para o fim.",
            "Depois de editar um arquivo de unidade: systemctl daemon-reload.",
        ),
        "sudo systemctl status ssh\n"
        "sudo systemctl enable --now nginx\n"
        "sudo systemctl restart nginx\n"
        "journalctl -u nginx --since \"1 hour ago\"",
        (
            "Iniciar o serviço e esquecer o enable (ele não volta após reiniciar).",
            "Reiniciar sem ler o status/log e repetir o mesmo erro.",
            "Editar a unidade e não rodar daemon-reload.",
        ),
        "Qual a diferença entre start e enable? → start inicia agora; enable faz iniciar no boot.",
    ),
    "linux.packages": Note(
        "Gerenciadores de pacotes instalam, atualizam e removem programas a partir de repositórios confiáveis, "
        "resolvendo dependências. Debian/Ubuntu usam apt; Fedora/RHEL usam dnf.",
        (
            "apt update atualiza a LISTA de pacotes; apt upgrade instala as atualizações.",
            "apt install / apt remove / apt purge (remove também as configurações).",
            "apt search termo e apt show pacote consultam.",
            "dnf install, dnf remove e dnf upgrade fazem o mesmo no Fedora.",
            "Prefira o repositório oficial a baixar instaladores de sites aleatórios.",
        ),
        "sudo apt update\n"
        "sudo apt upgrade\n"
        "apt search htop\n"
        "sudo apt install htop\n"
        "sudo apt remove htop",
        (
            "Rodar apt install sem apt update antes e receber versões antigas ou erro 404.",
            "Adicionar repositórios de terceiros sem confiar na origem.",
            "Interromper uma atualização no meio.",
        ),
        "O que apt update faz? → atualiza a lista de pacotes disponíveis (não instala nada).",
    ),
    "linux.shell": Note(
        "Shell scripts automatizam tarefas repetitivas juntando comandos com variáveis, condições e laços. "
        "Um bom script valida as entradas e devolve códigos de saída claros.",
        (
            "Primeira linha: #!/usr/bin/env bash; depois chmod +x script.sh.",
            "Variáveis: nome=valor (sem espaços); use \"$nome\" sempre entre aspas.",
            "$1, $2… são os argumentos; $# é a quantidade; $? é o código de saída do último comando.",
            "if [[ condição ]]; then … fi; for x in lista; do … done.",
            "exit 0 = sucesso; qualquer outro número = falha.",
            "set -euo pipefail faz o script parar no primeiro erro.",
        ),
        "#!/usr/bin/env bash\n"
        "set -euo pipefail\n"
        "if [[ $# -ne 1 ]]; then\n"
        '    echo "uso: $0 PASTA" >&2\n'
        "    exit 1\n"
        "fi\n"
        'destino="backup-$(date +%F).tar.gz"\n'
        'tar -czf "$destino" "$1"\n'
        'echo "Backup criado: $destino"',
        (
            "Variáveis sem aspas quebram com nomes que têm espaço.",
            "Espaços na atribuição: nome = valor é um erro.",
            "Ignorar códigos de saída e continuar após uma falha.",
        ),
        "Como acessar o primeiro argumento de um script? → $1.",
    ),
    "linux.logs": Note(
        "Diagnosticar é coletar evidências antes de mudar algo: logs, uso de disco, memória e processos. Um roteiro "
        "fixo evita palpites.",
        (
            "journalctl -p err -b mostra erros desde o último boot.",
            "Logs tradicionais em /var/log (syslog, auth.log, de cada aplicação).",
            "df -h mostra espaço livre por partição; du -sh * mostra o que ocupa espaço.",
            "free -h mostra memória e swap.",
            "dmesg mostra mensagens do kernel (hardware, drivers).",
            "Anote o que mudou recentemente: muitas falhas vêm de mudanças.",
        ),
        "journalctl -p err -b | tail -n 30\n"
        "df -h\n"
        "sudo du -sh /var/* | sort -h | tail\n"
        "free -h",
        (
            "Reiniciar antes de ler os logs e perder a evidência.",
            "Apagar logs para liberar espaço sem descobrir quem os encheu.",
            "Mudar várias coisas ao mesmo tempo e não saber qual resolveu.",
        ),
        "Qual comando mostra o espaço livre de cada partição? → df -h.",
    ),
    # ================================================================== REDES
    "redes-de-computadores.models": Note(
        "Modelos em camadas dividem a comunicação em responsabilidades. O OSI tem 7 camadas e é usado para raciocinar "
        "e diagnosticar; o TCP/IP tem 4 e é o que a internet de fato usa.",
        (
            "OSI: 1 Física, 2 Enlace, 3 Rede, 4 Transporte, 5 Sessão, 6 Apresentação, 7 Aplicação.",
            "TCP/IP: Acesso à rede (1–2), Internet (3), Transporte (4), Aplicação (5–7).",
            "Enlace: endereços MAC, switches, Ethernet e Wi-Fi.",
            "Rede: endereços IP e roteadores. Transporte: TCP e UDP, com portas.",
            "Aplicação: HTTP, DNS, SMTP, SSH.",
            "Encapsulamento: cada camada acrescenta seu cabeçalho ao descer e o retira ao subir.",
        ),
        "Navegador abre https://exemplo.com\n"
        "  Aplicação  → HTTP dentro de TLS\n"
        "  Transporte → TCP, porta de destino 443\n"
        "  Rede       → IP de origem e de destino\n"
        "  Enlace     → quadro Ethernet/Wi-Fi com MACs\n"
        "  Física     → sinais elétricos ou de rádio",
        (
            "Achar que o switch comum trabalha com IP (ele trabalha com MAC, camada 2).",
            "Decorar as camadas sem associar protocolos e equipamentos a cada uma.",
        ),
        "Em que camada OSI atuam os roteadores? → camada 3 (Rede).",
    ),
    "redes-de-computadores.ipv4": Note(
        "Um endereço IPv4 tem 32 bits, escritos como quatro números de 0 a 255. A máscara separa a parte da rede da "
        "parte do host; o gateway é o roteador que leva o tráfego para fora da rede local.",
        (
            "Exemplo: 192.168.1.10/24 → rede 192.168.1.0, máscara 255.255.255.0.",
            "Faixas privadas (RFC 1918): 10.0.0.0/8, 172.16.0.0/12 e 192.168.0.0/16.",
            "127.0.0.1 é o loopback (a própria máquina).",
            "169.254.x.x (APIPA) indica que o DHCP falhou.",
            "O primeiro endereço identifica a rede e o último é o broadcast; nenhum dos dois vai para hosts.",
            "No Windows: ipconfig /all; no Linux: ip addr e ip route.",
        ),
        "ipconfig /all          # Windows\n"
        "ip addr show           # Linux\n"
        "ip route               # mostra o gateway padrão (default via ...)",
        (
            "Configurar dois hosts com o mesmo IP (conflito).",
            "Máscara diferente entre hosts da mesma rede.",
            "Achar que um endereço privado é acessível diretamente pela internet.",
        ),
        "Um PC recebeu 169.254.20.5. O que provavelmente aconteceu? → não conseguiu um endereço via DHCP.",
    ),
    "redes-de-computadores.subnet": Note(
        "Sub-redes dividem uma rede em partes menores para organizar, isolar e economizar endereços. A notação CIDR "
        "(/n) diz quantos bits pertencem à rede.",
        (
            "Hosts utilizáveis = 2^(32 − n) − 2. /24 → 254; /26 → 62; /30 → 2.",
            "Tamanho do bloco no octeto 'interessante' = 256 − valor da máscara nesse octeto.",
            "/26 = 255.255.255.192 → blocos de 64: .0, .64, .128, .192.",
            "Rede = primeiro endereço do bloco; broadcast = último.",
            "/30 é comum em links ponto a ponto entre roteadores.",
        ),
        "Exemplo: 192.168.10.77/26\n"
        "  bloco de 64 → blocos começam em 0, 64, 128, 192\n"
        "  rede        = 192.168.10.64\n"
        "  broadcast   = 192.168.10.127\n"
        "  hosts       = 192.168.10.65 até 192.168.10.126 (62)",
        (
            "Esquecer de subtrair os 2 endereços reservados.",
            "Calcular o bloco no octeto errado.",
        ),
        "Quantos hosts cabem numa /27? → 30 (2^5 − 2).",
    ),
    "redes-de-computadores.tcpudp": Note(
        "TCP e UDP são os protocolos de transporte. O TCP é orientado a conexão e confiável; o UDP é simples e rápido, "
        "sem garantia de entrega. As portas identificam qual aplicação recebe os dados.",
        (
            "TCP: three-way handshake (SYN, SYN-ACK, ACK), ordem garantida, retransmissão e controle de fluxo.",
            "UDP: sem conexão nem confirmação; bom para DNS, streaming, jogos e VoIP.",
            "Portas conhecidas: 22 SSH, 53 DNS, 80 HTTP, 443 HTTPS, 3389 RDP, 25 SMTP.",
            "Um socket = IP + porta + protocolo.",
            "Portas acima de 49152 costumam ser usadas temporariamente pelo lado cliente.",
        ),
        "# Quais portas estão escutando nesta máquina?\n"
        "netstat -ano            # Windows\n"
        "ss -tulpn               # Linux\n"
        "Test-NetConnection exemplo.com -Port 443   # testa uma porta TCP (PowerShell)",
        (
            "Achar que UDP 'não funciona' porque não há confirmação de entrega.",
            "Liberar a porta no firewall mas esquecer o protocolo (TCP ou UDP).",
        ),
        "Qual é a sequência do three-way handshake? → SYN, SYN-ACK, ACK.",
    ),
    "redes-de-computadores.dns": Note(
        "O DNS traduz nomes (exemplo.com) em endereços IP. É uma base distribuída e hierárquica: raiz, domínios de "
        "topo (.com, .br) e servidores autoritativos de cada domínio, com cache em vários pontos.",
        (
            "A: nome → IPv4. AAAA: nome → IPv6.",
            "CNAME: apelido para outro nome. MX: servidor de e-mail do domínio.",
            "TXT: textos de verificação (SPF, por exemplo). NS: servidores autoritativos.",
            "TTL: por quanto tempo a resposta pode ficar em cache.",
            "O resolvedor recursivo (do provedor ou público) faz o caminho completo por você.",
            "DNS usa normalmente a porta 53 (UDP, e TCP para respostas grandes).",
        ),
        "nslookup exemplo.com\n"
        "nslookup -type=MX exemplo.com\n"
        "Resolve-DnsName exemplo.com -Type AAAA   # PowerShell\n"
        "ipconfig /flushdns                       # limpa o cache do Windows",
        (
            "Mudar um registro e esperar efeito imediato, ignorando o TTL.",
            "Colocar um CNAME no domínio raiz junto com outros registros.",
        ),
        "Qual registro indica o servidor de e-mail de um domínio? → MX.",
    ),
    "redes-de-computadores.dhcp": Note(
        "O DHCP entrega automaticamente IP, máscara, gateway e DNS aos dispositivos. Sem ele, cada máquina precisaria "
        "de configuração manual.",
        (
            "Processo DORA: Discover, Offer, Request, Acknowledge.",
            "O endereço é emprestado por um tempo (lease) e renovado periodicamente.",
            "Reservas associam um IP fixo ao MAC de um dispositivo (ex.: impressora).",
            "O cliente usa a porta UDP 68 e o servidor, a 67.",
            "Sem resposta do servidor, o Windows se atribui um endereço 169.254.x.x.",
        ),
        "ipconfig /release\n"
        "ipconfig /renew\n"
        "ipconfig /all          # mostra o servidor DHCP e o vencimento da concessão",
        (
            "Dois servidores DHCP na mesma rede distribuindo faixas conflitantes.",
            "Dar IP fixo manual dentro da faixa que o DHCP também distribui.",
        ),
        "O que significa a sigla DORA? → Discover, Offer, Request, Acknowledge.",
    ),
    "redes-de-computadores.routing": Note(
        "Roteamento é escolher por onde um pacote segue até a rede de destino. Cada host e roteador consulta sua "
        "tabela de rotas; o que não tem rota específica vai para a rota padrão (gateway).",
        (
            "Rota padrão: 0.0.0.0/0 — 'qualquer destino que eu não conheça'.",
            "A rota mais específica (maior prefixo) vence.",
            "Rotas estáticas são configuradas à mão; protocolos dinâmicos (OSPF, BGP) aprendem sozinhos.",
            "Cada roteador no caminho é um salto (hop); o TTL do pacote diminui a cada salto.",
            "traceroute/tracert mostram os saltos até o destino.",
        ),
        "route print              # Windows: tabela de rotas\n"
        "ip route                 # Linux\n"
        "tracert 8.8.8.8          # Windows\n"
        "traceroute 8.8.8.8       # Linux",
        (
            "Gateway configurado fora da sub-rede do host.",
            "Esquecer a rota de volta: o pacote chega, mas a resposta não retorna.",
        ),
        "Entre 10.0.0.0/8 e 10.1.0.0/16, qual rota vale para 10.1.2.3? → 10.1.0.0/16 (mais específica).",
    ),
    "redes-de-computadores.nat": Note(
        "O NAT traduz endereços privados para um endereço público, permitindo que muitos dispositivos de uma rede "
        "doméstica ou de empresa compartilhem um único IP na internet.",
        (
            "PAT (NAT com portas, ou NAT overload): muitas conexões internas usam o mesmo IP público, diferenciadas por porta.",
            "O roteador guarda uma tabela de traduções para devolver cada resposta ao host certo.",
            "Redirecionamento de portas (port forwarding) expõe um serviço interno: porta pública → IP:porta interno.",
            "NAT não é firewall, embora bloqueie conexões de entrada não solicitadas.",
            "O IPv6 tem endereços suficientes e normalmente dispensa NAT.",
        ),
        "Rede interna 192.168.0.0/24 → roteador → IP público 203.0.113.7\n"
        "  192.168.0.10:51000 → 203.0.113.7:40001 → servidor:443\n"
        "  192.168.0.11:51000 → 203.0.113.7:40002 → servidor:443\n"
        "Port forwarding: 203.0.113.7:8080 → 192.168.0.50:80",
        (
            "Abrir portas no roteador 'para testar' e esquecer abertas.",
            "Achar que NAT substitui as regras de firewall.",
        ),
        "O que permite vários hosts compartilharem um IP público ao mesmo tempo? → PAT (NAT com portas).",
    ),
    "redes-de-computadores.tools": Note(
        "Diagnosticar rede é testar camada por camada, de baixo para cima, até achar onde para. Poucas ferramentas "
        "resolvem a maioria dos casos.",
        (
            "1) Tenho IP? ipconfig /all (ou ip addr).",
            "2) Alcanço o gateway? ping no gateway.",
            "3) Saio para a internet? ping 8.8.8.8 (por IP, sem DNS).",
            "4) O DNS resolve? nslookup exemplo.com.",
            "5) A porta do serviço responde? Test-NetConnection host -Port 443.",
            "tracert/traceroute mostra em qual salto o caminho para.",
        ),
        "ipconfig /all\n"
        "ping 192.168.1.1\n"
        "ping 8.8.8.8\n"
        "nslookup exemplo.com\n"
        "Test-NetConnection exemplo.com -Port 443\n"
        "tracert exemplo.com",
        (
            "Concluir 'a internet caiu' quando só o DNS falhou.",
            "Confiar só no ping: muitos servidores bloqueiam ICMP.",
        ),
        "ping 8.8.8.8 funciona, mas ping google.com não. Qual o provável problema? → DNS.",
    ),
    "redes-de-computadores.security": Note(
        "Segurança de rede limita quem fala com quem. Firewalls filtram o tráfego, a segmentação separa ambientes e "
        "VPNs criam túneis cifrados sobre redes não confiáveis.",
        (
            "Firewall stateful lembra das conexões: permite a resposta do que saiu sem uma regra extra.",
            "Menor privilégio: bloqueie tudo por padrão e libere só o necessário (porta, origem, destino).",
            "Segmentação (VLANs, sub-redes) limita o estrago se um equipamento for comprometido.",
            "VPN cifra o tráfego entre o usuário e a rede da empresa, ou entre sites.",
            "Revise as regras periodicamente e registre o motivo de cada uma.",
        ),
        "# Windows: permitir entrada só na porta 8080 TCP vinda da rede local\n"
        "New-NetFirewallRule -DisplayName \"App 8080\" -Direction Inbound `\n"
        "  -Protocol TCP -LocalPort 8080 -RemoteAddress LocalSubnet -Action Allow",
        (
            "Regras 'any/any' temporárias que ficam para sempre.",
            "Expor RDP (3389) ou SSH (22) direto na internet.",
        ),
        "Qual é a política padrão recomendada para tráfego de entrada? → negar tudo e liberar só o necessário.",
    ),
    # ================================================================== GIT
    "git.basics": Note(
        "Git é um controle de versão distribuído: cada cópia do repositório tem o histórico completo. Ele registra "
        "fotos (commits) do projeto e permite voltar, comparar e trabalhar em paralelo.",
        (
            "Configure uma vez: git config --global user.name e user.email.",
            "git init cria um repositório na pasta atual (a pasta oculta .git).",
            "git clone URL copia um repositório existente.",
            "git config --list mostra a configuração atual.",
            "Defina a branch inicial: git config --global init.defaultBranch main.",
        ),
        'git config --global user.name "Seu Nome"\n'
        'git config --global user.email "voce@exemplo.com"\n'
        "git config --global init.defaultBranch main\n"
        "mkdir projeto && cd projeto\n"
        "git init",
        (
            "Apagar a pasta .git (perde todo o histórico).",
            "Usar um e-mail pessoal num repositório público sem querer (há e-mails 'noreply' para isso).",
        ),
        "Onde o Git guarda o histórico de um repositório? → na pasta .git.",
    ),
    "git.commits": Note(
        "Um commit é uma foto do projeto com autor, data e mensagem. As mudanças passam por três áreas: diretório de "
        "trabalho → área de preparação (staging) → repositório.",
        (
            "git status mostra o estado de cada arquivo.",
            "git add arquivo prepara; git add -p escolhe partes de um arquivo.",
            "git commit -m \"mensagem\" grava o que foi preparado.",
            "git diff mostra o que ainda não foi preparado; git diff --staged, o que já foi.",
            "git log --oneline --graph mostra o histórico resumido.",
            "Bons commits: pequenos, com um propósito e uma mensagem no imperativo.",
        ),
        "git status\n"
        "git add src/app.py\n"
        "git diff --staged\n"
        'git commit -m "Corrige cálculo de média com lista vazia"\n'
        "git log --oneline -5",
        (
            "git add . sem olhar, levando arquivos de teste ou segredos.",
            "Mensagens vagas como 'ajustes' ou 'update'.",
            "Commits enormes misturando várias mudanças.",
        ),
        "Qual comando mostra o que já está preparado para o próximo commit? → git diff --staged.",
    ),
    "git.ignore": Note(
        "O arquivo .gitignore lista padrões de arquivos que o Git deve ignorar: dependências, saídas de build, "
        "arquivos do editor e, principalmente, segredos e dados pessoais.",
        (
            "Um padrão por linha: *.log, .venv/, dist/, .env.",
            "Uma barra no fim indica diretório; ! nega um padrão.",
            ".gitignore só vale para arquivos ainda não rastreados.",
            "Para parar de rastrear algo já commitado: git rm --cached arquivo (mantém o arquivo no disco).",
            "Segredo que já foi para o histórico deve ser trocado: apagar o arquivo não o remove dos commits antigos.",
        ),
        "# .gitignore\n"
        ".venv/\n"
        "__pycache__/\n"
        "dist/\n"
        "*.db\n"
        ".env\n\n"
        "git rm --cached config/segredos.json",
        (
            "Commitar .env com senhas e só depois criar o .gitignore.",
            "Ignorar arquivos que o projeto precisa para funcionar.",
        ),
        "Um arquivo já commitado entrou no .gitignore e continua aparecendo. Por quê? → ainda é rastreado; use git rm --cached.",
    ),
    "git.branches": Note(
        "Uma branch é só um ponteiro leve para um commit. Criar branches é barato e permite desenvolver algo isolado "
        "sem afetar a linha principal.",
        (
            "git branch lista; git branch nome cria.",
            "git switch nome troca; git switch -c nome cria e troca.",
            "HEAD aponta para a branch (e o commit) em que você está.",
            "Cada novo commit avança o ponteiro da branch atual.",
            "git branch -d nome apaga uma branch já integrada.",
        ),
        "git switch -c feature/login\n"
        "# ... edita e faz commits ...\n"
        "git switch main\n"
        "git branch -v",
        (
            "Trocar de branch com mudanças não salvas que conflitam (faça commit ou git stash antes).",
            "Trabalhar dias numa branch sem integrar com a main.",
        ),
        "O que é uma branch no Git, internamente? → um ponteiro móvel para um commit.",
    ),
    "git.merge": Note(
        "Merge integra o histórico de uma branch em outra. Quando os dois lados alteraram as mesmas linhas, surge um "
        "conflito, que você resolve escolhendo o conteúdo final.",
        (
            "Fast-forward: se a branch atual não andou, o ponteiro só avança (sem commit de merge).",
            "Merge commit: junta dois históricos que divergiram (o commit tem dois pais).",
            "Conflitos aparecem entre os marcadores <<<<<<<, ======= e >>>>>>>.",
            "Resolver: editar o arquivo, git add, depois git commit (ou git merge --continue).",
            "git merge --abort desiste e volta ao estado anterior.",
        ),
        "git switch main\n"
        "git merge feature/login\n"
        "# em caso de conflito:\n"
        "git status            # mostra os arquivos em conflito\n"
        "# edite, remova os marcadores e então:\n"
        "git add app.py\n"
        "git commit",
        (
            "Deixar os marcadores de conflito no código.",
            "Resolver escolhendo um lado inteiro sem ler o outro.",
        ),
        "Quando um merge vira fast-forward? → quando a branch de destino não teve commits novos desde a divisão.",
    ),
    "git.remote": Note(
        "Remotos são cópias do repositório em outro lugar (GitHub, GitLab, um servidor). Você envia seus commits e "
        "traz os dos outros.",
        (
            "git remote -v lista os remotos; origin é o nome padrão.",
            "git push envia commits; git push -u origin main liga a branch local à remota.",
            "git fetch baixa sem alterar seus arquivos; git pull = fetch + merge (ou rebase).",
            "Prefira fetch + olhar o log antes de integrar quando houver dúvida.",
            "Autenticação: HTTPS com token ou SSH com chave, nunca a senha da conta.",
        ),
        "git remote add origin https://github.com/usuario/projeto.git\n"
        "git push -u origin main\n"
        "git fetch\n"
        "git log --oneline main..origin/main   # o que chegou\n"
        "git pull",
        (
            "git push --force numa branch compartilhada (apaga o trabalho dos outros).",
            "Commitar tokens de acesso.",
        ),
        "Qual a diferença entre fetch e pull? → fetch só baixa; pull baixa e integra na branch atual.",
    ),
    "git.undo": Note(
        "Git oferece várias formas de desfazer, com riscos diferentes. A regra: em histórico já compartilhado, crie um "
        "commit novo que desfaz (revert); em mudanças só locais, você pode reescrever.",
        (
            "git restore arquivo descarta mudanças não preparadas (perde a edição).",
            "git restore --staged arquivo tira do staging, mantendo a edição.",
            "git revert COMMIT cria um commit que desfaz outro — seguro em branch compartilhada.",
            "git reset --soft HEAD~1 desfaz o último commit, mantendo tudo preparado.",
            "git reset --hard descarta tudo — use com muito cuidado.",
            "git reflog mostra para onde o HEAD apontou: ajuda a recuperar commits 'perdidos'.",
        ),
        "git restore --staged segredo.txt\n"
        "git revert a1b2c3d\n"
        "git reset --soft HEAD~1\n"
        "git reflog",
        (
            "reset --hard com trabalho não commitado.",
            "Reescrever commits que já foram enviados e que outros já baixaram.",
        ),
        "Como desfazer um commit que já está no remoto compartilhado? → git revert.",
    ),
    "git.rebase": Note(
        "Rebase reaplica seus commits sobre outra base, produzindo um histórico linear. É útil para atualizar uma "
        "branch local, mas reescreve commits: novos hashes.",
        (
            "git rebase main (estando na sua branch) reaplica seus commits sobre a main atual.",
            "Conflitos são resolvidos commit a commit: corrija, git add, git rebase --continue.",
            "git rebase --abort volta ao estado anterior.",
            "Regra de ouro: não faça rebase de commits que outras pessoas já usam.",
            "Depois de rebase numa branch já enviada, só force-with-lease, e se a branch for só sua.",
        ),
        "git switch feature/relatorio\n"
        "git fetch origin\n"
        "git rebase origin/main\n"
        "# resolve conflitos, se houver:\n"
        "git add arquivo.py\n"
        "git rebase --continue",
        (
            "Rebase na main compartilhada.",
            "Usar --force em vez de --force-with-lease.",
        ),
        "Qual é a regra de ouro do rebase? → não reescrever commits públicos que outros já usam.",
    ),
    "git.pr": Note(
        "Um pull request (PR) propõe integrar uma branch em outra e abre espaço para revisão de código, discussão e "
        "testes automáticos antes do merge.",
        (
            "PRs pequenos são revisados mais rápido e melhor.",
            "Descrição boa: o que mudou, por quê e como testar.",
            "Revisão: procure bugs, clareza e testes; critique o código, não a pessoa.",
            "Proteção de branch pode exigir aprovação e testes verdes antes do merge.",
            "Formas de merge: merge commit, squash (um commit só) ou rebase.",
        ),
        "git switch -c fix/calculo-media\n"
        "# commits...\n"
        "git push -u origin fix/calculo-media\n"
        "# no GitHub: abrir o pull request, pedir revisão, ajustar, fazer o merge",
        (
            "PRs gigantes misturando refatoração e funcionalidade.",
            "Aprovar sem ler ou sem rodar os testes.",
        ),
        "Por que manter PRs pequenos? → revisão mais rápida, menos riscos e conflitos.",
    ),
    "git.workflow": Note(
        "Fluxos de trabalho definem como a equipe usa branches e versões. Os mais simples (trunk-based, com branches "
        "curtas) reduzem conflitos. Tags marcam versões; o versionamento semântico comunica o tipo de mudança.",
        (
            "Trunk-based: todos integram na main com frequência; branches duram horas ou poucos dias.",
            "Feature flags permitem integrar código ainda não liberado ao usuário.",
            "SemVer: MAJOR.MINOR.PATCH — quebra de compatibilidade, recurso novo, correção.",
            "git tag -a v1.2.0 -m \"...\" cria uma tag anotada; git push --tags envia.",
            "Releases geralmente partem de uma tag.",
        ),
        'git tag -a v0.2.0 -m "Material de estudo e catálogo de cursos"\n'
        "git push origin v0.2.0\n"
        "git tag --list",
        (
            "Branches de longa duração que divergem demais.",
            "Mudar o MAJOR sem quebrar nada, ou quebrar compatibilidade num PATCH.",
        ),
        "Uma correção de bug sem mudança de API muda qual parte da versão? → o PATCH.",
    ),
    # ================================================================== SQL
    "sql.select": Note(
        "SELECT busca dados de tabelas. Você escolhe colunas, a tabela de origem (FROM) e filtra as linhas com WHERE.",
        (
            "SELECT nome, cidade FROM cliente WHERE uf = 'SP';",
            "Operadores: =, <>, <, >, AND, OR, NOT.",
            "LIKE 'Mar%' busca por padrão (% = qualquer sequência, _ = um caractere).",
            "IN ('SP', 'RJ') e BETWEEN 10 AND 20 simplificam filtros.",
            "NULL significa 'desconhecido': use IS NULL / IS NOT NULL, nunca = NULL.",
            "Evite SELECT * em código: liste as colunas de que precisa.",
        ),
        "SELECT nome, email\n"
        "FROM cliente\n"
        "WHERE uf IN ('SP', 'RJ')\n"
        "  AND nome LIKE 'Ma%'\n"
        "  AND telefone IS NOT NULL;",
        (
            "WHERE coluna = NULL (nunca é verdadeiro).",
            "Misturar AND e OR sem parênteses.",
        ),
        "Como filtrar linhas em que email está vazio (NULL)? → WHERE email IS NULL.",
    ),
    "sql.sort": Note(
        "Sem ORDER BY, a ordem das linhas não é garantida. Ordenação, limites e DISTINCT dão forma ao resultado.",
        (
            "ORDER BY coluna ASC (padrão) ou DESC; várias colunas desempatam.",
            "LIMIT n OFFSET m paginam (no SQL Server: TOP ou OFFSET ... FETCH).",
            "DISTINCT remove linhas repetidas do resultado.",
            "Paginação estável precisa de ORDER BY por uma coluna única.",
        ),
        "SELECT DISTINCT cidade\n"
        "FROM cliente\n"
        "ORDER BY cidade;\n\n"
        "SELECT nome, total\n"
        "FROM pedido\n"
        "ORDER BY total DESC, nome\n"
        "LIMIT 10 OFFSET 20;",
        (
            "Confiar na ordem 'natural' da tabela.",
            "Paginação sem ORDER BY, que repete ou pula linhas.",
        ),
        "Como pegar os 5 maiores pedidos? → ORDER BY total DESC LIMIT 5.",
    ),
    "sql.aggregate": Note(
        "Funções de agregação resumem várias linhas num valor. GROUP BY cria um resumo por grupo, e HAVING filtra os "
        "grupos depois de agregados.",
        (
            "COUNT(*) conta linhas; COUNT(coluna) ignora NULL.",
            "SUM, AVG, MIN e MAX.",
            "Toda coluna do SELECT que não é agregada deve estar no GROUP BY.",
            "WHERE filtra linhas ANTES de agrupar; HAVING filtra grupos DEPOIS.",
            "Ordem lógica: FROM → WHERE → GROUP BY → HAVING → SELECT → ORDER BY.",
        ),
        "SELECT uf, COUNT(*) AS clientes, AVG(renda) AS renda_media\n"
        "FROM cliente\n"
        "WHERE ativo = 1\n"
        "GROUP BY uf\n"
        "HAVING COUNT(*) >= 10\n"
        "ORDER BY clientes DESC;",
        (
            "Usar WHERE com função de agregação (é no HAVING).",
            "Selecionar coluna não agrupada e receber erro ou valor arbitrário.",
        ),
        "Qual a diferença entre WHERE e HAVING? → WHERE filtra linhas; HAVING filtra grupos já agregados.",
    ),
    "sql.joins": Note(
        "JOIN combina linhas de tabelas relacionadas, normalmente ligando a chave estrangeira de uma à chave primária "
        "da outra.",
        (
            "INNER JOIN: só as linhas que têm correspondência nos dois lados.",
            "LEFT JOIN: todas as linhas da esquerda; colunas da direita ficam NULL quando não há par.",
            "A condição vai no ON: ON p.cliente_id = c.id.",
            "Use apelidos (c, p) para encurtar e evitar ambiguidade.",
            "LEFT JOIN + WHERE direita.id IS NULL encontra registros 'sem par'.",
        ),
        "SELECT c.nome, COUNT(p.id) AS pedidos\n"
        "FROM cliente AS c\n"
        "LEFT JOIN pedido AS p ON p.cliente_id = c.id\n"
        "GROUP BY c.id, c.nome\n"
        "ORDER BY pedidos DESC;",
        (
            "Esquecer o ON e gerar um produto cartesiano.",
            "Filtrar a tabela da direita no WHERE e transformar o LEFT em INNER sem querer.",
        ),
        "Como listar clientes que nunca fizeram pedido? → LEFT JOIN pedido ... WHERE p.id IS NULL.",
    ),
    "sql.ddl": Note(
        "DDL (Data Definition Language) cria e altera a estrutura do banco: tabelas, colunas e restrições. Boas "
        "restrições impedem dados inválidos na origem.",
        (
            "CREATE TABLE com tipo de cada coluna.",
            "PRIMARY KEY identifica cada linha de forma única.",
            "FOREIGN KEY garante que a referência aponta para uma linha existente.",
            "NOT NULL, UNIQUE e CHECK validam os valores.",
            "ALTER TABLE adiciona ou altera colunas; DROP TABLE apaga a tabela inteira.",
        ),
        "CREATE TABLE cliente (\n"
        "    id     INTEGER PRIMARY KEY,\n"
        "    nome   TEXT NOT NULL,\n"
        "    email  TEXT UNIQUE,\n"
        "    idade  INTEGER CHECK (idade >= 0)\n"
        ");\n\n"
        "CREATE TABLE pedido (\n"
        "    id         INTEGER PRIMARY KEY,\n"
        "    cliente_id INTEGER NOT NULL REFERENCES cliente(id),\n"
        "    total      NUMERIC NOT NULL CHECK (total >= 0)\n"
        ");",
        (
            "Tabelas sem chave primária.",
            "Validar dados só na aplicação e deixar o banco aceitar qualquer coisa.",
        ),
        "Qual restrição impede um pedido de apontar para um cliente inexistente? → FOREIGN KEY.",
    ),
    "sql.dml": Note(
        "DML (Data Manipulation Language) insere, altera e apaga linhas. UPDATE e DELETE sem WHERE atingem a tabela "
        "inteira, então confira sempre o filtro antes.",
        (
            "INSERT INTO tabela (colunas) VALUES (...);",
            "UPDATE tabela SET coluna = valor WHERE condição;",
            "DELETE FROM tabela WHERE condição;",
            "Teste o WHERE com um SELECT antes de rodar UPDATE ou DELETE.",
            "Em código, use parâmetros (?) em vez de montar o SQL com texto: evita SQL injection.",
        ),
        "INSERT INTO cliente (nome, email) VALUES ('Ana', 'ana@exemplo.com');\n\n"
        "SELECT * FROM cliente WHERE email = 'ana@exemplo.com';   -- confira antes\n"
        "UPDATE cliente SET nome = 'Ana Souza' WHERE email = 'ana@exemplo.com';\n"
        "DELETE FROM cliente WHERE id = 42;",
        (
            "UPDATE ou DELETE sem WHERE.",
            "Concatenar entrada do usuário no SQL (abre brecha para SQL injection).",
        ),
        "O que acontece com DELETE FROM cliente; sem WHERE? → apaga todas as linhas da tabela.",
    ),
    "sql.modeling": Note(
        "Modelar é decidir quais tabelas existem e como se relacionam. A normalização remove repetição, para que cada "
        "fato fique em um lugar só.",
        (
            "Entidades viram tabelas; atributos viram colunas.",
            "1:N — a chave estrangeira fica no lado N (pedido.cliente_id).",
            "N:N — use uma tabela de ligação (aluno_curso com aluno_id e curso_id).",
            "1FN: valores atômicos, sem listas dentro de uma coluna.",
            "2FN: sem dependência de só parte de uma chave composta.",
            "3FN: colunas que não são chave não dependem de outras colunas que não são chave.",
        ),
        "-- N:N entre aluno e curso\n"
        "CREATE TABLE aluno_curso (\n"
        "    aluno_id INTEGER NOT NULL REFERENCES aluno(id),\n"
        "    curso_id INTEGER NOT NULL REFERENCES curso(id),\n"
        "    PRIMARY KEY (aluno_id, curso_id)\n"
        ");",
        (
            "Guardar 'telefones' como texto separado por vírgulas numa coluna (viola a 1FN).",
            "Repetir o nome do cliente em cada pedido (atualizações ficam inconsistentes).",
        ),
        "Como representar uma relação N:N? → com uma tabela de ligação com as duas chaves estrangeiras.",
    ),
    "sql.transactions": Note(
        "Uma transação agrupa operações que precisam acontecer juntas: ou todas valem (COMMIT) ou nenhuma (ROLLBACK). "
        "É o que garante, por exemplo, que uma transferência não debite sem creditar.",
        (
            "BEGIN inicia; COMMIT confirma; ROLLBACK desfaz.",
            "ACID: Atomicidade, Consistência, Isolamento, Durabilidade.",
            "Isolamento: transações simultâneas não enxergam resultados parciais umas das outras.",
            "Mantenha transações curtas para não travar outras operações.",
        ),
        "BEGIN;\n"
        "UPDATE conta SET saldo = saldo - 100 WHERE id = 1;\n"
        "UPDATE conta SET saldo = saldo + 100 WHERE id = 2;\n"
        "COMMIT;   -- se algo falhar no meio: ROLLBACK;",
        (
            "Esquecer o COMMIT e perder as alterações ao fechar a conexão.",
            "Transações longas, esperando ação do usuário no meio.",
        ),
        "O que a Atomicidade garante? → que todas as operações da transação valem, ou nenhuma.",
    ),
    "sql.indexes": Note(
        "Índices são estruturas auxiliares (geralmente árvores B) que aceleram buscas e ordenações, como o índice "
        "remissivo de um livro. Em troca, ocupam espaço e deixam as escritas um pouco mais lentas.",
        (
            "Crie índices para colunas muito usadas em WHERE, JOIN e ORDER BY.",
            "Chaves primárias e UNIQUE já criam índice.",
            "Índice composto (a, b) ajuda filtros por a, ou por a e b — não só por b.",
            "EXPLAIN (ou EXPLAIN QUERY PLAN no SQLite) mostra se a consulta usa índice.",
            "Índices demais deixam INSERT e UPDATE mais lentos.",
        ),
        "CREATE INDEX pedido_cliente ON pedido (cliente_id);\n"
        "EXPLAIN SELECT * FROM pedido WHERE cliente_id = 7;\n"
        "-- SQLite: EXPLAIN QUERY PLAN SELECT ...",
        (
            "Criar índice em toda coluna 'por garantia'.",
            "Aplicar função na coluna do filtro (WHERE lower(email) = ...) e impedir o uso do índice comum.",
        ),
        "Um índice em (uf, cidade) ajuda um filtro só por cidade? → normalmente não; a primeira coluna precisa estar no filtro.",
    ),
    "sql.subqueries": Note(
        "Subconsultas são consultas dentro de outra consulta. CTEs (WITH) dão nome a uma subconsulta e deixam "
        "consultas longas legíveis, passo a passo.",
        (
            "Em WHERE: WHERE id IN (SELECT ...).",
            "EXISTS (SELECT 1 ...) testa se existe ao menos uma linha — costuma ser eficiente.",
            "Em FROM: a subconsulta vira uma tabela temporária com apelido.",
            "WITH nome AS (SELECT ...) SELECT ... FROM nome;",
            "Subconsulta correlacionada usa colunas da consulta externa (roda para cada linha).",
        ),
        "WITH gasto AS (\n"
        "    SELECT cliente_id, SUM(total) AS total\n"
        "    FROM pedido\n"
        "    GROUP BY cliente_id\n"
        ")\n"
        "SELECT c.nome, g.total\n"
        "FROM cliente AS c\n"
        "JOIN gasto AS g ON g.cliente_id = c.id\n"
        "WHERE g.total > (SELECT AVG(total) FROM gasto);",
        (
            "NOT IN com subconsulta que pode devolver NULL (o resultado fica vazio); prefira NOT EXISTS.",
            "Aninhar subconsultas demais em vez de usar CTEs.",
        ),
        "Qual a vantagem de uma CTE (WITH)? → dar nome a etapas e deixar a consulta legível.",
    ),
}


def note_for(skill_code: str) -> Note | None:
    return NOTES.get(skill_code)

