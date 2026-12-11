import {defineConfig} from '@playwright/test';
import {readFile} from 'node:fs/promises';
const manifest=JSON.parse(await readFile(new URL('./dist/site-manifest.json',import.meta.url),'utf8'));
const preview='http://127.0.0.1:4173'+manifest.basePath;
export default defineConfig({
  testDir:'./tests',fullyParallel:false,workers:1,timeout:30000,
  reporter:[['list'],['json',{outputFile:'test-results/results.json'}]],
  use:{baseURL:process.env.SITE_TEST_URL||preview,headless:true,
    launchOptions:process.env.SITE_CHROMIUM_PATH?{executablePath:process.env.SITE_CHROMIUM_PATH}:{}},
  webServer:process.env.SITE_TEST_URL?undefined:{command:'node scripts/serve.mjs',url:preview,reuseExistingServer:!process.env.CI,timeout:10000}
});
