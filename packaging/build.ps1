<#
.SYNOPSIS
  Gera o pacote de distribuição do SYSTEM (Fase 8).

.DESCRIPTION
  1. (opcional) roda a suíte de testes;
  2. gera dist\SYSTEM com o PyInstaller (onedir, sem console);
  3. roda o autoteste do executável gerado (pasta temporária; não toca nos dados reais);
  4. monta dist\release\SYSTEM-<versão>-win64.zip com o programa, install.ps1, uninstall.ps1 e
     LEIA-ME.txt, e grava o SHA-256 ao lado;
  5. se o Inno Setup (ISCC.exe) estiver instalado, compila também o instalador .exe.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File .\packaging\build.ps1 -SkipTests
#>
[CmdletBinding()]
param([switch]$SkipTests)
$ErrorActionPreference = 'Stop'

$Root = Split-Path $PSScriptRoot -Parent
$Python = Join-Path $Root '.venv\Scripts\python.exe'
$PyInstaller = Join-Path $Root '.venv\Scripts\pyinstaller.exe'
if (-not (Test-Path $Python)) { throw "Ambiente virtual não encontrado em $Python." }

$version = (& $Python -c "import hunter_system; print(hunter_system.__version__)").Trim()
Write-Host "SYSTEM $version"

if (-not $SkipTests) {
    Write-Host 'Rodando os testes...'
    & $Python -m pytest -q
    if ($LASTEXITCODE -ne 0) { throw 'Testes falharam; pacote não gerado.' }
}

Write-Host 'Gerando o pacote com o PyInstaller...'
& $PyInstaller (Join-Path $PSScriptRoot 'SYSTEM.spec') --noconfirm --distpath (Join-Path $Root 'dist') --workpath (Join-Path $Root 'build\pyinstaller')
if ($LASTEXITCODE -ne 0) { throw 'PyInstaller falhou.' }
$App = Join-Path $Root 'dist\SYSTEM'

Write-Host 'Autoteste do executável gerado...'
$report = Join-Path $Root 'build\selftest.json'
if (Test-Path $report) { Remove-Item -Force $report }
$proc = Start-Process -FilePath (Join-Path $App 'SYSTEM.exe') -ArgumentList @('--self-test', "`"$report`"") -Wait -PassThru
$result = Get-Content -Raw -Encoding UTF8 $report | ConvertFrom-Json
if ($proc.ExitCode -ne 0 -or -not $result.ok) { throw "Autoteste falhou: $($result.error)" }
Write-Host "Autoteste OK (frozen=$($result.frozen), banco v$($result.steps.database.schema_version), $($result.seconds) s)."

$Release = Join-Path $Root 'dist\release'
$Stage = Join-Path $Release "SYSTEM-$version"
if (Test-Path $Stage) { Remove-Item -Recurse -Force $Stage }
New-Item -ItemType Directory -Force -Path $Stage | Out-Null
Copy-Item -Recurse $App (Join-Path $Stage 'SYSTEM')
Copy-Item (Join-Path $PSScriptRoot 'install.ps1'), (Join-Path $PSScriptRoot 'uninstall.ps1'), (Join-Path $PSScriptRoot 'LEIA-ME.txt') $Stage
$zip = Join-Path $Release "SYSTEM-$version-win64.zip"
if (Test-Path $zip) { Remove-Item -Force $zip }
Compress-Archive -Path (Join-Path $Stage '*') -DestinationPath $zip
$hash = (Get-FileHash -Algorithm SHA256 $zip).Hash.ToLower()
"$hash  $(Split-Path $zip -Leaf)" | Set-Content -Encoding ASCII "$zip.sha256"
Remove-Item -Recurse -Force $Stage
Write-Host "Pacote: $zip"
Write-Host "SHA-256: $hash"

$iscc = @(
    (Join-Path ${env:ProgramFiles(x86)} 'Inno Setup 6\ISCC.exe'),
    (Join-Path $env:ProgramFiles 'Inno Setup 6\ISCC.exe'),
    (Join-Path $env:LOCALAPPDATA 'Programs\Inno Setup 6\ISCC.exe')
) | Where-Object { Test-Path $_ } | Select-Object -First 1
if ($iscc) {
    Write-Host 'Compilando o instalador (Inno Setup)...'
    & $iscc "/DAppVersion=$version" "/DSourceDir=$App" "/O$Release" (Join-Path $PSScriptRoot 'installer.iss')
    if ($LASTEXITCODE -ne 0) { throw 'Inno Setup falhou.' }
} else {
    Write-Host 'Inno Setup não encontrado: instalador .exe não gerado (use o zip com install.ps1).'
}
