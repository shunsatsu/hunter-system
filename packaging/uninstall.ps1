<#
.SYNOPSIS
  Remove o programa SYSTEM do usuário atual. Seus DADOS NÃO são apagados.

.DESCRIPTION
  Apaga só a pasta do programa (que precisa ter o install.json criado pelo install.ps1) e o
  atalho do Menu Iniciar. Banco, backups, anexos, configurações, logs (pasta de dados) e chaves
  no Gerenciador de Credenciais continuam onde estão.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File .\uninstall.ps1
#>
[CmdletBinding()]
param(
    [string]$InstallDir = (Join-Path $env:LOCALAPPDATA 'Programs\SYSTEM'),
    [switch]$NoShortcuts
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

$InstallDir = Get-FullPath $InstallDir
$DataDir = if ($env:HUNTER_SYSTEM_HOME) { Get-FullPath $env:HUNTER_SYSTEM_HOME } else { Get-FullPath (Join-Path $env:LOCALAPPDATA 'HunterSystem') }

if (-not (Test-Path $InstallDir)) {
    Write-Host "Nada a remover: $InstallDir não existe."
    exit 0
}
if (-not ((Test-Path (Join-Path $InstallDir 'install.json')) -and (Test-Path (Join-Path $InstallDir 'SYSTEM.exe')))) {
    throw "Recusado: '$InstallDir' não parece uma instalação do SYSTEM (faltam install.json/SYSTEM.exe)."
}
if ((Test-Inside $InstallDir $DataDir) -or (Test-Inside $DataDir $InstallDir)) {
    throw "Recusado: '$InstallDir' se sobrepõe à pasta de dados '$DataDir'."
}
$running = Get-Process -Name 'SYSTEM' -ErrorAction SilentlyContinue | Where-Object { $_.Path -and (Test-Inside $_.Path $InstallDir) }
if ($running) {
    throw 'O SYSTEM está aberto. Feche o aplicativo e rode a desinstalação de novo.'
}

if (-not $NoShortcuts) {
    $lnk = Join-Path ([Environment]::GetFolderPath('Programs')) 'SYSTEM.lnk'
    if (Test-Path $lnk) {
        $target = (New-Object -ComObject WScript.Shell).CreateShortcut($lnk).TargetPath
        if ($target -and (Test-Inside $target $InstallDir)) { Remove-Item -Force $lnk }
    }
}
Remove-Item -Recurse -Force $InstallDir
Write-Host "Programa removido de $InstallDir."
Write-Host "Seus dados continuam em $DataDir. Para apagá-los de vez, remova essa pasta manualmente."
