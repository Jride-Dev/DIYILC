; Test-only old-version instrumentation. Append one managed record to the genuine
; beta.1 installation's Inno uninstall log, without shipping or changing its payload.
[Setup]
AppId={{584E2E42-532A-4508-924E-DF5700A695C8}
AppName=DIYILC Beta
AppVersion=0.9.0-beta.1
DefaultDirName={autopf}\DIYILC Beta
UsePreviousAppDir=yes
PrivilegesRequired=admin
ArchitecturesAllowed=x64os
ArchitecturesInstallIn64BitMode=x64os
UninstallLogMode=append
OutputDir=.
OutputBaseFilename=ManagedCanary
[Files]
Source: "managed-canary.txt"; DestDir: "{app}"; DestName: "obsolete-managed-canary.txt"
