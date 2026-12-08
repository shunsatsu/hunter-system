# Distribuição (Fase 8)

## Resumo

| Item | Como |
|---|---|
| Pacote | PyInstaller **onedir**, sem console (`packaging/SYSTEM.spec`) → `dist\SYSTEM\SYSTEM.exe` (~106 MB) |
| Ícone e versão | Um único desenho, `packaging/logo.py` (logo "J4", v0.7.1), gera tudo via `packaging/make_icon.py`: `system.ico` (instalador, .exe, janela e barra de tarefas no Windows), `system.icns` (macOS) e `system.png` (Linux). AppUserModelID `HunterSystem.SYSTEM` no processo e nos atalhos, para a barra de tarefas mostrar o logo. Metadados de versão do Windows gerados do `__version__` |
| Release | `packaging/build.ps1` → `dist\release\SYSTEM-<versão>-win64.zip` + `.sha256` |
| Instalação | `install.ps1` (por usuário, sem administrador) — ou o instalador Inno Setup, quando compilado |
| Desinstalação | `uninstall.ps1` (ou "Aplicativos instalados", no caso do Inno Setup) |
| Dados | `%LOCALAPPDATA%\HunterSystem` — **nunca** tocados por instalar, atualizar ou desinstalar |

## Gerar o pacote (decisão D1)

```powershell
powershell -ExecutionPolicy Bypass -File .\packaging\build.ps1
```

1. roda a suíte de testes (`-SkipTests` pula);
2. gera `dist\SYSTEM` com o PyInstaller (sem UPX: menos falsos positivos de antivírus; sem pytest/tkinter no pacote);
3. roda o **autoteste** do executável gerado;
4. monta o zip com `SYSTEM\`, `install.ps1`, `uninstall.ps1` e `LEIA-ME.txt` e grava o SHA-256;
5. se encontrar o `ISCC.exe` (Inno Setup 6), compila também `SYSTEM-<versão>-setup.exe`.

## Autoteste (decisão D2)

`SYSTEM.exe --self-test <relatorio.json>` confere, **numa pasta temporária própria** (criada e
apagada; nunca a pasta de dados nem `HUNTER_SYSTEM_HOME`): Qt carrega (plataforma offscreen),
banco criado e migrado até a última versão, verificação de integridade (Fase 7) sem erro, janela
principal montada (19 páginas) e recursos presentes. O resultado vai para o JSON (o executável
não tem console). Usado pelo `build.ps1` e pelo `install.ps1` antes de trocar a versão instalada.

## Instalar e atualizar (decisões D3–D4)

`install.ps1` (veja também `packaging/LEIA-ME.txt`):

- destino padrão `%LOCALAPPDATA%\Programs\SYSTEM`, atalho no Menu Iniciar (`-NoShortcuts` desliga);
- **recusa** pasta de instalação dentro da pasta de dados (ou que a contenha), dentro da pasta de origem, pasta existente que não seja uma instalação do SYSTEM (sem `install.json`) e instalação com o app aberto;
- **atualização atômica:** copia para `SYSTEM.new`, roda o autoteste do executável novo, renomeia a versão antiga para `SYSTEM.old`, coloca a nova no lugar e só então apaga a antiga. Falhou o autoteste ou a troca → a versão anterior fica intacta (e é recolocada se a troca já tinha começado);
- grava `install.json` (versão, data, pasta de dados) — o desinstalador só apaga pastas com esse marcador.

O banco é atualizado pelo **próprio app** ao abrir a versão nova (migrações com backup
`pre-migration` antes, Fase 1). Uma versão antiga do app recusa abrir um banco mais novo sem
alterá-lo.

**Inno Setup** (`packaging/installer.iss`): mesmas regras — por usuário (`PrivilegesRequired=lowest`),
mesma pasta padrão, bloqueia pasta dentro da pasta de dados (na tela de pasta e também em
instalação silenciosa, via `PrepareToInstall`), fecha o app antes de atualizar,
**não tem** `[UninstallDelete]` (a desinstalação remove só os arquivos que instalou) e avisa
onde os dados continuam. Saída: `dist\release\SYSTEM-<versão>-setup.exe`.

## Desinstalar (decisão D5)

`uninstall.ps1` remove a pasta do programa (só se tiver `install.json` e `SYSTEM.exe`) e o atalho
(só se apontar para essa pasta). Banco, backups, anexos, configurações, logs e chaves no
Gerenciador de Credenciais **ficam**. Para apagar tudo, remova `%LOCALAPPDATA%\HunterSystem`
manualmente (depois de copiar um backup para fora, se quiser guardar).

## Executar os scripts

O Windows bloqueia scripts por padrão. Rode com `-ExecutionPolicy Bypass` (vale só para aquele
comando) — o SYSTEM **não** altera a política de execução do sistema. Os scripts têm BOM UTF-8
para o Windows PowerShell 5.1 ler os acentos corretamente.

## O que foi verificado (2026-12-04)

- ✅ `build.ps1` gerou o pacote e o zip; autoteste do executável **empacotado** passou (`frozen=true`, banco v6, integridade ok, 0,3 s).
- ✅ Zip extraído → `install.ps1` (padrão, sem `-Source`) instalou numa pasta temporária, rodou o autoteste, `uninstall.ps1` removeu; pasta de dados de teste nunca criada/alterada.
- ✅ Instalar, atualizar por cima (sem sobras `.new/.old`, arquivos antigos removidos) e desinstalar mantendo um banco "do usuário" intacto; recusas (pasta de dados, pasta estranha, origem sem `SYSTEM.exe`, desinstalar pasta sem marcador) — `tests/packaging/test_distribution.py`.
- ✅ `SYSTEM.exe` real abriu a janela ("SYSTEM — Hunter Development Platform", respondendo), criou e migrou o banco e fez o backup automático, com `HUNTER_SYSTEM_HOME` temporário.
- ⚠️ **Não verificado:** máquina limpa. O Windows Sandbox não está habilitado nesta máquina, então o pacote só rodou num Windows que já tem Python. O PyInstaller embute o Python e as DLLs do Qt, e o executável não depende do `PATH`, mas a confirmação real é rodar o zip num Windows 11 sem Python (Sandbox ou outro PC).
- ✅ Instalador Inno Setup 6.7.3 compilado (`SYSTEM-0.1.0-setup.exe`). Instalação silenciosa numa pasta temporária: atalho no Menu Iniciar e entrada em "Aplicativos instalados" criados, autoteste do programa instalado ok (`frozen=true`, banco v6); desinstalação removeu pasta, atalho e entrada. A pasta de dados não foi criada nem tocada. `/DIR=` dentro da pasta de dados é recusado (código 1) sem criar nada.
- ⚠️ Fechar o app por `WM_CLOSE` com o diálogo do Despertar aberto não encerrou em 3 s no teste automatizado; o fechamento normal pela janela não foi testado à mão.
- ⚠️ O executável não é assinado digitalmente: o SmartScreen pode avisar na primeira execução (instruções no `LEIA-ME.txt`).

## Como testar numa máquina limpa (quando possível)

1. Habilite o Windows Sandbox (Recursos do Windows → "Área Restrita do Windows"; exige reinício).
2. Copie o zip para o Sandbox, extraia e rode `install.ps1`.
3. Abra pelo Menu Iniciar, conclua o Despertar, crie um backup, feche e abra de novo.

## Linux (v0.7.1)

| Item | Como |
|---|---|
| Build | `bash packaging/linux/build_linux.sh` no Linux ou no Ubuntu do WSL (mesmo `SYSTEM.spec`, PyInstaller 6.22.3) → `dist/release/SYSTEM-<versão>-linux-x86_64.tar.gz` + `.sha256` |
| Instalar | `./install.sh` (sem sudo): programa em `~/.local/opt/SYSTEM`, atalho `hunter-system.desktop` no menu com o logo; autoteste antes de trocar a versão |
| Desinstalar | `./uninstall.sh` — remove programa e atalho, nunca os dados |
| Dados | `~/.local/share/HunterSystem` (ou `$XDG_DATA_HOME`, ou `HUNTER_SYSTEM_HOME`) |
| Ícone na barra | `app.setDesktopFileName("hunter-system")` + `StartupWMClass=hunter-system` |
| Verificado | Ubuntu 26.04 (WSL2/WSLg): 456 testes passam, autoteste do executável OK, instalação OK, app abre com a pasta de dados padrão |
