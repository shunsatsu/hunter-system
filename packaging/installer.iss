; Instalador do SYSTEM (Inno Setup 6). Compilado pelo packaging\build.ps1 quando o ISCC.exe existe:
;   ISCC.exe /DAppVersion=0.1.0 /DSourceDir=<projeto>\dist\SYSTEM /O<saida> packaging\installer.iss
;
; Regras (ADR-0009, Fase 8):
; - instalação por usuário, sem administrador ({localappdata}\Programs\SYSTEM);
; - atualizar = instalar por cima com o mesmo AppId; o Inno substitui só os arquivos do programa;
; - a pasta de DADOS (%LOCALAPPDATA%\HunterSystem) nunca é criada, alterada nem apagada aqui —
;   nem na instalação, nem na atualização, nem na desinstalação.

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif
#ifndef SourceDir
  #define SourceDir "..\dist\SYSTEM"
#endif

[Setup]
AppId={{3D14BA5D-8D77-48AF-A505-885DC2A55BBB}
AppName=SYSTEM - Hunter Development Platform
AppVersion={#AppVersion}
AppVerName=SYSTEM {#AppVersion}
DefaultDirName={localappdata}\Programs\SYSTEM
DefaultGroupName=SYSTEM
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputBaseFilename=SYSTEM-{#AppVersion}-setup
SetupIconFile=system.ico
; Avisa o Explorer ao terminar: atalhos e barra de tarefas recarregam o ícone (sem isso o Windows
; pode continuar mostrando o ícone antigo do cache depois de uma atualização).
ChangesAssociations=yes
UninstallDisplayIcon={app}\SYSTEM.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "ptbr"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
Name: "desktopicon"; Description: "Criar atalho na Área de Trabalho"; Flags: unchecked

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{userprograms}\SYSTEM"; Filename: "{app}\SYSTEM.exe"; AppUserModelID: "HunterSystem.SYSTEM"
Name: "{userdesktop}\SYSTEM"; Filename: "{app}\SYSTEM.exe"; Tasks: desktopicon; AppUserModelID: "HunterSystem.SYSTEM"

[Run]
Filename: "{app}\SYSTEM.exe"; Description: "Abrir o SYSTEM"; Flags: nowait postinstall skipifsilent

[Code]
function DataDir(): String;
begin
  Result := AddBackslash(ExpandConstant('{localappdata}')) + 'HunterSystem';
end;

function Inside(Child, Parent: String): Boolean;
begin
  Result := Pos(Uppercase(AddBackslash(Parent)), Uppercase(AddBackslash(Child))) = 1;
end;

function NextButtonClick(CurPageID: Integer): Boolean;
begin
  Result := True;
  if (CurPageID = wpSelectDir) and (Inside(WizardDirValue, DataDir()) or Inside(DataDir(), WizardDirValue)) then
  begin
    MsgBox('Escolha outra pasta: o programa não pode ficar dentro da pasta de dados (' + DataDir() + ').',
      mbError, MB_OK);
    Result := False;
  end;
end;

{ Vale também para instalação silenciosa (/DIR=...), que não passa pela página de pasta. }
function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  Result := '';
  if Inside(ExpandConstant('{app}'), DataDir()) or Inside(DataDir(), ExpandConstant('{app}')) then
    Result := 'Recusado: o programa não pode ficar dentro da pasta de dados (' + DataDir() + ').';
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usPostUninstall then
    MsgBox('O programa foi removido. Seus dados continuam em ' + DataDir() +
      '. Para apagá-los de vez, remova essa pasta manualmente.', mbInformation, MB_OK);
end;
