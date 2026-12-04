"""Catálogo inicial (decisão P7): as 9 áreas do plano e suas disciplinas.

Este arquivo só é lido pela migração 0002. Depois disso o catálogo vive no banco,
e disciplinas próprias são criadas pela interface.
"""

from __future__ import annotations

import re
import unicodedata

AREAS: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    ("infra", "Infraestrutura e administração de sistemas", (
        "Linux", "Windows", "Windows Server", "Active Directory", "Redes de computadores", "TCP/IP",
        "DNS", "DHCP", "Virtualização", "Administração de servidores", "Monitoramento", "Troubleshooting",
    )),
    ("cloud", "Cloud Computing", (
        "Microsoft Azure", "Amazon Web Services", "Google Cloud", "IaaS, PaaS e SaaS", "IAM",
        "Redes em nuvem", "Armazenamento em nuvem", "Computação em nuvem", "Serviços gerenciados",
    )),
    ("dev", "Desenvolvimento de software", (
        "Python", "Java", "JavaScript", "C", "C++", "C#", "PHP", "Desenvolvimento web", "APIs REST",
        "Algoritmos", "Estruturas de dados", "Testes de software",
    )),
    ("data", "Banco de dados e engenharia de dados", (
        "SQL", "PostgreSQL", "MySQL", "Modelagem de dados", "Normalização", "Consultas SQL",
        "Otimização de consultas", "ETL", "Engenharia de dados", "Análise de dados",
    )),
    ("security", "Cibersegurança", (
        "Fundamentos de segurança", "Segurança de redes", "Segurança de sistemas", "Controle de acesso",
        "Criptografia", "Análise de vulnerabilidades", "Segurança defensiva", "Boas práticas de segurança",
    )),
    ("devops", "DevOps e automação", (
        "Git", "GitHub", "Docker", "CI/CD", "Terraform", "PowerShell", "Shell Script",
        "Automação de infraestrutura",
    )),
    ("ai", "Inteligência Artificial", (
        "Fundamentos de IA", "Machine Learning", "LLMs", "Engenharia de prompts", "Integração com APIs de IA",
        "Execução de modelos locais", "Aplicações com IA",
    )),
    ("architecture", "Arquitetura de software", (
        "Arquitetura em camadas", "Monólitos", "Microsserviços", "Sistemas distribuídos", "Design Patterns",
        "SOLID", "Escalabilidade", "Manutenção de software",
    )),
    ("professional", "Competências profissionais", (
        "Inglês técnico", "Documentação", "Comunicação", "Resolução de problemas", "Pensamento crítico",
        "Gestão de projetos", "Trabalho em equipe",
    )),
)

_SPECIAL = {"C++": "cpp", "C#": "csharp", "C": "c-lang"}


def slugify(name: str) -> str:
    if name in _SPECIAL:
        return _SPECIAL[name]
    ascii_name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", ascii_name.lower()).strip("-")
