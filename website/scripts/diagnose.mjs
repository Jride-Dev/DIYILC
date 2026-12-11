import {chromium} from 'playwright';
const browser=await chromium.launch({headless:true,executablePath:process.env.SITE_CHROMIUM_PATH});
for(const width of [320,390,768,1024]){
 const page=await browser.newPage({viewport:{width,height:900}});await page.goto('http://127.0.0.1:4173/DIYILC/');
 console.log(width,await page.evaluate(()=>({scroll:document.documentElement.scrollWidth,over:[...document.querySelectorAll('body *')].filter(e=>e.getBoundingClientRect().right>innerWidth+1||e.getBoundingClientRect().left < -1).map(e=>({tag:e.tagName,class:e.className,right:Math.round(e.getBoundingClientRect().right),left:Math.round(e.getBoundingClientRect().left)})).slice(0,12)})));
 await page.close();
}
await browser.close();
