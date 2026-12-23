import {readFile} from 'node:fs/promises';
import assert from 'node:assert/strict';

const meta = JSON.parse(await readFile(new URL('../data/release.json', import.meta.url), 'utf8'));
const repo = 'Jride-Dev/DIYILC';
const api = 'https://api.github.com/repos/' + repo;
const site = 'https://github.com/' + repo + '/releases/';
const headers = {'User-Agent':'DIYILC-release-check'};
if (process.env.GITHUB_TOKEN) headers.Authorization = 'Bearer ' + process.env.GITHUB_TOKEN;
async function request(url, options={}) {
  const response = await fetch(url, {...options, signal:AbortSignal.timeout(45000)});
  assert(response.ok, url + ' returned ' + response.status);
  return response;
}

assert.match(meta.version,/^\d+\.\d+\.\d+-beta\.\d+$/);
assert.equal(meta.tag,'v'+meta.version);
const release = await (await request(api+'/releases/tags/'+meta.tag,{headers})).json();
assert.equal(release.draft,false);
assert.equal(release.prerelease,true);
assert.equal(release.tag_name,meta.tag);
assert.equal(release.html_url,meta.releaseUrl);
assert.ok(release.body.trim());
const commit = await (await request(api+'/commits/'+meta.tag,{headers})).json();
assert.equal(commit.sha,meta.sourceCommit);
const prefix = site+'download/'+meta.tag+'/';
assert.equal(meta.checksumUrl,prefix+'SHA256SUMS.txt');
const sums = (await (await request(meta.checksumUrl)).text()).trim().split(/\r?\n/);
assert.equal(sums.length,2,'Expected two checksum lines');
for (const [kind,item] of [['Setup',meta.installer],['Portable',meta.portable]]) {
  assert.equal(item.name,`DIYILC-${kind}-${meta.version}-x64.${kind==='Setup'?'exe':'zip'}`);
  assert.match(item.sha256,/^[A-F0-9]{64}$/);
  const asset = release.assets.find(a=>a.name===item.name);
  assert.equal(asset?.state,'uploaded');
  assert.equal(asset.size,item.bytes);
  assert.equal(asset.digest,'sha256:'+item.sha256.toLowerCase());
  assert.equal(item.url,prefix+item.name);
  assert.equal(item.url,asset.browser_download_url);
  assert.ok(sums.includes(item.sha256+'  '+item.name));
  const res = await request(item.url,{method:'HEAD'});
  assert.equal(Number(res.headers.get('content-length')),item.bytes);
}
console.log('Verified published tag, notes, checksums and unsigned Windows download links for '+meta.tag);
