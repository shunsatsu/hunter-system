# ADR-0009 — Testes, empacotamento e versionamento

- **Status:** Aceita (2026-12-03) · Itens D13, D14

## Contexto
O app deve ser distribuído para Windows 11 sem exigir Python, e nenhuma fase é considerada concluída sem testes executados.

## Decisão

### Testes
- **pytest** para unitários (domínio), integração (serviços + SQLite real em pasta temporária) e persistência (migrações, backup/restauração, triggers).
- **pytest-qt** para fumaça e fluxos críticos da interface.
- Testes nunca usam a pasta real: `HUNTER_SYSTEM_HOME` aponta para `tmp_path`.
- Resultado só é reportado como aprovado com a saída real do pytest.

### Empacotamento
- **PyInstaller `onedir` `--windowed`** (validado: ~104 MB, roda com Python fora do `PATH`).
- `.spec` versionado com ícone e metadados de versão.
- Teste em máquina limpa via **Windows Sandbox** (pendente: recurso não habilitado nesta máquina).
- Instalador: **Inno Setup** (proposto), decidido na Fase 8 após testes; instalação por usuário, nunca apaga a pasta de dados.
- Alternativa considerada: `onefile` — um único `.exe`, porém extrai para pasta temporária a cada execução (inicialização mais lenta, mais falsos positivos de antivírus).

### Versionamento
- Git, branch `main`, commits por etapa validada; histórico nunca reescrito.
- GitHub em repositório **privado**. Dados do usuário, `.venv`, `build/` e `dist/` ficam fora do Git (`.gitignore`).
- Dependências fixadas em `requirements-dev.lock.txt` (até a Fase 1 criar o `pyproject.toml`).

## Notas de implementação (Fase 8, 2026-12-04)
- Pacote PyInstaller onedir sem console, sem UPX, com ícone e metadados de versão (`packaging/SYSTEM.spec`); ~106 MB.
- Inno Setup continua sendo o instalador previsto (`packaging/installer.iss`, por usuário), mas **não está instalado** nesta máquina; até lá a distribuição usa o zip com `install.ps1`/`uninstall.ps1`, que seguem as mesmas regras (por usuário, troca atômica com autoteste, nunca tocam na pasta de dados).
- Autoteste `SYSTEM.exe --self-test` substitui, por ora, o teste em máquina limpa automatizado. Windows Sandbox segue desabilitado: teste em máquina limpa **pendente**. Detalhes em [distribution.md](../distribution.md).
