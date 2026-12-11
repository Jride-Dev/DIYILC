# DIYILC public website

Static HTML, CSS and progressive-enhancement JavaScript. Node's built-in modules render pinned release data and copy public assets; there is no production framework, backend, account system, database, analytics or mandatory third-party script. Playwright is a website-only development dependency. Nothing here is included in the Python application package or Windows distribution.

## Local development

Use Node 24 or newer, from F:\DIYILC\website:

```powershell
npm ci --ignore-scripts
npm run build
npm run dev
```

Open the printed URL, normally http://127.0.0.1:4173/DIYILC/. Rebuild after editing and refresh. Generated website/dist, node_modules and test output are ignored. The application's F:\DIYILC\dist is separate and must not be used for website output.

## Checks

```powershell
npm run check:paths
npm run check
npx playwright install chromium
npm test
npm run verify:links
```

The path check builds at a domain root and nested project path, then restores the configured production output. Static checks cover anchors, local resources, metadata, approved branding, both release formats and a 3 MB output budget. Browser checks cover 320, 390, 768, 1024 and 1440 px widths, image loading, navigation, keyboard interaction, gallery controls, 404/SEO files and JavaScript-disabled use. A matching installed Chromium can be selected with SITE_CHROMIUM_PATH. Set SITE_EVIDENCE_DIR to a build-owned folder to retain rendered screenshots. SITE_TEST_URL selects an already deployed site for the same tests without starting a server.

External link checks need network access. Before the first deployment the canonical site URL returns 404; rerun after publishing. The owner-provided Ko-fi destination blocks automated HEAD access with HTTP 403; this is reported separately and does not establish that a payment transaction was tested.

## Content and provenance

- data/release.json pins the latest **validated** public release. Do not automatically select an unvalidated tag or draft. Check GitHub asset names, byte sizes, SHA256 digests and SHA256SUMS.txt before updating it.
- Every Windows release must offer **both** installer and portable ZIP. The installer remains primary. Existing users should update in place; ZIP users receive the exact extraction destination and executable path. Source archives are not runnable downloads.
- data/screenshots.json records seven genuine application captures. Five were captured from the validated beta.2 executable for this website; the logical component and import review views come from retained packaged beta.2 acceptance. WebP derivatives are resized/compressed only. Full original evidence remains locally under build/docs evidence, not in the deployed artifact.
- The original approved 1260 × 640 logo is preserved byte for byte. logo.webp is lossless with identical RGBA pixels; the favicon is the full approved logo resized proportionally on a transparent square. data/branding.json records the derivation.
- Repository guides are authoritative; the site links to them and the existing Wiki rather than duplicating manuals.
- PayPal and Stripe are unset and generate no inactive buttons. Only owner-supplied hosted payment links may be configured in data/site.json. No payment credentials or card processing belong here.

## GitHub Pages

The official URL is https://jride-dev.github.io/DIYILC/. The build derives asset paths, canonical URLs and sitemap entries from data/site.json. Production output is website/dist only.

.github/workflows/website.yml checks the static build and Chromium browser tests, uploads that directory with upload-pages-artifact and deploys through deploy-pages. Pull requests validate without deploying. Pushes to main deploy; the dedicated codex/phase8.9-website branch also supports the initial requested deployment before its PR is merged. This is a website-only workflow and never builds the Windows application.

Repository Settings → Pages must use GitHub Actions. Deployment uses the github-pages environment with pages:write and id-token:write only in the deployment job. The initial source/settings and the observed live result are recorded in docs/phase8_9_website_report.md. A generated robots.txt is provided at the project URL; domain-root robots policy is outside a project site's control.

## Future custom domain

Keep the current Pages URL until the owner supplies and authorizes a domain. Then verify domain ownership/DNS through GitHub's documented process, configure Pages with that verified domain, and update siteUrl in data/site.json. SITE_URL can override it for a deliberate build. Rebuild and rerun path/browser/link checks, including canonical/social metadata and the sitemap, before publishing. Do not add a speculative CNAME or change DNS automatically.
