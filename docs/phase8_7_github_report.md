# Phase 8.7 GitHub infrastructure report

## Repository audit and source synchronization

Public repository: https://github.com/Jride-Dev/DIYILC. Default branch main. Existing documentation PR [#1](https://github.com/Jride-Dev/DIYILC/pull/1) is merged at ca45b3d387858ccbb57ff3dd31cdaa1cf73a6af8; its CONTRIBUTING, beta testing, release notes and roadmap were reused. The starting public tree contains six documentation/license files, no application source, no releases/tags and no open issues. Wiki/Issues are enabled; private vulnerability reporting is disabled.

The local checkout initially had no remote. Local and public roots are unrelated. Local development history contains 2,540 tracked files and roughly 3.9 GB of documentation, largely generated release-validation archives. No historical blob exceeds 100 MiB. A four-pattern credential scan of current text inputs found no matches; this is not proof that arbitrary secret formats do not exist. No local development history is sent as part of the public snapshot.

Source is now published in [draft PR #3](https://github.com/Jride-Dev/DIYILC/pull/3). The first additive snapshot eaea73a548b3a13ce4ae3cb4253def0ed2c169c9 is parented to public main, using a temporary index inside the existing F:\DIYILC Git database. Both original histories and the working application remain intact. scripts/prepare_public_source.py verifies all 412 frozen source/test/example/CAD inputs against d267a2ffdaab2e51961ec8522cd2e4feadb98572 by canonical Git blob identity, respecting existing line-ending rules. The first snapshot contains 569 files / 225,937,763 working-tree bytes. Later documentation/provenance additions are additive commits on that public branch. Generated archives, environments, builds, distribution binaries, user projects and diagnostics are excluded rather than deleted. The build inventory records per-file SHA256; docs/developers/source-provenance.json records frozen Git blobs.

## README, documentation and branding

README documents actual beta features and limitations, honest release status, installation, real schematic/2D/3D/catalog/visual-import captures, contribution links and optional support. Task guides are indexed in docs/README.md. Existing shipped beta guides remain unchanged. Controls were checked against desktop.py/visual_ui.py and actual captures. The exact approved logo is 1260 × 640 pixels and 437,346 bytes. Runtime/installer icons remain unchanged. Social preview is prepared for GitHub settings upload.

## Wiki

**Published:** [native DIYILC Wiki](https://github.com/Jride-Dev/DIYILC/wiki). With the owner's explicit final-action confirmation, the first Home page was saved through the signed-in Opera session. scripts/publish_wiki.ps1 then pushed all 28 maintained files (Home, 26 topics and _Sidebar) to the actual separate Wiki repository. Wiki commit 2c4717b contains the synchronized navigation; GitHub visibly shows 27 content pages plus the sidebar. Public browser verification confirmed Home navigation, sidebar and Installation's guide link to immutable application source commit 8d5540a29e411e0ba6bd54f3acb6130cb71e6c28. Authoritative instructions remain in repository task guides. Initial uninitialized-Wiki/sign-in blockers are resolved, not silently omitted.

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

Maintained link validation passes **51 documents and 157 local links**. Wiki Home/sidebar/topic navigation was also verified on the live public site.

Remaining: source PR #3 review/merge (main and its Sponsor button/forms still await merge), optional repository social-preview upload of the prepared approved image, and owner PayPal/Stripe URLs. Source, prerelease, uploaded installer verification and the native Wiki are published. Default-branch community configuration is prepared in the PR rather than falsely claimed active before merge.
