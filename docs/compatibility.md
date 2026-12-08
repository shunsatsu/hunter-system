# Compatibilidade da stack — resultados validados

Data da validação: 2026-12-03 · Máquina: Windows 11 Pro 10.0.26200 (x64), AMD Radeon RX 9060 XT 16 GB.

## Versões validadas

| Componente | Versão | Origem |
|---|---|---|
| Python | 3.14.5 (`tags/v3.14.5:5607950`, 64 bits) | Python install manager (`%LOCALAPPDATA%\Python\pythoncore-3.14-64`) |
| SQLite (embutido no Python) | 3.50.4 (FTS5, JSON, THREADSAFE=1) | stdlib `sqlite3` |
| PySide6-Essentials / shiboken6 | 6.12.1 (Qt runtime 6.12.1, wheel `cp310-abi3-win_amd64`) | PyPI |
| PyInstaller | 6.22.3 (+ hooks-contrib 2026.10) | PyPI |
| pytest / pytest-qt | 9.2.0 / 4.5.0 | PyPI |

Lista completa e fixada: [`requirements-dev.lock.txt`](../requirements-dev.lock.txt).

## O que foi testado (protótipo `spikes/compat/`)

| Verificação | A partir do código-fonte | Executável PyInstaller (`onedir`, `--windowed`) |
|---|---|---|
| Janela Qt com QSS, brilho (`QGraphicsDropShadowEffect`) e `QPropertyAnimation` | ✅ | ✅ |
| Plugin de plataforma Qt (`windows`) carregado | ✅ | ✅ |
| `sqlite3.connect(autocommit=True)` + `BEGIN IMMEDIATE`/`COMMIT`/`ROLLBACK` | ✅ | ✅ |
| `journal_mode=WAL`, `foreign_keys=ON`, `busy_timeout`, `synchronous=NORMAL` | ✅ | ✅ |
| `UNIQUE(op_id)` bloqueia recompensa duplicada | ✅ | ✅ |
| Chave estrangeira recusa registro órfão | ✅ | ✅ |
| Trigger append-only bloqueia `UPDATE` no ledger | ✅ | ✅ |
| `Connection.backup()` + `integrity_check` + `user_version` preservado | ✅ | ✅ |
| Banco executado em thread de trabalho, resultado entregue à UI por sinal | ✅ | ✅ |
| pytest + pytest-qt (2 testes) | ✅ 2 passed | — |

O executável foi rodado com `PATH` sem nenhuma pasta de Python e sem `PYTHONHOME`/`PYTHONPATH`/`VIRTUAL_ENV`. Tamanho do `onedir`: ~104 MB, 210 arquivos.
Plugins Qt incluídos: generic, iconengines, imageformats, networkinformation, platforms, styles, tls.

## Linux (Ubuntu 26.04 no WSL2) — 2026-12-07

Teste extra, fora do alvo oficial (o SYSTEM é feito para Windows): clone limpo do
GitHub, Python 3.14.4 do Ubuntu, PySide6 6.12.1, janela aberta pelo WSLg.

- Revelou um travamento real: o GC do Python destruía objetos do Qt na thread do
  banco → falha de segmentação. Corrigido com `ui/gc_guard.py` (ver `architecture.md`).
- O app só inicia no Linux com `HUNTER_SYSTEM_HOME` definida: o caminho padrão usa
  `%LOCALAPPDATA%`, que não existe lá. Pelo mesmo motivo `test_tests_never_point_at_real_data`
  falha no Linux, e 4 testes de instalação são pulados (só Windows).

## O que AINDA NÃO foi validado

- **Máquina limpa sem Python instalado.** O teste acima esconde o Python do `PATH`, mas o Python continua instalado no disco. O Windows Sandbox **não está habilitado** nesta máquina (`WindowsSandbox.exe` ausente). Habilitá-lo exige alterar um recurso do Windows (ação sua, com reinício). Pendência para a Fase 8 ou antes, se você quiser.
- Instalador (Inno Setup) — Fase 8.
- Telas com DPI alto / múltiplos monitores.
- Antivírus: executáveis PyInstaller às vezes geram falso positivo; não observado aqui.

## Como reproduzir

Na pasta `spikes\compat` (a partir da raiz do repositório):

```powershell
..\..\.venv\Scripts\python.exe -m pytest -v -p no:cacheprovider
..\..\.venv\Scripts\python.exe compat_probe.py --auto-quit --report reports\source-run.json
..\..\.venv\Scripts\pyinstaller.exe --noconfirm --clean --onedir --windowed --name compat_probe compat_probe.py
```
