# Documentation, source and release publication

[Documentation](../README.md) · [Licensing](licensing.md)

## Audited starting state

PR [#1](https://github.com/Jride-Dev/DIYILC/pull/1) is merged. Public main contains README, GPL-3.0 LICENSE, CONTRIBUTING and three beta guides. No application source, tags or releases were published at the Phase 8.7 audit. Private vulnerability reporting is disabled; Issues and Wiki features are enabled.

The existing local checkout had no remote configured. Its root commit and public main have no common ancestor. Local HEAD 02e98e9 retains the frozen application source commit d267a2ffdaab2e51961ec8522cd2e4feadb98572. Do not reset this checkout or force-push it over public history.

The tracked local tree includes roughly 3.9 GB of documentation, dominated by generated validation projects. These and local diagnostics need not be in a public source snapshot. Preserve them locally. Never include user PDFs/projects, caches, environments, signing keys, build/dist trees or installer executables in source history.

## Safe source synchronization

Prepare an audited source snapshot as an additive commit whose parent is public main, in the existing Git object database. Retain original local branches unchanged. Include application source, accepted GLBs, original CAD, tests, licensed fixtures, scripts, examples, current docs and notices. Exclude generated validation archives and private local files. Record original source commit and file hashes to establish provenance. This adds public history; it does not rewrite either history or create another source checkout.

Review a dedicated source PR before merging. Verify package data and test imports against the snapshot. Do not tag a README-only commit as the application. A release tag must identify the audited published source and explicitly identify the original frozen build commit. A snapshot commit has different ancestry even when source bytes match.

## Repeatable documentation checks

Run `.venv\Scripts\python.exe scripts/validate_public_docs.py`. Inspect real screenshots and branding; do not generate fake application images. Keep docs task guides authoritative. Wiki sources under docs/wiki-source link to these guides rather than maintaining competing manuals.

## Native Wiki

GitHub Wikis use a separate repository. At audit, `git ls-remote https://github.com/Jride-Dev/DIYILC.wiki.git` returned Repository not found although the feature is enabled: it is not initialized or cannot be accessed with the current credentials. If the owner must initialize it, open the repository Wiki, create Home and save it once. Then use scripts/publish_wiki.ps1 with the exact published source ref. A docs/wiki-source directory alone is not a published Wiki.

## Release

Use v0.9.0-beta.1 as a GitHub prerelease only after source provenance is established. Attach the unchanged installer, SHA256SUMS.txt and release notes; never the entire runtime. Verify the local installer hash, then download the uploaded asset to build and compare SHA256. Confirm asset metadata and prerelease visibility through GitHub. Add a direct README download link only after verification.

The frozen installer is 164,907,379 bytes, SHA256 B87690B2B43E55C15F1773863EC1EE5F65CD706E2EC822CB001727CC39AB5945. It remains unsigned. Do not rebuild it for documentation changes. All future Windows builds still use scripts/build_windows.ps1.

## Funding and branding

The owner supplied https://ko-fi.com/jride. FUNDING.yml uses its Ko-fi identifier without JavaScript. PayPal and Stripe remain pending live owner URLs. Verify provider/recipient before activation. Upload the approved docs/assets/branding/DIYILC_Logo_1260x640.png through GitHub Settings > General > Social preview; this does not change runtime icons.
