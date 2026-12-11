import {readFile,writeFile} from 'node:fs/promises';
import {fileURLToPath} from 'node:url';
import path from 'node:path';
const root=fileURLToPath(new URL('../',import.meta.url));
const html=await readFile(path.join(root,'dist/index.html'),'utf8');
const urls=[...new Set([...html.matchAll(/href="(https:[^"]+)"/g)].map(m=>m[1].replaceAll('&amp;','&')))];
const results=[];
for(let offset=0;offset<urls.length;offset+=4){
 const batch=await Promise.all(urls.slice(offset,offset+4).map(async url=>{
  try{const r=await fetch(url,{method:'HEAD',redirect:'follow',signal:AbortSignal.timeout(25000),headers:{'User-Agent':'DIYILC-website-link-check'}});return {url,status:r.status,ok:r.ok,scope:url.startsWith('https://ko-fi.com/')?'Owner-provided support destination; payment transactions not tested':'Public navigation/download destination'};}
  catch(error){return {url,status:null,ok:false,error:error.message};}
 }));results.push(...batch);
}
console.log(JSON.stringify(results,null,2));
if(process.env.SITE_LINK_REPORT)await writeFile(process.env.SITE_LINK_REPORT,JSON.stringify({checkedAt:new Date().toISOString(),results},null,2)+'\n');
const failures=results.filter(r=>!r.ok&&!r.url.startsWith('https://ko-fi.com/'));
if(failures.length)process.exitCode=1;
if(results.some(r=>!r.ok&&r.url.startsWith('https://ko-fi.com/')))console.error('Ko-fi automated access is blocked; owner-supplied link is retained, and no payment transaction verification is claimed.');
