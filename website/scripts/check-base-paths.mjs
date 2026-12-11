import {execFileSync} from 'node:child_process';
import {readFile} from 'node:fs/promises';
import {fileURLToPath} from 'node:url';
import path from 'node:path';
import assert from 'node:assert/strict';
const root=fileURLToPath(new URL('../',import.meta.url));
const config=JSON.parse(await readFile(path.join(root,'data/site.json'),'utf8'));
const original=process.env.SITE_URL||config.siteUrl;
function build(siteUrl){execFileSync(process.execPath,[path.join(root,'scripts/build.mjs')],{cwd:root,env:{...process.env,SITE_URL:siteUrl},stdio:'pipe'});}
try{
 for(const siteUrl of ['https://example.invalid/','https://example.invalid/preview/nested/']){
  build(siteUrl);const html=await readFile(path.join(root,'dist/index.html'),'utf8');const base=new URL(siteUrl).pathname;
  assert(html.includes(`rel="canonical" href="${siteUrl}"`));
  for(const match of html.matchAll(/(?:src|href)="(\/[^"\s]+)"/g))assert(match[1].startsWith(base),match[1]);
  assert(html.includes(`src="${base}app.js"`));assert(html.includes(`href="${base}styles.css"`));
  assert((await readFile(path.join(root,'dist/sitemap.xml'),'utf8')).includes(siteUrl));
 }
 console.log('Root-domain and nested project-path builds passed.');
}finally{build(original);}
