# Test-only obsolete managed file

managed-canary.iss is not a client installer. It appends one obsolete managed-file record to the genuine beta.1 installation's Inno uninstall log inside a disposable Windows Sandbox. The current payload does not contain that file. A separate unmanaged file, AppData settings and an external project must survive the beta.2 upgrade and uninstall.

Compile this tiny fixture with the installed Inno Setup compiler into a build-owned directory, then pass its EXE to scripts/test_beta2_upgrade_native.ps1 with the real beta.1 and candidate beta.2 installers. Never distribute or run the fixture against a user's installation. The native acceptance driver creates its own Sandbox, refuses existing Sandbox sessions, maps only installer input and a fresh build-owned output directory, and stops its owned environment afterward.

The application payload itself must be built through scripts/build_windows.ps1. Packaging-only reuse requires unchanged application/test/bundled-documentation inputs, a passing full regression record, fresh application smoke and complete payload hashes before and after compilation. Promotion still requires matching actual upgrade acceptance.
