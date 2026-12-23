import {test,expect} from '@playwright/test';
import fs from 'node:fs/promises';
import path from 'node:path';
const evidence=process.env.SITE_EVIDENCE_DIR;
const release=JSON.parse(await fs.readFile(new URL('../data/release.json',import.meta.url),'utf8'));
const manifest=JSON.parse(await fs.readFile(new URL('../dist/site-manifest.json',import.meta.url),'utf8'));
for(const [name,width,height] of [['mobile-small',320,800],['mobile',390,844],['tablet',768,1024],['laptop',1024,768],['desktop',1440,1000]]){
  test(`${name}: responsive layout, images, navigation and downloads`,async({page,browser})=>{
    await page.setViewportSize({width,height});const errors=[];page.on('pageerror',e=>errors.push(e.message));
    const response=await page.goto('./');expect(response.status()).toBe(200);
    await expect(page.locator('h1')).toHaveText(/FROM SCHEMATIC\s*TO REALITY\./);
    expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
    for(const id of ['home','features','screenshots','download','documentation','roadmap','support','about'])await expect(page.locator('#'+id)).toHaveCount(1);
    if(width<=900){const menu=page.getByRole('button',{name:'Menu'});await menu.click();await expect(menu).toHaveAttribute('aria-expanded','true');await page.locator('#primary-nav a[href="#download"]').click();await expect(menu).toHaveAttribute('aria-expanded','false');await expect(page).toHaveURL(/#download$/);}
    else{await page.locator('#primary-nav a[href="#download"]').click();await expect(page).toHaveURL(/#download$/);}
    await expect(page.locator('.recommended a.download-button')).toHaveAttribute('href',release.installer.url);
    await expect(page.locator('.portable a.download-button')).toHaveAttribute('href',release.portable.url);
    await expect(page.locator('.extract-instructions')).toContainText(`%LOCALAPPDATA%\\Programs\\DIYILC-Portable-${release.version}\\DIYILC\\DIYILC.exe`);
    await page.locator('#screenshots').scrollIntoViewIfNeeded();
    for(const img of await page.locator('.gallery-grid img').all()) {await img.scrollIntoViewIfNeeded();await expect(img).toHaveJSProperty('complete',true);expect(await img.evaluate(i=>i.naturalWidth)).toBeGreaterThan(0);expect((await img.getAttribute('alt')).length).toBeGreaterThan(20);}
    expect(new Set(await page.locator('.gallery-grid a').evaluateAll(items=>items.map(i=>i.href))).size).toBe(7);
    await expect(page.locator('.docs-grid a')).toHaveCount(12);
    await expect(page.locator('.docs-grid a[href$="/docs/guided_build_review.md"]')).toBeVisible();
    await expect(page.locator('.install-help a[href$="/INSTALL.md"]')).toBeVisible();
    await expect(page.locator('.install-compare tbody tr')).toHaveCount(2);
    await expect(page.locator('.install-help a[href*="/releases/tag/"]')).toHaveAttribute('href',release.releaseUrl);
    expect(errors).toEqual([]);
    if(evidence&&(name==='desktop'||name==='mobile')){
      await fs.mkdir(evidence,{recursive:true});await page.goto('./');await page.screenshot({path:path.join(evidence,name+'-home.png')});
      await page.locator('#download').evaluate(node=>node.scrollIntoView({block:'start',behavior:'instant'}));
      await page.screenshot({path:path.join(evidence,name+'-download.png')});
      await page.locator('#download').screenshot({path:path.join(evidence,name+'-options.png'),animations:'disabled'});
      await fs.writeFile(path.join(evidence,name+'-browser.json'),JSON.stringify({browser:browser.version(),width,height,scope:'Headless Chromium viewport emulation; not physical-device or Safari testing'},null,2));
    }
  });
}
test('gallery opens, changes image, closes with Escape and returns keyboard focus',async({page})=>{
  await page.goto('./');const trigger=page.locator('.hero-frame [data-gallery]');await trigger.focus();await page.keyboard.press('Enter');
  const dialog=page.locator('#screenshot-dialog');await expect(dialog).toBeVisible();const initial=await page.locator('#enlarged-image').getAttribute('src');
  await page.keyboard.press('ArrowRight');await expect(page.locator('#enlarged-image')).not.toHaveAttribute('src',initial);
  await page.keyboard.press('ArrowLeft');await expect(page.locator('#enlarged-image')).toHaveAttribute('src',initial);
  await page.keyboard.press('Escape');await expect(dialog).not.toBeVisible();await expect(trigger).toBeFocused();
});
test('keyboard skip navigation and mobile Escape control',async({page})=>{
  await page.setViewportSize({width:390,height:844});await page.goto('./');await page.keyboard.press('Tab');await expect(page.getByRole('link',{name:'Skip to content'})).toBeFocused();
  await page.keyboard.press('Enter');await expect(page).toHaveURL(/#main$/);
  const menu=page.getByRole('button',{name:'Menu'});await menu.click();await page.keyboard.press('Escape');await expect(menu).toBeFocused();await expect(menu).toHaveAttribute('aria-expanded','false');
});
test('metadata, source paths, support destinations and no third-party scripts',async({page})=>{
  await page.goto('./');await expect(page).toHaveTitle('DIYILC — Electronics layout in 2D & 3D');
  await expect(page.locator('link[rel="canonical"]')).toHaveAttribute('href',manifest.siteUrl);
  expect(JSON.parse(await page.locator('script[type="application/ld+json"]').textContent()).softwareVersion).toBe(release.version);
  for(const element of await page.locator('script[src],link[rel="stylesheet"]').all())expect((await element.getAttribute(await element.evaluate(e=>e.tagName==='SCRIPT')?'src':'href')).startsWith(manifest.basePath)).toBe(true);
  await expect(page.locator('.support-actions a')).toHaveAttribute('href','https://ko-fi.com/jride');
  await expect(page.locator('a[href*="paypal"],a[href*="stripe"]')).toHaveCount(0);
  const hash=await page.locator('#installer-hash').textContent();expect(hash).toBe(release.installer.sha256);
});
test('portable and navigation remain usable with JavaScript disabled',async({browser})=>{
  const context=await browser.newContext({javaScriptEnabled:false,viewport:{width:390,height:844}});const page=await context.newPage();await page.goto(test.info().project.use.baseURL);
  await expect(page.locator('.recommended a.download-button')).toBeVisible();await expect(page.locator('.portable a.download-button')).toHaveAttribute('href',release.portable.url);
  await expect(page.locator('#primary-nav a[href="#documentation"]')).toBeVisible();await expect(page.locator('.extract-instructions')).toContainText('Extract All');await context.close();
});
test('404 page and generated SEO files are served from the project subpath',async({request})=>{
  expect((await request.get('sitemap.xml')).status()).toBe(200);expect(await (await request.get('robots.txt')).text()).toContain(manifest.siteUrl+'sitemap.xml');
  const missing=await request.get('missing-page');expect(missing.status()).toBe(404);expect(await missing.text()).toContain('Back to DIYILC');
});
