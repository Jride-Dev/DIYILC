# Phase 8.9 — official website and documentation portal

Project root: F:\DIYILC. Development branch: codex/phase8.9-website. Date: December 10, 2026.

## Architecture and scope

website/ contains a lightweight static site: HTML, CSS, vanilla JavaScript and a small Node build script. Node 24+ is sufficient; Playwright 1.66.0 is isolated as a development dependency. No React, backend, database, authentication, payment processing or tracking script is introduced. Production output is website/dist, outside application package-data paths and excluded from Git. No application version change or executable rebuild was performed.

The styled homepage includes Home, Features, Screenshots, Download, Documentation, Roadmap, Support Development and About, with functional section navigation and a branded 404 page. Dark near-black surfaces, electric cyan, orange details and system fonts use the approved identity without GitHub-repository page styling.

## Branding and actual screenshots

The approved docs/assets/branding/DIYILC_Logo_1260x640.png is retained byte-identical. A lossless WebP copy has identical RGBA pixels; the favicon proportionally resizes the entire approved logo rather than inventing another mark. Original branding remains available for social metadata.

Seven genuine application images are displayed: main interface, logical schematic/components, physical 2D, physical 3D, component catalog, import review and wire inspection. Five fresh native beta.2 captures use the factory single-coil/humbucker example; logical and import review images reuse validated packaged beta.2 acceptance. The latter deliberately include unresolved functions/proposals and are not proof of complete circuit reconstruction. No AI-generated interface images are used. Image optimization is resize/WebP encoding only. website/data/screenshots.json and data/branding.json record provenance; original local evidence is preserved.

## Downloads and truthful product description

The prompt named beta.1, but the verified current public release is **0.9.0-beta.2**. Both public artifacts are linked directly, with installer primary and ZIP optional:

| Artifact | Exact bytes | SHA256 |
| --- | ---: | --- |
| DIYILC-Setup-0.9.0-beta.2-x64.exe | 164,969,052 | 845D92D9D142A40D896836F1FA1C22AE7F9F98F480E8A2F86CD8E2F7FF47F534 |
| DIYILC-Portable-0.9.0-beta.2-x64.zip | 247,099,288 | 31C6293DD4707FCD51D96A0075526E8DDDF2C3FD8A56A076991582EE7313CB04 |

The site states Windows 11 x64 and unsigned beta status. Installer instructions describe the tested in-place upgrade and user-data preservation. Portable instructions specify extracting the entire ZIP to %LOCALAPPDATA%\Programs\DIYILC-Portable-beta.2 and running its DIYILC\DIYILC.exe, retaining _internal and saving projects outside the program folder. Users need only one format. No installer binaries are duplicated in website source/output.

Recognition is described as experimental proposals with manual correction and electrical review. Available tools are separated from planned board/platform workflows. No circuit simulation, fabrication readiness, safe high-voltage construction, untested operating systems, invented company details or calibration claims are advertised. The 46 accepted assets are an existing validated count, not a new geometry batch.

## Documentation, community and funding

Eleven documentation entry points link to existing authoritative repository guides. Repository, Issues, Discussions, Releases and Wiki destinations are active; their HTML navigation destinations were checked before deployment. Manuals are not duplicated. Screenshot provenance is served locally so it works before the website PR is merged.

PayPal/Stripe URLs are not configured and their buttons are not rendered. The existing owner-supplied https://ko-fi.com/jride link is retained without an embedded widget. Ko-fi blocks automated HEAD access with 403; no independent current checkout/payment-transaction verification is claimed. No credentials, tax-deductibility claims or card collection are present.

## Local quality checks

The site was rendered in Chromium 151.0.7922.34 using Playwright, with emulated 320, 390, 768, 1024 and 1440 px viewports. All ten browser checks passed after fixing hero-decoration overflow. Checks cover navigation, seven image loads, direct artifact URLs, mobile menu, gallery keyboard arrows/Escape/focus return, skip navigation, JavaScript-disabled access, metadata, project-relative resources and 404/SEO output. Desktop and mobile home/download renders were visually inspected; this is viewport emulation, not physical-device/Safari/Firefox certification.

Static checks passed for internal anchors/resources, duplicate IDs, the approved logo hash, checksums, both release formats and the 3 MB asset budget. Domain-root and nested-path build tests passed and restore the production /DIYILC/ output. Fonts and assets are self-hosted. Site output is approximately 1.35 MB across 26 files; exact final measurements and browser evidence are recorded under build/phase89.

Title, description, Open Graph/Twitter previews, canonical URL, JSON-LD, favicon, sitemap, robots.txt, descriptive alt text, lazy screenshots, native disclosure controls, visible focus styles and reduced-motion handling are included.

## Deployment

Initial repository Pages lookup returned 404 (not configured). The authorized repository setting was created with build_type=workflow, HTTPS enforced and no custom domain. The website-only Actions workflow uses pinned checkout/setup-node/configure-pages/upload-pages-artifact/deploy-pages revisions, Node 24 and Chromium checks before artifact deployment. Pull requests build/test without deploying. No unrelated application workflow was modified.

Official target: https://jride-dev.github.io/DIYILC/. Live status, dedicated PR, cloud checks and preservation results will be recorded below after deployment. A live deployment is not claimed until successful HTTP/browser verification.

## Known limits and remaining work

PayPal and Stripe await owner-provided verified live destinations. Ko-fi automated verification is blocked by its host. Broader real-device/browser testing remains useful. A custom domain requires explicit owner authorization, verified ownership and DNS configuration; no domain or CNAME was invented. Project-subpath robots.txt cannot control a separate domain-root robots policy. Future validated releases require an explicit refresh of the pinned release metadata and both download formats.
