import {readFile, writeFile, mkdir, cp, rm, readdir, lstat} from 'node:fs/promises';
import {fileURLToPath} from 'node:url';
import path from 'node:path';

const root = fileURLToPath(new URL('../', import.meta.url));
const output = path.resolve(root, 'dist');
if (path.relative(root, output) !== 'dist') throw new Error('Unsafe website output path');
const site = JSON.parse(await readFile(path.join(root, 'data/site.json'), 'utf8'));
const release = JSON.parse(await readFile(path.join(root, 'data/release.json'), 'utf8'));
if (release.tag !== 'v'+release.version || release.installer.name !== `DIYILC-Setup-${release.version}-x64.exe` || release.portable.name !== `DIYILC-Portable-${release.version}-x64.zip`) throw new Error('Both matching release formats are required');
const url = new URL(process.env.SITE_URL || site.siteUrl);
if (url.protocol !== 'https:' || url.search || url.hash) throw new Error('Use a clean HTTPS public site URL');
if (!url.pathname.endsWith('/')) url.pathname += '/';
const base = url.pathname;
const escape = text => String(text).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
for (const item of [release.installer, release.portable]) {
  if (!item.url.startsWith(`https://github.com/Jride-Dev/DIYILC/releases/download/${release.tag}/`) || !/^[A-F0-9]{64}$/.test(item.sha256) || !Number.isSafeInteger(item.bytes)) throw new Error('Invalid pinned release artifact');
}
const gallery = [
  ['main','The main interface','Linked physical 2D and 3D workspaces.','Actual beta.2 interface with a single-coil and humbucker example in split view'],
  ['schematic','Logical schematic','Editable source identities and proposed terminals.','Actual beta.2 logical view of four reviewed components with unresolved IC pin functions'],
  ['layout-2d','Physical 2D layout','Place components and inspect wire routes.','Actual beta.2 physical 2D wiring layout with selected shield route and properties'],
  ['layout-3d','Interactive 3D','Inspect depth, component bodies and connections.','Actual beta.2 perspective 3D view of pickups, a selector, potentiometer, capacitor and output jack'],
  ['catalog','Component catalog','Inspect geometry and evidence status.','Actual beta.2 catalog filtered for Switchcraft entries, showing a generic jack preview and provisional evidence text'],
  ['import-review','Schematic import review','Recognition proposals stay reviewable.','Actual beta.2 source import workspace with resistor, capacitor and LM386 proposals over the authored schematic fixture'],
  ['wiring','Wires and shields','Inspect endpoints, conductors and route properties.','Actual beta.2 wire editor highlighting a shield connection and its editable properties']
];
const docs = [
  ['Getting started','A first tour of the workspaces and controls.','docs/beta/QUICK_START.md'],
  ['Installation & updates','Install once, update in place, or choose portable.','INSTALL.md'],
  ['Resolve build questions','Check the drawing, parts and jumper routes before assembly.','docs/guided_build_review.md'],
  ['Creating projects','Local files, Save/Open and project compatibility.','docs/user-guide/README.md'],
  ['Component placement','Parts, dimensions and provisional properties.','docs/components/README.md'],
  ['Wiring components','Wire endpoints, editable routes and grounding.','docs/wiring/README.md'],
  ['Four-conductor pickup cables','Coil terminals, independent shields and breakouts.','docs/wiki-source/Four-Conductor-Pickup-Wiring.md'],
  ['Importing schematics','KiCad, PDF, SVG and image import workflows.','docs/schematics/README.md'],
  ['Electrical review','Review connectivity and compare source to layout.','docs/electrical_model.md'],
  ['2D / 3D views','Navigate linked representations of a project.','docs/user-guide/README.md'],
  ['Troubleshooting','Known problems and practical checks.','docs/troubleshooting/README.md'],
  ['Bug reporting','Describe the issue and prepare useful evidence.','docs/beta/REPORTING_BUGS.md']
];
const funding = [];
const fundingOptions = [
  ['kofi','Support on Ko-fi',['ko-fi.com']],
  ['paypal','Support with PayPal',['paypal.me','www.paypal.com','paypal.com']],
  ['stripe','Support with Stripe',['buy.stripe.com']]
];
for (const [key,label,hosts] of fundingOptions) {
  if (!site.funding[key]) continue;
  const destination = new URL(site.funding[key]);
  if (destination.protocol !== 'https:' || destination.username || destination.password || !hosts.includes(destination.hostname)) throw new Error('Invalid funding destination');
  funding.push(`<a class="button support-button" href="${escape(destination.href)}" rel="noopener noreferrer">${label} <span aria-hidden="true">↗</span></a>`);
}
const values = {
  BASE:base, URL:url.href, VERSION:release.version, ASSET_COUNT:release.acceptedAssets,
  INSTALLER_URL:release.installer.url, PORTABLE_URL:release.portable.url,
  INSTALLER_SHA:release.installer.sha256, PORTABLE_SHA:release.portable.sha256,
  INSTALLER_BYTES:release.installer.bytes.toLocaleString('en-US'), PORTABLE_BYTES:release.portable.bytes.toLocaleString('en-US'),
  INSTALLER_MB:(release.installer.bytes/1e6).toFixed(2), PORTABLE_MB:(release.portable.bytes/1e6).toFixed(2),
  CHECKSUM_URL:release.checksumUrl, RELEASE_URL:release.releaseUrl,
  GALLERY:gallery.map(([name,title,description,alt]) => `<a class="gallery-item" href="${base}assets/screenshots/${name}.webp" data-gallery data-caption="${escape(title+' · '+description)}"><div class="gallery-image"><img loading="lazy" src="${base}assets/screenshots/${name}-small.webp" srcset="${base}assets/screenshots/${name}-small.webp 720w, ${base}assets/screenshots/${name}.webp 1600w" sizes="(max-width:600px) 90vw, (max-width:900px) 45vw, 760px" width="720" height="405" alt="${escape(alt)}"><span class="enlarge" aria-hidden="true">↗</span></div><h3>${title}</h3><p>${description}</p></a>`).join('\n'),
  DOCS:docs.map(([title,description,p]) => `<a class="doc-link" href="https://github.com/Jride-Dev/DIYILC/blob/main/${p}"><h3>${escape(title)}</h3><p>${escape(description)}</p><span aria-hidden="true">↗</span></a>`).join('\n'),
  FUNDING:funding.join('\n') || '<p>Support links are being configured. You can help through feedback and contributions on GitHub.</p>',
  JSON_LD:JSON.stringify({'@context':'https://schema.org','@type':'SoftwareApplication',name:'DIYILC',description:'Offline electronics schematic and physical layout editor with linked 2D and 3D views.',applicationCategory:'DesignApplication',operatingSystem:release.platform,softwareVersion:release.version,url:url.href,image:new URL('assets/DIYILC_Logo_1260x640.png',url).href,downloadUrl:release.installer.url,sameAs:site.repository,license:site.repository+'/blob/main/LICENSE'}).replace(/</g,'\\u003c')
};
let html = await readFile(path.join(root,'index.html'),'utf8');
html = html.replace(/\{\{([A-Z_]+)\}\}/g, (_,key) => {if (!(key in values)) throw new Error('Unknown template key '+key);return values[key];});
if (/\{\{/.test(html)) throw new Error('Unexpanded template');
async function rejectLinks(folder) {for (const entry of await readdir(folder)) {const p=path.join(folder,entry);const stat=await lstat(p);if(stat.isSymbolicLink())throw new Error('Public assets may not be symlinks');if(stat.isDirectory())await rejectLinks(p);if(/\.(exe|zip|dll|pfx|pem|key|env)$/i.test(p))throw new Error('Unexpected binary or credential in website assets');}}
await rejectLinks(path.join(root,'public'));
// Only this script's generated website output is replaced. Application dist is separate.
await rm(output,{recursive:true,force:true});
await mkdir(output,{recursive:true});
await cp(path.join(root,'public'),output,{recursive:true});
await cp(path.join(root,'data/screenshots.json'),path.join(output,'assets/screenshot-provenance.json'));
await writeFile(path.join(output,'index.html'),html);
await cp(path.join(root,'styles.css'),path.join(output,'styles.css'));
await cp(path.join(root,'app.js'),path.join(output,'app.js'));
await writeFile(path.join(output,'.nojekyll'),'');
await writeFile(path.join(output,'robots.txt'),`User-agent: *\nAllow: /\nSitemap: ${url.href}sitemap.xml\n`);
await writeFile(path.join(output,'sitemap.xml'),`<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>${escape(url.href)}</loc><lastmod>${site.updated}</lastmod></url></urlset>\n`);
await writeFile(path.join(output,'404.html'),`<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Page not found — DIYILC</title><meta name="robots" content="noindex"><link rel="stylesheet" href="${base}styles.css"><main class="wrap section"><p class="eyebrow">DIYILC / 404</p><h1>That connection leads nowhere.</h1><p>The page may have moved. Return to the DIYILC homepage to find downloads and documentation.</p><a class="button primary" href="${base}">Back to DIYILC</a></main></html>`);
await writeFile(path.join(output,'site-manifest.json'),JSON.stringify({siteUrl:url.href,basePath:base,release:release.version,source:'website/',tracking:false},null,2)+'\n');
console.log(`Built static website: ${output}\nPublic URL: ${url.href}`);
