; Installateur Windows. Pour la personne seule : aucun droit d'administrateur.
[Setup]
AppId={{6E2B7C1A-9C0F-4C62-9B0B-5B7E0C1D7A41}
AppName=Claudia
AppVersion={#Version}
AppPublisher=LyannEpitech
AppPublisherURL=https://github.com/LyannEpitech/claudia
DefaultDirName={localappdata}\Programs\Claudia
DisableProgramGroupPage=yes
DisableDirPage=auto
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
ChangesEnvironment=yes
SetupIconFile=claudia.ico
UninstallDisplayIcon={app}\claudia.ico
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
OutputBaseFilename=Claudia-Windows-x64

[Languages]
Name: "fr"; MessagesFile: "compiler:Languages\French.isl"
Name: "en"; MessagesFile: "compiler:Default.isl"

[CustomMessages]
fr.Commande=Ajouter la commande « claudia » au terminal
en.Commande=Add the "claudia" command to the terminal

[Tasks]
Name: "bureau"; Description: "{cm:CreateDesktopIcon}"
Name: "commande"; Description: "{cm:Commande}"

[InstallDelete]
Type: filesandordirs; Name: "{app}\app"
Type: filesandordirs; Name: "{app}\python"

[Files]
Source: "{#Source}\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion
Source: "claudia.ico"; DestDir: "{app}"

[Icons]
Name: "{autoprograms}\Claudia"; Filename: "{app}\python\pythonw.exe"; Parameters: "-Ps -m claudia ouvrir"; WorkingDir: "{app}\app"; IconFilename: "{app}\claudia.ico"
Name: "{autodesktop}\Claudia"; Filename: "{app}\python\pythonw.exe"; Parameters: "-Ps -m claudia ouvrir"; WorkingDir: "{app}\app"; IconFilename: "{app}\claudia.ico"; Tasks: bureau

[Run]
Filename: "{app}\python\pythonw.exe"; Parameters: "-Ps -m claudia ouvrir"; WorkingDir: "{app}\app"; Description: "{cm:LaunchProgram,Claudia}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
Type: filesandordirs; Name: "{app}\app"
Type: filesandordirs; Name: "{app}\python"

[Code]
procedure Arrete;
var R: Integer;
begin
  if FileExists(ExpandConstant('{app}\python\pythonw.exe')) then begin
    Exec(ExpandConstant('{app}\python\pythonw.exe'), '-Ps -m claudia arreter', ExpandConstant('{app}\app'), SW_HIDE, ewWaitUntilTerminated, R);
    { les taches de fond aussi, sinon leurs fichiers sont pris ; elles pourront reprendre }
    Exec(ExpandConstant('{app}\python\pythonw.exe'), '-Ps -m claudia arreter tout', ExpandConstant('{app}\app'), SW_HIDE, ewWaitUntilTerminated, R);
  end;
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  Arrete;
  Result := '';
end;

{ Le PATH de la personne : on ajoute notre dossier, on ne touche a rien d'autre. }
procedure Chemin(Ajoute: Boolean);
var P, D: String; I: Integer;
begin
  D := ExpandConstant('{app}\bin');
  if not RegQueryStringValue(HKCU, 'Environment', 'Path', P) then P := '';
  I := Pos(';' + Lowercase(D) + ';', ';' + Lowercase(P) + ';');
  if Ajoute and (I = 0) then begin
    if (P <> '') and (P[Length(P)] <> ';') then P := P + ';';
    RegWriteExpandStringValue(HKCU, 'Environment', 'Path', P + D);
  end;
  if (not Ajoute) and (I > 0) then begin
    Delete(P, I, Length(D) + 1);
    RegWriteExpandStringValue(HKCU, 'Environment', 'Path', P);
  end;
end;

procedure CurStepChanged(S: TSetupStep);
begin
  if (S = ssPostInstall) and WizardIsTaskSelected('commande') then Chemin(True);
end;

procedure CurUninstallStepChanged(S: TUninstallStep);
begin
  if S = usUninstall then begin Arrete; Chemin(False); end;
end;
