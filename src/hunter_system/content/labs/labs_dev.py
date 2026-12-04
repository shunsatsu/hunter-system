"""Laboratórios — Desenvolvimento de software e Banco de dados (textos originais do SYSTEM)."""

from __future__ import annotations

from hunter_system.content.labs.model import A, C, Lab

PY_NOTE = "Use só recursos básicos do Python (input, print, listas, dicionários, laços)."

LOJA = """
CREATE TABLE clientes (id INTEGER PRIMARY KEY, nome TEXT NOT NULL, cidade TEXT NOT NULL);
CREATE TABLE produtos (id INTEGER PRIMARY KEY, nome TEXT NOT NULL, categoria TEXT NOT NULL, preco REAL NOT NULL);
CREATE TABLE pedidos (id INTEGER PRIMARY KEY, cliente_id INTEGER NOT NULL REFERENCES clientes(id),
                      produto_id INTEGER NOT NULL REFERENCES produtos(id), quantidade INTEGER NOT NULL,
                      data TEXT NOT NULL);
INSERT INTO clientes VALUES (1,'Ana','Recife'),(2,'Bruno','Natal'),(3,'Carla','Recife'),(4,'Diego','Olinda'),
                            (5,'Eva','Natal');
INSERT INTO produtos VALUES (1,'Teclado','Periféricos',150.0),(2,'Mouse','Periféricos',80.0),
                            (3,'Monitor','Vídeo',900.0),(4,'Cabo HDMI','Vídeo',35.0),(5,'SSD 1TB','Armazenamento',420.0);
INSERT INTO pedidos VALUES (1,1,1,1,'2026-10-02'),(2,1,2,2,'2026-10-05'),(3,2,3,1,'2026-10-07'),
                           (4,3,5,1,'2026-11-01'),(5,3,4,3,'2026-11-03'),(6,2,2,1,'2026-11-10'),
                           (7,1,3,1,'2026-11-21'),(8,4,1,2,'2026-11-25');
"""

LABS_DEV: tuple[Lab, ...] = (
    # ------------------------------------------------------------------ Python
    Lab("python-idade", "python", "Calculadora de idade", "python", 10,
        "Um formulário de cadastro precisa calcular a idade aproximada a partir do ano de nascimento.",
        "Leia o nome (1ª linha) e o ano de nascimento (2ª linha). Considere o ano atual como 2026 e imprima "
        "exatamente: Olá, <nome>! Você tem <idade> anos.\n" + PY_NOTE,
        skill="python.basics", hints=("input() devolve texto: converta o ano com int().",),
        starter="nome = input()\nano = input()\n# calcule e imprima\n",
        solution_py="nome = input()\nano = int(input())\nprint(f'Olá, {nome}! Você tem {2026 - ano} anos.')\n",
        cases=(C("Ana\n2000\n", "Olá, Ana! Você tem 26 anos."), C("Kael\n1995\n", "Olá, Kael! Você tem 31 anos."),
               C("Bia\n2026\n", "Olá, Bia! Você tem 0 anos."))),
    Lab("python-vogais", "python", "Contador de vogais", "python", 10,
        "Um sistema de cadastro quer validar nomes contando as vogais.",
        "Leia uma linha de texto e imprima quantas vogais (a, e, i, o, u, sem acento, maiúsculas ou minúsculas) "
        "ela tem.\n" + PY_NOTE,
        skill="python.strings", hints=("Use .lower() e percorra o texto com for.",),
        solution_py="t = input().lower()\nprint(sum(1 for c in t if c in 'aeiou'))\n",
        cases=(C("Ola Mundo\n", "4"), C("PYTHON\n", "1"), C("xyz\n", "0"), C("Aeiou AEIOU\n", "10"))),
    Lab("python-fizzbuzz", "python", "FizzBuzz até N", "python", 10,
        "Clássico de entrevistas: testa condicionais e laços.",
        "Leia N e imprima os números de 1 a N, um por linha, trocando múltiplos de 3 por Fizz, de 5 por Buzz e "
        "de 3 e 5 por FizzBuzz.\n" + PY_NOTE,
        skill="python.control", hints=("Teste primeiro o caso de 15 (múltiplo de 3 e de 5).",),
        solution_py=("n = int(input())\nfor i in range(1, n + 1):\n    if i % 15 == 0:\n        print('FizzBuzz')\n"
                     "    elif i % 3 == 0:\n        print('Fizz')\n    elif i % 5 == 0:\n        print('Buzz')\n"
                     "    else:\n        print(i)\n"),
        cases=(C("5\n", "1\n2\nFizz\n4\nBuzz"), C("15\n", "1\n2\nFizz\n4\nBuzz\nFizz\n7\n8\nFizz\nBuzz\n11\nFizz\n13\n14\nFizzBuzz"),
               C("1\n", "1"))),
    Lab("python-frequencia", "python", "Palavras mais frequentes", "python", 15,
        "Um analista quer saber quais palavras mais aparecem em comentários de clientes.",
        "Leia uma linha de texto, separe por espaços (ignore maiúsculas) e imprima as 3 palavras mais frequentes "
        "no formato palavra:quantidade, uma por linha. Em empate, a que aparece primeiro no texto vem antes.\n"
        + PY_NOTE,
        skill="python.collections", hints=("Um dicionário mantém a ordem de inserção.",),
        solution_py=("ws = input().lower().split()\nc = {}\nfor w in ws:\n    c[w] = c.get(w, 0) + 1\n"
                     "top = sorted(c.items(), key=lambda kv: -kv[1])[:3]\nfor w, n in top:\n    print(f'{w}:{n}')\n"),
        cases=(C("a b a c b a d\n", "a:3\nb:2\nc:1"), C("Bom bom BOM dia dia noite\n", "bom:3\ndia:2\nnoite:1"),
               C("um dois tres\n", "um:1\ndois:1\ntres:1"))),
    Lab("python-media-func", "python", "Função de média com validação", "python", 15,
        "Funções pequenas e testáveis evitam repetir código.",
        "Escreva uma função media(valores) e use-a: leia uma linha com números separados por espaço e imprima "
        "a média com 2 casas decimais. Se a linha estiver vazia, imprima: sem dados\n" + PY_NOTE,
        skill="python.functions", hints=("f'{x:.2f}' formata com 2 casas.",),
        solution_py=("def media(valores):\n    return sum(valores) / len(valores)\n\n"
                     "linha = input().split()\nif not linha:\n    print('sem dados')\nelse:\n"
                     "    print(f'{media([float(x) for x in linha]):.2f}')\n"),
        cases=(C("10 20 30\n", "20.00"), C("7\n", "7.00"), C("\n", "sem dados"), C("1 2\n", "1.50"))),
    Lab("algoritmos-primos", "algoritmos", "Números primos até N", "python", 15,
        "Gerar primos é um exercício clássico de eficiência.",
        "Leia N (até 10000) e imprima todos os primos de 2 a N separados por espaço. Bônus: use o crivo de "
        "Eratóstenes.\n" + PY_NOTE,
        hints=("Basta testar divisores até a raiz quadrada.",),
        solution_py=("n = int(input())\neh = [True] * (n + 1)\nps = []\nfor i in range(2, n + 1):\n    if eh[i]:\n"
                     "        ps.append(i)\n        for j in range(i * i, n + 1, i):\n            eh[j] = False\n"
                     "print(' '.join(map(str, ps)))\n"),
        cases=(C("10\n", "2 3 5 7"), C("30\n", "2 3 5 7 11 13 17 19 23 29"), C("2\n", "2"))),
    Lab("algoritmos-busca-binaria", "algoritmos", "Busca binária", "python", 15,
        "Encontrar um valor numa lista ordenada de 1 milhão de itens em ~20 passos.",
        "1ª linha: números ordenados separados por espaço. 2ª linha: o valor procurado. Imprima a posição "
        "(começando em 0) usando busca binária, ou -1 se não existir.\n" + PY_NOTE,
        hints=("Mantenha dois índices, início e fim, e olhe o meio.",),
        solution_py=("xs = list(map(int, input().split()))\nalvo = int(input())\nlo, hi = 0, len(xs) - 1\nres = -1\n"
                     "while lo <= hi:\n    m = (lo + hi) // 2\n    if xs[m] == alvo:\n        res = m\n        break\n"
                     "    if xs[m] < alvo:\n        lo = m + 1\n    else:\n        hi = m - 1\nprint(res)\n"),
        cases=(C("1 3 5 7 9 11\n7\n", "3"), C("1 3 5 7 9 11\n4\n", "-1"), C("2\n2\n", "0"))),
    Lab("estruturas-parenteses", "estruturas-de-dados", "Parênteses balanceados (pilha)", "python", 15,
        "Editores de código verificam se (), [] e {} estão fechados na ordem certa.",
        "Leia uma linha e imprima OK se todos os parênteses, colchetes e chaves estiverem balanceados, ou ERRO "
        "caso contrário. Use uma lista como pilha.\n" + PY_NOTE,
        hints=("Ao ver um fechamento, o topo da pilha precisa ser a abertura correspondente.",),
        solution_py=("t = input()\npar = {')': '(', ']': '[', '}': '{'}\np = []\nok = True\nfor c in t:\n"
                     "    if c in '([{':\n        p.append(c)\n    elif c in par:\n        if not p or p.pop() != par[c]:\n"
                     "            ok = False\n            break\nprint('OK' if ok and not p else 'ERRO')\n"),
        cases=(C("(a[b]{c})\n", "OK"), C("(]\n", "ERRO"), C("((\n", "ERRO"), C("sem nada\n", "OK"))),
    Lab("estruturas-fila", "estruturas-de-dados", "Fila de atendimento", "python", 15,
        "Uma central de suporte atende chamados na ordem de chegada (FIFO).",
        "Cada linha da entrada é um comando: 'chega NOME' coloca na fila, 'atende' remove e imprime o primeiro "
        "(ou 'vazia'), 'fim' encerra. Imprima no final 'restam N'.\n" + PY_NOTE,
        hints=("Leia com while True e input(); pare no 'fim'.",),
        solution_py=("fila = []\nwhile True:\n    cmd = input().split()\n    if cmd[0] == 'fim':\n        break\n"
                     "    if cmd[0] == 'chega':\n        fila.append(cmd[1])\n    elif cmd[0] == 'atende':\n"
                     "        print(fila.pop(0) if fila else 'vazia')\nprint(f'restam {len(fila)}')\n"),
        cases=(C("chega Ana\nchega Bia\natende\nfim\n", "Ana\nrestam 1"), C("atende\nfim\n", "vazia\nrestam 0"),
               C("chega X\nchega Y\nchega Z\natende\natende\nfim\n", "X\nY\nrestam 1"))),
    Lab("etl-csv", "etl", "Transformar um CSV de vendas", "python", 20,
        "Um pipeline recebe vendas em CSV e precisa do total por categoria, ignorando linhas inválidas.",
        "A entrada começa com o cabeçalho 'categoria,valor' e termina numa linha 'FIM'. Some os valores por "
        "categoria (linhas sem valor numérico são ignoradas) e imprima categoria=total com 2 casas, em ordem "
        "alfabética.\n" + PY_NOTE,
        hints=("Use try/except ValueError para pular linhas inválidas.",),
        solution_py=("input()\nt = {}\nwhile True:\n    ln = input()\n    if ln == 'FIM':\n        break\n"
                     "    partes = ln.split(',')\n    if len(partes) != 2:\n        continue\n    try:\n"
                     "        v = float(partes[1])\n    except ValueError:\n        continue\n"
                     "    t[partes[0]] = t.get(partes[0], 0) + v\nfor k in sorted(t):\n    print(f'{k}={t[k]:.2f}')\n"),
        cases=(C("categoria,valor\nlivros,10\njogos,20.5\nlivros,5\nFIM\n", "jogos=20.50\nlivros=15.00"),
               C("categoria,valor\nx,abc\ny,1\nquebrada\nFIM\n", "y=1.00"))),
    # ------------------------------------------------------------------ linguagens (prever a saída)
    Lab("java-saida", "java", "Prever a saída de código Java", "answer", 10,
        "Ler código com atenção evita bugs. Sem rodar, diga o que cada trecho imprime.",
        "Responda com a saída exata de cada trecho.",
        items=(A("int x = 7 / 2; System.out.println(x);", "3", "Divisão entre int descarta a parte decimal."),
               A('String s = "ab"; s += 1 + 2; System.out.println(s);', "ab3",
                 "1 + 2 é avaliado primeiro (3) e depois concatenado."),
               A('System.out.println("Java".length());', "4", "length() conta os caracteres."),
               A("int[] v = {4, 5, 6}; System.out.println(v[v.length - 1]);", "6", "O último índice é length - 1."),
               A("boolean b = 5 > 3 && 2 > 4; System.out.println(b);", "false", "&& exige as duas condições."))),
    Lab("javascript-saida", "javascript", "Prever a saída de código JavaScript", "answer", 10,
        "JavaScript tem conversões de tipo que surpreendem. Sem rodar, diga o resultado.",
        "Responda com o valor exato que console.log mostraria.",
        items=(A('console.log("5" + 3)', "53", "Com uma string, + concatena."),
               A('console.log("5" - 3)', "2", "- converte a string em número."),
               A("console.log([1, 2, 3].map(n => n * 2).join(','))", "2,4,6", "map transforma cada item."),
               A("console.log(typeof null)", "object", "Peculiaridade histórica da linguagem."),
               A("console.log(0.1 + 0.2 === 0.3)", "false", "Ponto flutuante: 0.1 + 0.2 é 0.30000000000000004."))),
    Lab("c-saida", "c-lang", "Prever a saída de código C", "answer", 10,
        "Em C você controla a memória. Sem compilar, diga o que cada trecho imprime.",
        "Responda com a saída exata de cada printf.",
        items=(A('int a = 10, b = 3; printf("%d", a % b);', "1", "% é o resto da divisão."),
               A('int v[] = {1, 2, 3}; int *p = v; printf("%d", *(p + 2));', "3", "p + 2 aponta para v[2]."),
               A('char s[] = "oi"; printf("%zu", sizeof(s));', "3", "sizeof inclui o terminador \\0."),
               A('printf("%d", 2 * 3 + 1);', "7", "Precedência: multiplicação antes da soma."))),
    Lab("cpp-saida", "cpp", "Prever a saída de código C++", "answer", 10,
        "Referências, vetores e laços em C++. Sem compilar, diga o que é impresso.",
        "Responda com o que std::cout imprime.",
        items=(A("std::vector<int> v{1, 2, 3}; v.push_back(4); std::cout << v.size();", "4",
                 "push_back adiciona ao final."),
               A("int a = 1; int& r = a; r = 5; std::cout << a;", "5", "Uma referência é outro nome para a mesma variável."),
               A('std::string s = "abc"; std::cout << s.substr(1);', "bc", "substr(1) começa no índice 1."),
               A("int t = 0; for (int i = 0; i < 4; ++i) t += i; std::cout << t;", "6", "0 + 1 + 2 + 3."))),
    Lab("csharp-saida", "csharp", "Prever a saída de código C#", "answer", 10,
        "LINQ e strings em C#. Sem rodar, diga o resultado.",
        "Responda com o que Console.WriteLine imprime.",
        items=(A("var xs = new[] {3, 1, 2}; Console.WriteLine(xs.Max());", "3", "Max() devolve o maior."),
               A("Console.WriteLine(new[] {1, 2, 3, 4}.Where(n => n % 2 == 0).Sum());", "6", "2 + 4."),
               A('Console.WriteLine($"{2 + 3}");', "5", "Interpolação avalia a expressão."),
               A('string s = null; Console.WriteLine(s ?? "vazio");', "vazio", "?? usa o valor da direita quando é null."))),
    Lab("php-saida", "php", "Prever a saída de código PHP", "answer", 10,
        "Arrays e strings em PHP. Sem rodar, diga o que é impresso.",
        "Responda com o que echo imprime.",
        items=(A('echo strlen("ola");', "3", "strlen conta bytes; aqui, 3 letras."),
               A("echo count([1, 2, 3]);", "3", "count conta os elementos."),
               A('$a = ["x" => 1, "y" => 2]; echo $a["y"];', "2", "Acesso por chave."),
               A('echo "Total: " . (2 * 5);', "Total: 10", "O ponto concatena strings."))),
    Lab("web-fundamentos", "desenvolvimento-web", "Fundamentos da web", "answer", 10,
        "Um site novo precisa estar bem estruturado e acessível.",
        "Responda com o termo exato pedido.",
        items=(A("Qual tag HTML define o título principal (nível 1) da página?", ("h1", "<h1>"),
                 "Use um único h1 por página."),
               A("Qual atributo de <img> descreve a imagem para leitores de tela?", ("alt",),
                 "O texto alternativo é essencial para acessibilidade."),
               A("Qual propriedade CSS transforma um elemento em container flexível? (escreva propriedade: valor)",
                 ("display: flex", "display:flex"), "Flexbox organiza itens em uma dimensão."),
               A("Qual código de status HTTP indica 'não encontrado'?", "404", "4xx são erros do cliente."))),
    Lab("rest-design", "apis-rest", "Projetar uma API REST", "answer", 15,
        "Você vai criar a API de uma biblioteca com o recurso /livros.",
        "Responda com o método HTTP ou o código de status adequado.",
        items=(A("Método para listar todos os livros (GET /livros)?", "GET", "GET lê sem alterar nada."),
               A("Método para criar um livro novo em /livros?", "POST", "POST cria um recurso na coleção."),
               A("Código de status de sucesso ao criar um recurso?", ("201", "201 Created"),
                 "201 indica criação; inclua o endereço no cabeçalho Location."),
               A("Método para apagar o livro 7 (/livros/7)?", "DELETE", "DELETE remove o recurso."),
               A("Código quando falta autenticação válida?", ("401", "401 Unauthorized"),
                 "401 = não autenticado; 403 = autenticado mas sem permissão."))),
    Lab("testes-conceitos", "testes-de-software", "Escrever bons testes", "answer", 10,
        "Uma função calcula desconto: 10% acima de R$ 100, senão nada.",
        "Responda às perguntas sobre como testar essa função.",
        items=(A("Qual valor de compra testa a fronteira exata da regra? (só o número)", ("100", "100.00", "100,00"),
                 "Fronteiras são onde mais aparecem erros (> ou >=?)."),
               A("Teste que verifica uma unidade isolada (função) chama-se teste…", ("unitario", "de unidade"),
                 "Testes unitários são rápidos e numerosos na base da pirâmide."),
               A("No pytest, qual palavra-chave verifica uma condição?", "assert", "assert falha o teste se for falso."),
               A("Objeto falso que substitui uma dependência externa no teste (em inglês)?", ("mock", "stub", "fake"),
                 "Dublês isolam o código de rede, banco ou relógio."))),
    # ------------------------------------------------------------------ SQL e dados
    Lab("sql-filtro", "sql", "Clientes de uma cidade", "sql", 10,
        "Banco de uma loja com as tabelas clientes(id, nome, cidade), produtos(id, nome, categoria, preco) e "
        "pedidos(id, cliente_id, produto_id, quantidade, data).",
        "Liste nome dos clientes de Recife, em ordem alfabética.",
        skill="sql.select", hints=("WHERE cidade = 'Recife' e ORDER BY nome.",), setup_sql=LOJA,
        solution_sql="SELECT nome FROM clientes WHERE cidade = 'Recife' ORDER BY nome", ordered=True),
    Lab("sql-agregacao", "sql", "Faturamento por categoria", "sql", 15,
        "Mesma loja: clientes, produtos e pedidos.",
        "Mostre categoria e o total vendido (preco × quantidade) por categoria, do maior para o menor total.",
        skill="sql.aggregate", hints=("JOIN pedidos com produtos, SUM(preco * quantidade), GROUP BY categoria.",),
        setup_sql=LOJA, ordered=True,
        solution_sql=("SELECT pr.categoria, SUM(pr.preco * p.quantidade) AS total FROM pedidos p "
                      "JOIN produtos pr ON pr.id = p.produto_id GROUP BY pr.categoria ORDER BY total DESC")),
    Lab("sql-join", "sql", "Quem comprou o quê", "sql", 15,
        "Mesma loja: clientes, produtos e pedidos.",
        "Liste nome do cliente, nome do produto e quantidade de todos os pedidos de novembro de 2026 "
        "(datas começam com '2026-11'), ordenados pela data.",
        skill="sql.joins", hints=("Dois JOINs; filtre com data LIKE '2026-11%'.",), setup_sql=LOJA, ordered=True,
        solution_sql=("SELECT c.nome, pr.nome, p.quantidade FROM pedidos p JOIN clientes c ON c.id = p.cliente_id "
                      "JOIN produtos pr ON pr.id = p.produto_id WHERE p.data LIKE '2026-11%' ORDER BY p.data")),
    Lab("sql-subconsulta", "sql", "Produtos nunca vendidos", "sql", 15,
        "Mesma loja: clientes, produtos e pedidos.",
        "Liste o nome dos produtos que não aparecem em nenhum pedido.",
        skill="sql.subqueries", hints=("NOT IN (SELECT produto_id FROM pedidos) ou LEFT JOIN … IS NULL.",),
        setup_sql=LOJA.replace("(5,'SSD 1TB','Armazenamento',420.0);",
                               "(5,'SSD 1TB','Armazenamento',420.0),(6,'Webcam','Vídeo',250.0);"),
        solution_sql="SELECT nome FROM produtos WHERE id NOT IN (SELECT produto_id FROM pedidos)"),
    Lab("sql-dml", "sql", "Reajuste de preços", "sql", 15,
        "A loja vai reajustar os periféricos em 10% e remover o produto 'Cabo HDMI' (que não terá mais pedidos).",
        "Escreva os comandos: aumente em 10% o preço da categoria 'Periféricos' e apague os pedidos e o "
        "produto 'Cabo HDMI'. O SYSTEM confere a tabela produtos depois do seu script.",
        skill="sql.dml", hints=("UPDATE … SET preco = preco * 1.1 WHERE …; DELETE em pedidos antes de produtos.",),
        setup_sql=LOJA, check_sql="SELECT id, nome, round(preco, 2) FROM produtos ORDER BY id", ordered=True,
        solution_sql=("UPDATE produtos SET preco = preco * 1.1 WHERE categoria = 'Periféricos';\n"
                      "DELETE FROM pedidos WHERE produto_id = (SELECT id FROM produtos WHERE nome = 'Cabo HDMI');\n"
                      "DELETE FROM produtos WHERE nome = 'Cabo HDMI';")),
    Lab("postgresql-ranking", "postgresql", "Ranking com função de janela", "sql", 20,
        "Funções de janela (padrão SQL, suportadas no PostgreSQL e no SQLite) calculam rankings sem subconsultas.",
        "Mostre nome do produto, categoria, preço e a posição do produto dentro da sua categoria pelo preço "
        "(1 = mais caro), usando RANK() OVER. Ordene por categoria e posição.",
        hints=("RANK() OVER (PARTITION BY categoria ORDER BY preco DESC).",), setup_sql=LOJA, ordered=True,
        solution_sql=("SELECT nome, categoria, preco, RANK() OVER (PARTITION BY categoria ORDER BY preco DESC) AS pos "
                      "FROM produtos ORDER BY categoria, pos")),
    Lab("mysql-left-join", "mysql", "Clientes sem pedidos", "sql", 15,
        "O marketing quer contatar quem se cadastrou e nunca comprou. (SQL padrão; roda igual no MySQL.)",
        "Liste o nome dos clientes sem nenhum pedido, usando LEFT JOIN.",
        hints=("LEFT JOIN pedidos … WHERE pedidos.id IS NULL.",), setup_sql=LOJA,
        solution_sql=("SELECT c.nome FROM clientes c LEFT JOIN pedidos p ON p.cliente_id = c.id "
                      "WHERE p.id IS NULL")),
    Lab("consultas-having", "consultas-sql", "Bons clientes (HAVING)", "sql", 15,
        "A loja quer premiar clientes com mais de um pedido.",
        "Liste nome e quantidade de pedidos dos clientes com 2 ou mais pedidos, do maior para o menor.",
        hints=("GROUP BY cliente e HAVING COUNT(*) >= 2.",), setup_sql=LOJA, ordered=True,
        solution_sql=("SELECT c.nome, COUNT(*) AS qtd FROM pedidos p JOIN clientes c ON c.id = p.cliente_id "
                      "GROUP BY c.id HAVING COUNT(*) >= 2 ORDER BY qtd DESC, c.nome")),
    Lab("consultas-cte", "consultas-sql", "Ticket médio com CTE", "sql", 20,
        "Ticket médio = valor médio de um pedido.",
        "Usando WITH (CTE), calcule o valor de cada pedido (preco × quantidade) e mostre, por cidade do cliente, "
        "o ticket médio arredondado para 2 casas, em ordem alfabética de cidade.",
        hints=("WITH valores AS (SELECT …) SELECT cidade, ROUND(AVG(valor), 2) …",), setup_sql=LOJA, ordered=True,
        solution_sql=("WITH v AS (SELECT p.cliente_id, pr.preco * p.quantidade AS valor FROM pedidos p "
                      "JOIN produtos pr ON pr.id = p.produto_id) SELECT c.cidade, ROUND(AVG(v.valor), 2) "
                      "FROM v JOIN clientes c ON c.id = v.cliente_id GROUP BY c.cidade ORDER BY c.cidade")),
    Lab("otimizacao-indice", "otimizacao-de-consultas", "Criar o índice certo", "sql", 15,
        "A consulta 'SELECT * FROM pedidos WHERE cliente_id = ?' ficou lenta com milhões de linhas.",
        "Crie um índice chamado idx_pedidos_cliente na coluna cliente_id da tabela pedidos. O SYSTEM confere os "
        "índices existentes depois do seu comando.",
        hints=("CREATE INDEX nome ON tabela (coluna);",), setup_sql=LOJA,
        check_sql=("SELECT il.name, ii.name FROM pragma_index_list('pedidos') il, pragma_index_info(il.name) ii "
                   "WHERE il.origin = 'c'"),
        solution_sql="CREATE INDEX idx_pedidos_cliente ON pedidos (cliente_id);"),
    Lab("modelagem-biblioteca", "modelagem-de-dados", "Modelar uma biblioteca", "sql", 20,
        "Uma biblioteca precisa registrar livros, leitores e empréstimos.",
        "Crie as tabelas livros(id, titulo), leitores(id, nome) e emprestimos(id, livro_id, leitor_id, data) "
        "com chaves estrangeiras de emprestimos para livros e leitores. O SYSTEM confere as chaves "
        "estrangeiras de emprestimos.",
        hints=("livro_id INTEGER NOT NULL REFERENCES livros(id)",), setup_sql="",
        check_sql=("SELECT \"from\", \"table\" FROM pragma_foreign_key_list('emprestimos') ORDER BY \"from\""),
        ordered=True,
        solution_sql=("CREATE TABLE livros (id INTEGER PRIMARY KEY, titulo TEXT NOT NULL);\n"
                      "CREATE TABLE leitores (id INTEGER PRIMARY KEY, nome TEXT NOT NULL);\n"
                      "CREATE TABLE emprestimos (id INTEGER PRIMARY KEY, livro_id INTEGER NOT NULL REFERENCES livros(id),\n"
                      "  leitor_id INTEGER NOT NULL REFERENCES leitores(id), data TEXT NOT NULL);")),
    Lab("normalizacao-formas", "normalizacao", "Normalizar uma planilha", "answer", 15,
        "Tabela única: pedido(numero, data, cliente_cpf, cliente_nome, cliente_telefones, produto, preco).",
        "Responda com o termo exato.",
        items=(A("cliente_telefones guarda vários telefones numa célula. Que forma normal isso viola? (ex.: 1FN)",
                 ("1FN", "1fn", "primeira forma normal"), "1FN exige valores atômicos."),
               A("cliente_nome depende de cliente_cpf, que não é a chave. Esse tipo de dependência chama-se…",
                 ("transitiva", "dependencia transitiva"), "Eliminá-la leva à 3FN."),
               A("Que forma normal elimina dependências transitivas? (ex.: 2FN)", ("3FN", "3fn", "terceira forma normal"),
                 "Na 3FN, atributos dependem só da chave."),
               A("Como se chama a coluna que liga pedido a cliente após separar as tabelas?",
                 ("chave estrangeira", "foreign key", "fk"), "A chave estrangeira referencia a chave primária."))),
    Lab("analise-mensal", "analise-de-dados", "Vendas por mês", "sql", 15,
        "A diretoria quer ver o faturamento mês a mês.",
        "Mostre o mês (AAAA-MM, use substr(data, 1, 7)), o número de pedidos e o faturamento (preco × "
        "quantidade) arredondado a 2 casas, em ordem de mês.",
        hints=("GROUP BY substr(data, 1, 7).",), setup_sql=LOJA, ordered=True,
        solution_sql=("SELECT substr(p.data, 1, 7) AS mes, COUNT(*), ROUND(SUM(pr.preco * p.quantidade), 2) "
                      "FROM pedidos p JOIN produtos pr ON pr.id = p.produto_id GROUP BY mes ORDER BY mes")),
    Lab("engenharia-pipeline", "engenharia-de-dados", "Primeiro pipeline de dados", "guided", 60,
        "Você vai montar um pipeline simples: baixar um CSV público, limpar e carregar num banco.",
        "Siga o roteiro e descreva o resultado no relatório.",
        checklist=("Escolhi um conjunto de dados público (CSV) e anotei a fonte",
                   "Escrevi um script que lê, limpa (tipos, datas, linhas inválidas) e transforma os dados",
                   "Carreguei o resultado numa tabela (SQLite ou PostgreSQL)",
                   "Rodei o script duas vezes e confirmei que não duplicou dados",
                   "Fiz uma consulta de verificação (contagem e um total)"),
        report_hint="Fonte dos dados, quantas linhas entraram, quantas foram descartadas e por quê."),
)
