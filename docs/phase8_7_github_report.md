# Phase 8.7 GitHub infrastructure report

## Repository audit and source synchronization

Public repository: https://github.com/Jride-Dev/DIYILC. Default branch main. Existing documentation PR [#1](https://github.com/Jride-Dev/DIYILC/pull/1) is merged at ca45b3d387858ccbb57ff3dd31cdaa1cf73a6af8; its CONTRIBUTING, beta testing, release notes and roadmap were reused. The starting public tree contains six documentation/license files, no application source, no releases/tags and no open issues. Wiki/Issues are enabled; private vulnerability reporting is disabled.

The local checkout initially had no remote. Local and public roots are unrelated. Local development history contains 2,540 tracked files and roughly 3.9 GB of documentation, largely generated release-validation archives. No historical blob exceeds 100 MiB. A four-pattern credential scan of current text inputs found no matches; this is not proof that arbitrary secret formats do not exist. No local development history is sent as part of the public snapshot.

The safe synchronization approach is an additive snapshot commit parented to public main, using a temporary index within the existing F:\DIYILC Git database. Both original histories and the working application remain intact. scripts/prepare_public_source.py builds an allowlisted tree and verifies all frozen source/test/example/CAD inputs byte-for-byte against d267a2ffdaab2e51961ec8522cd2e4feadb98572. Generated validation archives, environments, builds, distribution binaries, user projects and diagnostics are excluded, not deleted. Publication inventory records SHA256 for each included file.

## README, documentation and branding

README documents actual beta features and limitations, honest release status, installation, real schematic/2D/3D/catalog/visual-import captures, contribution links and optional support. Task guides are indexed in docs/README.md. Existing shipped beta guides remain unchanged. Controls were checked against desktop.py/visual_ui.py and actual captures. The exact approved logo is 1260 × 640 pixels and 437,346 bytes. Runtime/installer icons remain unchanged. Social preview is prepared for GitHub settings upload.

## Wiki

28 maintained Markdown files include Home, 26 topic navigation pages and _Sidebar. Authoritative instructions remain in repository task guides. scripts/publish_wiki.ps1 publishes the actual separate Wiki repository using a specified source commit and without removing existing pages. At initial audit the Wiki Git endpoint returned Repository not found. Publication status is recorded below when attempted; merely creating docs/wiki-source is not publication.

## Community templates and contributing

Three issue forms cover bugs, feature requests and documentation. Bug categories include crashes, electrical correctness, wiring, geometry, recognition, installation and documentation; they request version, Windows, GPU, reproduction, expected/actual results and optional reviewed evidence. Privacy warnings precede uploads. The PR template requests compatibility, tests, screenshots and limitations, with independent electrical evidence, actual Qt interaction and geometry sources. CONTRIBUTING and developer setup cover dependencies, layout, branch/PR workflow, versions, test/build commands and evidence. CODE_OF_CONDUCT, SECURITY, CHANGELOG and the reused roadmap are included. No private security contact is invented.

## Sponsorship

The owner supplied https://ko-fi.com/jride and Ko-fi widget identity H0B5214FJ9. FUNDING.yml uses ko_fi: jride and documentation uses a normal hosted link, with no JavaScript. The browsing service could not independently retrieve the page; recipient/payment processing has not been tested. The URL is owner-supplied, not an invented destination. PayPal and Stripe production URLs remain missing and inactive. Donations are optional/external, without charity/tax/feature/support guarantees.

## Release and installer

The frozen installer is DIYILC-Setup-0.9.0-beta.1-x64.exe, 164,907,379 bytes, SHA256 B87690B2B43E55C15F1773863EC1EE5F65CD706E2EC822CB001727CC39AB5945. No application rebuild is needed. Public release must be a prerelease v0.9.0-beta.1 against audited source rather than unrelated README-only history, with installer/checksum/release notes. Uploaded bytes must be downloaded and compared before advertising a direct download. Final status will be recorded after GitHub verification.

## Preservation and cleanup

Application behavior, electrical model, schema, 46 accepted GLBs, original CAD, user project/PDF files and frozen runtime/installer are preserved. The requested administrator-run cleanup script and exact hashed manifest are provided separately. Preview and -Delete -WhatIf passed; the assistant did not execute deletion. It targets only the four previously audited build artifact paths totaling 704,209,369 bytes when present.

## Validation and remaining work

Maintained Markdown link validation initially passed 49 documents and 155 local links. Full regression and publication verification are in progress. Source PR, native Wiki initialization/publication, release/source provenance, upload/download verification and social-preview state must be verified before claiming completion. PayPal and Stripe await owner production URLs.
