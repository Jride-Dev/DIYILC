# Windows CI and SignPath application

See [release management](RELEASE_MANAGEMENT.md) for mandatory publication checks and reporting.

Build system: **GitHub Actions**, GitHub-hosted `windows-2025`, Python 3.14 x64.
Workflow: [.github/workflows/windows-release.yml](../.github/workflows/windows-release.yml).

The workflow runs on relevant pull requests/main pushes and can be dispatched manually.
It maps the runner's single checkout to F:\DIYILC using SUBST; it does not create an
additional source checkout or change the developer machine's permanent distribution.
All application builds still pass through scripts/build_windows.ps1: full pytest,
candidate staging, packaged smoke, required asset validation, activation smoke and rollback.
Dependencies are installed from public PyPI and the resolved versions are recorded.
Inno Setup 7.1.1 and the beta.2 and beta.4 installers have pinned download URLs and SHA256 checks.
The initial hosted run exposed a VTK initialization crash without modern OpenGL.
The disposable runner therefore installs hash-verified Mesa 26.3.1 software OpenGL;
it is a test-machine driver, not a bundled runtime dependency. Payload checks reject
Mesa driver DLLs. Rendering acceptance here is software-rendered, not GPU certification.
The runner desktop is set to 1920x1080 at Qt scale 1 so native mouse-event targets
are visible; a screen-size assertion fails early if that environment is unavailable.

The CI-only driver builds a non-promoted installer candidate, then runs the existing
administrator acceptance harness on the disposable runner. Fresh install, reinstall,
beta.2 and beta.4 upgrades, same-version repair, downgrade rejection, uninstall, project associations, shortcuts,
installed application smoke and project/settings preservation must pass. It builds the
optional portable ZIP from the same payload, extracts it, compares every file hash and
smoke-tests the extracted executable. The artifact upload occurs only after both pass.
Both formats, checksums, instructions, source/run metadata and validation reports are
retained together for 14 days. Failures retain diagnostic evidence separately.

These are unsigned CI candidates, not automatically published GitHub releases.
The installer is primary; users need only one format. ZIP extraction instructions are
included in the artifact. CI does not replace local installations or existing public assets.
Elevated hosted-runner acceptance is not a new standard-user or clean Windows 11 certification.

## SignPath

Use the public repository and a **successful Windows workflow run** as application evidence.
Select GitHub Actions as the build system once that run has passed. A workflow file alone
does not prove successful builds, and this pipeline does not imply SignPath approval.

After approval, configure the SignPath GitHub App/trusted build system, project, artifact
configurations and signing policies with the owner. SignPath verifies GitHub-origin artifacts
and requires GitHub-hosted jobs for OSS signing. See the official
[GitHub integration](https://docs.signpath.io/trusted-build-systems/github).
No SignPath API token, signing certificate, invented organization/project ID or active
signing action is added before those are supplied and authorized. Signing must cover the
application executable inside the ZIP as well as the installer; final signed artifacts
must receive fresh hashes and acceptance testing before publication.
