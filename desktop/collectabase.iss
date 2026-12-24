; Inno Setup 6 script for the Collectabase Windows package.
; Build with: desktop\build.ps1 -BuildInstaller
; The setup asks for the install mode:
;   Standard  -> Program Files, data in %LOCALAPPDATA%\Collectabase
;   Portable  -> chosen folder, data inside <folder>\data

#define MyAppName "Collectabase"
#define MyAppVersion "1.1.1"
#define MyAppPublisher "Collerico"
#define MyAppURL "https://github.com/Collerico/collectabase"
#define MyAppExeName "Collectabase.exe"

[Setup]
AppId={{8F3A9E52-4C1D-4A7E-9B6E-2F15D8C0A731}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}/issues
AppUpdatesURL={#MyAppURL}/releases
DefaultDirName={autopf}\Collectabase
DefaultGroupName=Collectabase
DisableProgramGroupPage=yes
PrivilegesRequired=admin
OutputDir=..\dist
OutputBaseFilename=CollectabaseSetup-{#MyAppVersion}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64compatible
UninstallDisplayIcon={app}\{#MyAppExeName}
UninstallDisplayName={#MyAppName}

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "italian"; MessagesFile: "compiler:Languages\Italian.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "..\dist\Collectabase\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent

[Code]
var
  ModePage: TInputOptionWizardPage;
  PortableMode: Boolean;

procedure InitializeWizard;
begin
  ModePage := CreateInputOptionPage(wpWelcome,
    'Modalità di installazione', 'Scegli come installare Collectabase',
    'Standard: Program Files, dati in %LOCALAPPDATA%\Collectabase.' + #13#10 +
    'Portatile: cartella scelta, tutti i dati dentro quella cartella.',
    False, False);
  ModePage.Add('Installazione standard (Program Files)');
  ModePage.Add('Portatile (cartella scelta, dati inclusi)');
  ModePage.Values[0] := True;
  PortableMode := False;
end;

function NextButtonClick(CurPageID: Integer): Boolean;
begin
  Result := True;
  if CurPageID = ModePage.ID then
  begin
    PortableMode := ModePage.Values[1];
    if PortableMode then
      WizardForm.DirEdit.Text := ExpandConstant('{userdocs}\Collectabase')
    else
      WizardForm.DirEdit.Text := ExpandConstant('{autopf}\Collectabase');
  end;
  if (CurPageID = wpSelectDir) and PortableMode then
  begin
    if Pos('onedrive', Lowercase(WizardForm.DirEdit.Text)) > 0 then
    begin
      if MsgBox('La cartella scelta sembra sincronizzata con OneDrive.' + #13#10 +
                'SQLite può corrompersi con la sincronizzazione cloud. Continuare?',
                mbConfirmation, MB_YESNO) = IDNO then
        Result := False;
    end;
  end;
end;

function DataDirectory(): String;
begin
  if PortableMode then
    Result := ExpandConstant('{app}\data')
  else
    Result := ExpandConstant('{localappdata}\Collectabase');
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  Mode: String;
  Target: String;
  Json: String;
begin
  if CurStep = ssPostInstall then
  begin
    if PortableMode then Mode := 'portable' else Mode := 'standard';
    Target := StringChangeEx(DataDirectory(), '\', '/', True);
    Json := '{"mode":"' + Mode + '","data_dir":"' + Target + '"}';
    ForceDirectories(DataDirectory());
    SaveStringToFile(ExpandConstant('{app}\collectabase.paths.json'), Json, False);
  end;
end;

function InstalledDataDirectory(): String;
var
  Content: String;
  Start: Integer;
  Rest: String;
begin
  Result := '';
  if not FileExists(ExpandConstant('{app}\collectabase.paths.json')) then
    Exit;
  if not LoadStringFromFile(ExpandConstant('{app}\collectabase.paths.json'), Content) then
    Exit;
  Start := Pos('"data_dir":"', Content);
  if Start = 0 then
    Exit;
  Rest := Copy(Content, Start + 12, Length(Content));
  Start := Pos('"', Rest);
  if Start = 0 then
    Exit;
  Result := Copy(Rest, 1, Start - 1);
end;

procedure CurUninstallStepChanged(CurStep: TUninstallStep);
var
  DataDir: String;
begin
  if CurStep = usPostUninstall then
  begin
    DataDir := InstalledDataDirectory();
    if DataDir = '' then
      Exit;
    if MsgBox('Rimuovere anche i dati di Collectabase?' + #13#10 +
              DataDir + #13#10#13#10 +
              'Scegli No per conservare la collezione, le immagini e i backup.',
              mbConfirmation, MB_YESNO) = IDYES then
      DelTree(DataDir, True, True, True);
    DeleteFile(ExpandConstant('{app}\collectabase.paths.json'));
  end;
end;
