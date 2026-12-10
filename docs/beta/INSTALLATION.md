# Installation

The beta channel uses one per-machine installation under Program Files\DIYILC Beta, a stable installation identity and administrator consent during setup. Running the installed application does not require administrator privileges. Windows 11 x64 is the beta target; Windows 10 acceptance is not established.

Obtain the setup EXE and SHA256SUMS.txt from your tester coordinator. Compare the actual SHA256 before running. This beta is unsigned unless its release metadata explicitly records a valid trusted Authenticode signature. Windows may show an unknown-publisher or SmartScreen warning. No SmartScreen approval is claimed. If your organization blocks the file, contact its administrator; do not disable protections.

Run setup, approve Windows administrator consent, choose the installation directory and optionally request a desktop shortcut. Use Start > DIYILC Beta > DIYILC afterward. Python, FreeCAD, Blender, VTK, PySide6 and OCR tools are included where needed or are development-only tools; none require separate installation for normal use.

Only .diyilc is registered. Existing choices are retained; use Windows Open with / Default Apps if another application already owns that extension. PDF, SVG, images and KiCad documents stay in File > Import workflows.

To update, close DIYILC and resolve unsaved work, then run the newer setup EXE. Setup reuses the installed beta directory, runs the previous registered uninstaller to remove its recorded program files, and installs the new version. This removes obsolete managed files instead of leaving a second application copy. Settings, projects and external libraries are preserved; no broad folder deletion is used. If the previous uninstall fails, setup stops. A newer installed release blocks an older installer. No project is migrated or relocated automatically.
