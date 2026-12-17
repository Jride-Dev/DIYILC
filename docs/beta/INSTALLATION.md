# Installation and updates

Choose **one** Windows format from the [official downloads](https://jride-dev.github.io/DIYILC/#download). Check the matching SHA-256 with `Get-FileHash -Algorithm SHA256` and the downloaded filename. Both packages include their own runtime. A source archive requires a development environment.

## Portable ZIP and migration

1. Save projects in a separate user folder, back them up and close DIYILC. Download the complete portable ZIP. Keep the existing installation if you want to try portable first.
2. Choose **Extract All** and use a fresh versioned folder. For beta.4 use `%LOCALAPPDATA%\Programs\DIYILC-Portable-0.9.0-beta.4`. Future releases give their own folder names in the release notes. Never extract into Program Files or overlay an earlier runtime.
3. Run `%LOCALAPPDATA%\Programs\DIYILC-Portable-0.9.0-beta.4\DIYILC\DIYILC.exe`. Leave `_internal` alongside it. Check **Help → About DIYILC** and open a copy of an existing project via **File → Open**. Keep backups of earlier files because older builds may reject assembly progress.
4. Portable leaves the installed beta and Explorer file associations unchanged. An existing shortcut or double-click may still open the installed beta. Point your portable shortcut to the new executable after testing.
5. Settings in `%APPDATA%\DIYILC` and logs under `%LOCALAPPDATA%\DIYILC\logs` stay outside the distribution. Copies share these profile paths. For rollback, close DIYILC, relaunch the previous copy and use your saved project backup. No automatic updater runs.

## Installer

The beta channel uses one per-machine installation under Program Files\DIYILC Beta, a stable installation identity and administrator consent during setup. Running the installed application does not require administrator privileges. Windows 11 x64 is the beta target; Windows 10 acceptance is not established.

Obtain the setup EXE and SHA256SUMS.txt from your tester coordinator. Compare the actual SHA256 before running. This beta is unsigned unless its release metadata explicitly records a valid trusted Authenticode signature. Windows may show an unknown-publisher or SmartScreen warning. No SmartScreen approval is claimed. If your organization blocks the file, contact its administrator; do not disable protections.

Run setup, approve Windows administrator consent, choose the installation directory and optionally request a desktop shortcut. Use Start > DIYILC Beta > DIYILC afterward. Python, FreeCAD, Blender, VTK, PySide6 and OCR tools are included where needed or are development-only tools; none require separate installation for normal use.

Only .diyilc is registered. Existing choices are retained; use Windows Open with / Default Apps if another application already owns that extension. PDF, SVG, images and KiCad documents stay in File > Import workflows.

To update, close DIYILC and resolve unsaved work, then run the newer setup EXE. Setup reuses the installed beta directory, runs the previous registered uninstaller to remove its recorded program files, and installs the new version. This removes obsolete managed files instead of leaving a second application copy. Settings, projects and external libraries are preserved; no broad folder deletion is used. If the previous uninstall fails, setup stops. A newer installed release blocks an older installer. No project is migrated or relocated automatically.
