<#
.SYNOPSIS
  Instala ou atualiza o SYSTEM para o usuário atual (sem administrador).

.DESCRIPTION
  - Copia a pasta do programa para %LOCALAPPDATA%\Programs\SYSTEM (ou -InstallDir).
  - Atualização segura: copia primeiro para uma pasta temporária ao lado, roda o autoteste do
    executável novo e só então troca a pasta antiga pela nova. Se algo falhar, a instalação
    anterior continua intacta.
  - NUNCA toca na pasta de dados (%LOCALAPPDATA%\HunterSystem ou HUNTER_SYSTEM_HOME): banco,
    backups, anexos, configurações e logs ficam onde estão. O próprio app atualiza o banco ao
    abrir, com backup automático antes de qualquer migração.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File .\install.ps1
#>
[CmdletBinding()]
param(
    [string]$Source = '',   # padrão: a pasta SYSTEM ao lado deste script
    [string]$InstallDir = (Join-Path $env:LOCALAPPDATA 'Programs\SYSTEM'),
    [switch]$NoShortcuts,
    [switch]$SkipSelfTest
)
$ErrorActionPreference = 'Stop'

function Get-FullPath([string]$Path) {
    return [System.IO.Path]::GetFullPath($Path).TrimEnd('\')
}

function Test-Inside([string]$Child, [string]$Parent) {
    $c = (Get-FullPath $Child) + '\'
    $p = (Get-FullPath $Parent) + '\'
    return $c.StartsWith($p, [System.StringComparison]::OrdinalIgnoreCase)
}

# No Windows PowerShell 5.1 o $PSScriptRoot fica vazio nos valores padrão do param(): resolve aqui.
if (-not $Source) { $Source = Join-Path $PSScriptRoot 'SYSTEM' }
$Source = Get-FullPath $Source
$InstallDir = Get-FullPath $InstallDir
$DataDir = if ($env:HUNTER_SYSTEM_HOME) { Get-FullPath $env:HUNTER_SYSTEM_HOME } else { Get-FullPath (Join-Path $env:LOCALAPPDATA 'HunterSystem') }

if (-not (Test-Path (Join-Path $Source 'SYSTEM.exe'))) {
    throw "Pasta do programa inválida: '$Source' não contém SYSTEM.exe."
}
if ((Test-Inside $InstallDir $DataDir) -or (Test-Inside $DataDir $InstallDir)) {
    throw "Recusado: a pasta de instalação '$InstallDir' não pode ficar dentro da pasta de dados '$DataDir' (nem conter ela)."
}
if (Test-Inside $InstallDir $Source) {
    throw "Recusado: a pasta de instalação não pode ficar dentro da pasta de origem."
}
$running = Get-Process -Name 'SYSTEM' -ErrorAction SilentlyContinue | Where-Object { $_.Path -and (Test-Inside $_.Path $InstallDir) }
if ($running) {
    throw 'O SYSTEM está aberto. Feche o aplicativo e rode a instalação de novo.'
}

$staging = "$InstallDir.new"
$previous = "$InstallDir.old"
$parent = Split-Path $InstallDir -Parent
New-Item -ItemType Directory -Force -Path $parent | Out-Null
if (Test-Path $staging) { Remove-Item -Recurse -Force $staging }   # sobra de uma tentativa anterior
Write-Host "Copiando o programa para uma pasta temporária..."
Copy-Item -Recurse -Path $Source -Destination $staging

if (-not $SkipSelfTest) {
    $report = Join-Path ([System.IO.Path]::GetTempPath()) ("system-install-selftest-{0}.json" -f [guid]::NewGuid())
    Write-Host "Rodando o autoteste do executável novo (pasta temporária, sem tocar nos seus dados)..."
    $proc = Start-Process -FilePath (Join-Path $staging 'SYSTEM.exe') -ArgumentList @('--self-test', "`"$report`"") -Wait -PassThru
    $ok = $false
    if (Test-Path $report) {
        $ok = ((Get-Content -Raw -Encoding UTF8 $report | ConvertFrom-Json).ok -eq $true)
        Remove-Item -Force $report
    }
    if ($proc.ExitCode -ne 0 -or -not $ok) {
        Remove-Item -Recurse -Force $staging
        throw "O autoteste do executável novo falhou (código $($proc.ExitCode)). Nada foi alterado."
    }
}

$version = (Get-Item (Join-Path $staging 'SYSTEM.exe')).VersionInfo.ProductVersion
$marker = [ordered]@{ app = 'SYSTEM'; version = $version; installed_at = (Get-Date).ToString('o'); data_dir = $DataDir }
$marker | ConvertTo-Json | Set-Content -Encoding UTF8 -Path (Join-Path $staging 'install.json')

if (Test-Path $previous) {
    if (-not (Test-Path (Join-Path $previous 'install.json'))) {
        Remove-Item -Recurse -Force $staging
        throw "Recusado: '$previous' existe e não é uma instalação anterior do SYSTEM. Mova-a e tente de novo."
    }
    Remove-Item -Recurse -Force $previous   # sobra de uma atualização interrompida
}
$updated = Test-Path $InstallDir
if ($updated) {
    if (-not (Test-Path (Join-Path $InstallDir 'install.json'))) {
        Remove-Item -Recurse -Force $staging
        throw "Recusado: '$InstallDir' já existe e não é uma instalação do SYSTEM (sem install.json)."
    }
    Rename-Item -Path $InstallDir -NewName (Split-Path $previous -Leaf)
}
try {
    Rename-Item -Path $staging -NewName (Split-Path $InstallDir -Leaf)
} catch {
    if ($updated) { Rename-Item -Path $previous -NewName (Split-Path $InstallDir -Leaf) }   # volta a versão anterior
    throw
}
if (Test-Path $previous) { Remove-Item -Recurse -Force $previous }

if (-not $NoShortcuts) {
    $shell = New-Object -ComObject WScript.Shell
    $programs = [Environment]::GetFolderPath('Programs')
    $link = $shell.CreateShortcut((Join-Path $programs 'SYSTEM.lnk'))
    $link.TargetPath = Join-Path $InstallDir 'SYSTEM.exe'
    $link.WorkingDirectory = $InstallDir
    $link.Description = 'SYSTEM - Hunter Development Platform'
    $link.Save()
    Write-Host "Atalho criado no Menu Iniciar."
}

if ($updated) { Write-Host "SYSTEM atualizado para a versão $version em $InstallDir." }
else { Write-Host "SYSTEM $version instalado em $InstallDir." }
Write-Host "Seus dados ficam em $DataDir (não foram tocados)."
