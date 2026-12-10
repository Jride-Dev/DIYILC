; Build only through scripts/build_beta_installer.ps1. Values come from VERSION.
#ifndef AppVersion
  #error AppVersion, NumericVersion, ReleaseOrder, PayloadDir, OutputDir and IconFile are required
#endif
#define AppIdentity "{584E2E42-532A-4508-924E-DF5700A695C8}"
[Setup]
AppId={{584E2E42-532A-4508-924E-DF5700A695C8}
AppName=DIYILC Beta
AppVersion={#AppVersion}
AppPublisher=Jride-Dev
AppPublisherURL=https://github.com/Jride-Dev/DIYILC
VersionInfoVersion={#NumericVersion}
VersionInfoProductVersion={#NumericVersion}
VersionInfoProductTextVersion={#AppVersion}
DefaultDirName={autopf}\DIYILC Beta
DefaultGroupName=DIYILC Beta
PrivilegesRequired=admin
ArchitecturesAllowed=x64os
ArchitecturesInstallIn64BitMode=x64os
MinVersion=10.0.22000
OutputDir={#OutputDir}
OutputBaseFilename=DIYILC-Setup-{#AppVersion}-x64
SetupIconFile={#IconFile}
UninstallDisplayIcon={app}\DIYILC.exe
UninstallDisplayName=DIYILC Beta {#AppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ChangesAssociations=yes
CloseApplications=yes
RestartApplications=no
AppMutex=DIYILC.Beta.Application
UsePreviousAppDir=yes
DisableProgramGroupPage=yes
SetupLogging=yes
InfoBeforeFile={#BetaDocs}\INSTALLATION.md

[Tasks]
Name: desktopicon; Description: "Create a desktop shortcut"; GroupDescription: "Shortcuts:"; Flags: unchecked

[Files]
Source: "{#PayloadDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#BetaDocs}\*"; DestDir: "{app}\docs\beta"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#InstallMetadata}"; DestDir: "{app}"; DestName: "installation.json"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\DIYILC Beta\DIYILC"; Filename: "{app}\DIYILC.exe"; WorkingDir: "{app}"; AppUserModelID: "DIYILC.Beta"
Name: "{autoprograms}\DIYILC Beta\Quick Start"; Filename: "{app}\docs\beta\QUICK_START.md"
Name: "{autodesktop}\DIYILC Beta"; Filename: "{app}\DIYILC.exe"; WorkingDir: "{app}"; Tasks: desktopicon; AppUserModelID: "DIYILC.Beta"

[Registry]
Root: HKLM; Subkey: "Software\DIYILC\Beta"; ValueType: dword; ValueName: "ReleaseOrder"; ValueData: "{#ReleaseOrder}"; Flags: uninsdeletevalue uninsdeletekeyifempty
Root: HKLM; Subkey: "Software\Classes\DIYILC.Beta.Project"; ValueType: string; ValueData: "DIYILC project"; Flags: uninsdeletekey
Root: HKLM; Subkey: "Software\Classes\DIYILC.Beta.Project\DefaultIcon"; ValueType: string; ValueData: """{app}\DIYILC.exe"",0"
Root: HKLM; Subkey: "Software\Classes\DIYILC.Beta.Project\shell\open\command"; ValueType: string; ValueData: """{app}\DIYILC.exe"" ""%1"""
Root: HKLM; Subkey: "Software\Classes\.diyilc\OpenWithProgids"; ValueType: string; ValueName: "DIYILC.Beta.Project"; ValueData: ""; Flags: uninsdeletevalue uninsdeletekeyifempty
Root: HKLM; Subkey: "Software\DIYILC\Beta\Capabilities"; ValueType: string; ValueName: "ApplicationName"; ValueData: "DIYILC Beta"; Flags: uninsdeletekey
Root: HKLM; Subkey: "Software\DIYILC\Beta\Capabilities\FileAssociations"; ValueType: string; ValueName: ".diyilc"; ValueData: "DIYILC.Beta.Project"
Root: HKLM; Subkey: "Software\RegisteredApplications"; ValueType: string; ValueName: "DIYILC Beta"; ValueData: "Software\DIYILC\Beta\Capabilities"; Flags: uninsdeletevalue

[Run]
Filename: "{app}\DIYILC.exe"; Description: "Launch DIYILC Beta"; Flags: nowait postinstall skipifsilent runasoriginaluser

[Code]
var PreviousInstallationRemoved: Boolean;

function InitializeSetup(): Boolean;
var InstalledOrder: Cardinal;
begin
  Result := True;
  if RegQueryDWordValue(HKLM64, 'Software\DIYILC\Beta', 'ReleaseOrder', InstalledOrder) then
    if InstalledOrder > {#ReleaseOrder} then begin
      SuppressibleMsgBox('A newer DIYILC Beta is installed. Downgrades are blocked to protect project compatibility. Uninstall explicitly before choosing an older release; user projects are preserved.', mbError, MB_OK, IDOK);
      Result := False;
    end;
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var Uninstaller, PreviousDirectory, UninstallerName: String; ExitCode, I: Integer;
  ValidName: Boolean;
begin
  Result := '';
  if PreviousInstallationRemoved then exit;
  if RegQueryStringValue(HKLM64,
    'Software\Microsoft\Windows\CurrentVersion\Uninstall\{584E2E42-532A-4508-924E-DF5700A695C8}_is1',
    'UninstallString', Uninstaller) then begin
    if not RegQueryStringValue(HKLM64,
      'Software\Microsoft\Windows\CurrentVersion\Uninstall\{584E2E42-532A-4508-924E-DF5700A695C8}_is1',
      'InstallLocation', PreviousDirectory) then begin
      Result := 'The existing DIYILC installation location could not be verified. Repair or uninstall that installation before updating.';
      exit;
    end;
    Uninstaller := RemoveQuotes(Uninstaller);
    UninstallerName := ExtractFileName(Uninstaller);
    ValidName := (Length(UninstallerName) = 12) and
      (CompareText(Copy(UninstallerName, 1, 5), 'unins') = 0) and
      (CompareText(Copy(UninstallerName, 9, 4), '.exe') = 0);
    for I := 6 to 8 do
      if (Copy(UninstallerName, I, 1) < '0') or
         (Copy(UninstallerName, I, 1) > '9') then ValidName := False;
    if CompareText(ExpandFileName(Uninstaller),
      ExpandFileName(AddBackslash(PreviousDirectory) + UninstallerName)) <> 0 then
      ValidName := False;
    if not ValidName then begin
      Result := 'The existing DIYILC uninstaller could not be verified. The installation was left untouched.';
      exit;
    end;
    Log('Removing previous installer-managed program files before installing this update.');
    if not Exec(Uninstaller, '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART',
      PreviousDirectory, SW_HIDE, ewWaitUntilTerminated, ExitCode) then begin
      Result := 'Could not run the previous DIYILC uninstaller. Close DIYILC and retry.';
      exit;
    end;
    if ExitCode <> 0 then begin
      Result := 'The previous DIYILC uninstall did not complete. Setup stopped before installing the update.';
      exit;
    end;
    PreviousInstallationRemoved := True;
  end;
end;

procedure CurStepChanged(CurStep: TSetupStep);
var Existing: String;
begin
  if CurStep = ssPostInstall then begin
    if not RegQueryStringValue(HKLM64, 'Software\Classes\.diyilc', '', Existing) or (Existing = '') then begin
      RegWriteStringValue(HKLM64, 'Software\Classes\.diyilc', '', 'DIYILC.Beta.Project');
    end;
  end;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var Existing: String;
begin
  if CurUninstallStep = usUninstall then begin
    if RegQueryStringValue(HKLM64, 'Software\Classes\.diyilc', '', Existing) and (Existing = 'DIYILC.Beta.Project') then
      RegDeleteValue(HKLM64, 'Software\Classes\.diyilc', '');
  end;
end;
// No broad uninstall deletion: Inno removes only its recorded managed files.
// AppData, Documents, external models/libraries and projects are never removed.
