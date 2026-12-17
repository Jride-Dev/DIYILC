# Publishing a Windows beta

A **development build** is a local build or unreviewed CI output. A **release candidate** is a specific Windows workflow artifact under review. A **published beta** has a public GitHub prerelease with both downloads and checksums verified from outside the authenticated session. Only that last stage qualifies for the website.

## Build and validate

- [ ] Assign a fresh VERSION in src/diyilc/__init__.py. It drives package metadata through PEP440_VERSION, the window title, About, runtime and Setup. Reserve a new number whenever binaries change.
- [ ] Review the exact source, including workflow and installer changes. Run Windows release validation on GitHub. It uses scripts/build_windows.ps1 on a clean runner with staging, asset checks, smoke tests and rollback. Never promote an untrusted PR artifact. For a PR use the actual merge SHA embedded in validation.json. Fetch that commit before continuing.
- [ ] Require green regressions with no skips, library hashes, offline OCR, import, both layouts, both modes, assembly, output network inspection and save/reopen. Require successful fresh install, reinstall, real upgrade, data preservation, downgrade protection, uninstall and full portable extraction and launch.
- [ ] Write docs/releases/vVERSION.md with the full source SHA, run URL, test count, filenames, installation and portable paths, target OS, signing status and limitations. Review the hashes. Run the command below without the final two arguments for a read-only rehearsal.

## Explicit promotion

On Windows with authenticated GitHub CLI, Git, PowerShell and Python 3.11+ in the project environment, substitute the approved run, full commit and tag. Only run with --publish after explicit release authorization.

```powershell
.\.venv\Scripts\python.exe tools/release_beta.py RUN_ID FULL_SHA --publish vVERSION
```

- [ ] Stop on any error. The command verifies the Actions digest, reports, both version resources, runtime contents, hashes and notes before creating a draft. It checks uploaded assets before publication. Existing tags and releases are protected. Inspect interrupted drafts manually. Never replace published bytes.
- [ ] After publication the command checks the tag and downloads all three files without credentials, comparing lengths and SHA-256 before writing README.md and website/data/release.json. For a failed public download retry with --verify-public in place of --publish vVERSION while the artifact is available. For incorrect binaries withdraw the recommendation and issue a new version.
- [ ] Review and commit the generated downloads and notes to the public documentation branch on main. Check the Pages workflow and verify both live links, displayed hashes and extraction path. Do not announce the beta until these checks pass. Preserve previous releases for rollback.

## Future update client

Use the verified release manifest as the interface for version, channel, platform, commit, sizes and hashes. Query public GitHub Releases for the selected channel. Compare numeric version fields including the beta counter and exclude drafts, incompatible platforms and downgrades. Display notes and the selected installation method before downloading.

Stage downloads in a fresh user-owned folder. Enforce repository and filename allowlists, size limits, safe archive paths and SHA-256. A checksum from the same host cannot authenticate a compromised release. Require a trusted signature or independently authenticated manifest and explicit approval before launching anything. Keep the application closed during activation. Use Setup for installed copies and a separate versioned folder for portable copies. Retain the last working version and data backups until startup and project checks pass. Never replace the running executable. No automatic updater is enabled.
