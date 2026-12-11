import {readFile,readdir,stat} from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
const root=fileURLToPath(new URL('../',import.meta.url));
const dist=path.join(root,'dist');
const html=await readFile(path.join(dist,'index.html'),'utf8');
const manifest=JSON.parse(await readFile(path.join(dist,'site-manifest.json'),'utf8'));
const base=manifest.basePath;
assert(!html.includes('{{'),'Unexpanded template');
assert.equal((html.match(/<h1[ >]/g)||[]).length,1);
const ids=[...html.matchAll(/\bid="([^"]+)"/g)].map(m=>m[1]);assert.equal(new Set(ids).size,ids.length,'Duplicate IDs');
const paths=new Set();
for(const match of html.matchAll(/\b(?:src|href)="([^"]+)"/g)){
 const target=match[1];
 if(target.startsWith('#')){assert(ids.includes(target.slice(1)),'Missing anchor '+target);continue;}
 if(target.startsWith('/')){assert(target.startsWith(base),'Unprefixed internal URL '+target);paths.add(target.slice(base.length));}
 else assert(target.startsWith('https://'),'Unexpected destination '+target);
}
for(const p of paths)assert((await stat(path.join(dist,p))).isFile(),'Missing output asset '+p);
const logo='assets/DIYILC_Logo_1260x640.png';
const hash=p=>readFile(p).then(b=>createHash('sha256').update(b).digest('hex'));
assert.equal(await hash(path.join(dist,logo)),await hash(path.join(root,'../docs/assets/branding/DIYILC_Logo_1260x640.png')),'Approved logo changed');
assert(html.includes('845D92D9D142A40D896836F1FA1C22AE7F9F98F480E8A2F86CD8E2F7FF47F534'));
assert(html.includes('31C6293DD4707FCD51D96A0075526E8DDDF2C3FD8A56A076991582EE7313CB04'));
assert(!html.includes('href="https://www.paypal')&&!html.includes('href="https://buy.stripe'));
let bytes=0,count=0;
async function inspect(folder){for(const name of await readdir(folder)){const p=path.join(folder,name),s=await stat(p);if(s.isDirectory())await inspect(p);else{assert(!/\.(exe|dll|zip|map)$/i.test(name),'Unexpected published binary or source map');bytes+=s.size;count++;}}}
await inspect(dist);assert(bytes<3_000_000,'Static site exceeds its 3 MB asset budget');
assert(html.includes('application/ld+json'));assert(html.includes('name="description"'));assert(html.includes('property="og:image"'));
assert((await readFile(path.join(dist,'robots.txt'),'utf8')).includes(manifest.siteUrl+'sitemap.xml'));
console.log(`Static checks passed: ${count} files, ${bytes.toLocaleString('en-US')} bytes; ${paths.size} referenced assets; valid anchors, approved logo and both release formats.`);
