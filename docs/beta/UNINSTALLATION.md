# Uninstallation and user data

Close DIYILC and save unsaved work. Remove DIYILC Beta through Windows Installed Apps. The uninstaller removes installer-managed binaries, bundled dependencies, shortcuts and DIYILC-specific associations. It does not recursively remove AppData, Documents or external folders.

User projects, exports, user libraries, user 3D models, settings and logs are preserved. No optional user-data wipe is implemented. If you later wish to remove data yourself, inspect the exact APPDATA\DIYILC and LOCALAPPDATA\DIYILC paths and your chosen project locations first.

Reinstallation uses the same beta channel identity and can reopen preserved projects. A separate portable development distribution remains in the developer checkout; uninstalling the installed beta does not remove it. Do not store your own files inside Program Files or the portable runtime directory.
