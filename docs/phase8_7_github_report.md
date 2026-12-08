# Phase 8.7 GitHub infrastructure report

## Repository audit and source synchronization

Public repository: https://github.com/Jride-Dev/DIYILC. Default branch main. Existing documentation PR [#1](https://github.com/Jride-Dev/DIYILC/pull/1) is merged at ca45b3d387858ccbb57ff3dd31cdaa1cf73a6af8; its CONTRIBUTING, beta testing, release notes and roadmap were reused. The starting public tree contains six documentation/license files, no application source, no releases/tags and no open issues. Wiki/Issues are enabled; private vulnerability reporting is disabled.

The local checkout initially had no remote. Local and public roots are unrelated. Local development history contains 2,540 tracked files and roughly 3.9 GB of documentation, largely generated release-validation archives. No historical blob exceeds 100 MiB. A four-pattern credential scan of current text inputs found no matches; this is not proof that arbitrary secret formats do not exist. No local development history is sent as part of the public snapshot.

Source is now published in [draft PR #3](https://github.com/Jride-Dev/DIYILC/pull/3). The first additive snapshot eaea73a548b3a13ce4ae3cb4253def0ed2c169c9 is parented to public main, using a temporary index inside the existing F:\DIYILC Git database. Both original histories and the working application remain intact. scripts/prepare_public_source.py verifies all 412 frozen source/test/example/CAD inputs against d267a2ffdaab2e51961ec8522cd2e4feadb98572 by canonical Git blob identity, respecting existing line-ending rules. The first snapshot contains 569 files / 225,937,763 working-tree bytes. Later documentation/provenance additions are additive commits on that public branch. Generated archives, environments, builds, distribution binaries, user projects and diagnostics are excluded rather than deleted. The build inventory records per-file SHA256; docs/developers/source-provenance.json records frozen Git blobs.

## README, documentation and branding

README documents actual beta features and limitations, honest release status, installation, real schematic/2D/3D/catalog/visual-import captures, contribution links and optional support. Task guides are indexed in docs/README.md. Existing shipped beta guides remain unchanged. Controls were checked against desktop.py/visual_ui.py and actual captures. The exact approved logo is 1260 × 640 pixels and 437,346 bytes. Runtime/installer icons remain unchanged. Social preview is prepared for GitHub settings upload.

## Wiki

28 maintained Markdown files include Home, 26 topic navigation pages and _Sidebar, with working local navigation. Authoritative instructions remain in repository task guides. scripts/publish_wiki.ps1 publishes the separate Wiki repository from a specified published source commit without removing existing pages. Initially its endpoint returned Repository not found. The in-app browser was signed out; a separate existing Opera session is signed in and exposes Create the first page. A minimal Home page linking immutable audited documentation is filled in there. The final Save page action awaits the computer-use skill's required action-time confirmation. Until that action and subsequent Git push are verified, the native Wiki is **prepared, not published**.

## Community templates and contributing

Three issue forms cover bugs, feature requests and documentation. Bug categories include crashes, electrical correctness, wiring, geometry, recognition, installation and documentation; they request version, Windows, GPU, reproduction, expected/actual results and optional reviewed evidence. Privacy warnings precede uploads. The PR template requests compatibility, tests, screenshots and limitations, with independent electrical evidence, actual Qt interaction and geometry sources. CONTRIBUTING and developer setup cover dependencies, layout, branch/PR workflow, versions, test/build commands and evidence. CODE_OF_CONDUCT, SECURITY, CHANGELOG and the reused roadmap are included. No private security contact is invented.

## Sponsorship

The owner supplied https://ko-fi.com/jride and Ko-fi widget identity H0B5214FJ9. FUNDING.yml uses ko_fi: jride and documentation uses a normal hosted link without JavaScript, matching GitHub's documented funding format. The browsing service could not independently retrieve the page; recipient/payment processing has not been tested. The URL is owner-supplied rather than invented. PayPal and Stripe production URLs remain missing/inactive. Donations are optional/external without charity/tax/feature/support guarantees. The Sponsor button and issue forms become active on the default branch after PR #3 is merged; their presence in an unmerged branch is not claimed as live default-branch configuration.

## Release and installer

**Published and verified:** [v0.9.0-beta.1 prerelease](https://github.com/Jride-Dev/DIYILC/releases/tag/v0.9.0-beta.1), tag eaea73a548b3a13ce4ae3cb4253def0ed2c169c9. It identifies audited application source rather than README-only history. Three assets are confirmed: installer, SHA256SUMS.txt and release notes. The downloaded installer is 164,907,379 bytes and matches SHA256 B87690B2B43E55C15F1773863EC1EE5F65CD706E2EC822CB001727CC39AB5945. GitHub's asset digest agrees. An unauthenticated public installer HEAD returned HTTP 200 with matching Content-Length. docs/developers/publication-verification.json records metadata. README, installation and reused beta guides now link to this verified release. The default-branch README updates await PR #3 merge. No runtime rebuild or separate distribution was created.

## Preservation and cleanup

Application behavior, electrical model, schema, 46 accepted GLBs, original CAD, user project/PDF files and frozen runtime/installer are preserved. The requested administrator-run cleanup script and exact hashed manifest are provided separately. Preview and -Delete -WhatIf passed; the assistant did not execute deletion. It targets only the four previously audited build artifact paths totaling 704,209,369 bytes when present.

## Validation and remaining work

Fresh regression: **604 passed in 292.79 seconds**, including actual Qt mouse/key exercises. PYTHONPATH=F:\DIYILC\src ensures child recognition workers use working source, as in scripts/build_windows.ps1. An earlier run without that setting mixed current pytest imports with an older installed worker package, produced four failures and was stopped; it is not reported as a passing run. No application code was changed to resolve this environment issue.

Maintained Markdown links/images/navigation pass; issue-form and funding YAML parse successfully; Wiki publisher PowerShell syntax and cleanup preview/-WhatIf pass. Canonical application inputs, 46 GLBs, 46 CAD sources, installer/runtime and the untracked user project are unchanged. User project SHA256 remains F579E670B81C5A27FE9119FC818747071B1303E25A85C8ACE57A5CB51C4B0236.

Remaining: source PR #3 review/merge (main and its Sponsor button/forms still await merge), native Wiki initialization confirmation and verified synchronization, optional repository social-preview upload of the prepared approved image, and owner PayPal/Stripe URLs. Source, installer and documentation publication are real; the native Wiki and default-branch community configuration are not falsely claimed complete.
