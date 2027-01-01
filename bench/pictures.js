// Takes the picture of each ski area that its own pages and link previews show, from the built map: docs/img/<area>.jpg
//   node bench/pictures.js [area ...]      run it after skigraph.export when an area is new or its map has changed
// Needs Playwright with Chromium. No text is added, so one picture serves both languages.
const { chromium } = require('playwright'), fs = require('fs'), path = require('path'), { pathToFileURL } = require('url');
const DOCS = path.resolve(__dirname, '../docs'), OUT = path.join(DOCS, 'img');
const keys = process.argv.length > 2 ? process.argv.slice(2) : fs.readdirSync(path.join(DOCS, 'winter')).map(f => f.replace('.js', ''));
(async () => {
  fs.mkdirSync(OUT, { recursive: true });
  const browser = await chromium.launch();
  const todo = [...keys];
  const work = async () => { for (let k; k = todo.shift();) {
    const page = await browser.newPage({ viewport: { width: 1200, height: 630 }, locale: 'fr-FR', colorScheme: 'light', reducedMotion: 'reduce' });
    page.on('pageerror', e => { console.error(k, e.message); process.exitCode = 1 });
    // Barlow comes from Google Fonts; without a network the labels use the fallback font
    // With reduced motion the map does not start to turn
    // The map alone fills the window: the panel, header and buttons are for the app
    await page.addInitScript(() => addEventListener('DOMContentLoaded', () => { const s = document.createElement('style'); s.textContent = 'body{display:block!important}main{position:fixed!important;inset:0!important;width:auto!important;height:auto!important}header,nav,aside,#fade,.tools,#info,#cred,#hail,#tip{display:none!important}'; document.head.append(s) }));
    await page.goto(pathToFileURL(path.join(DOCS, 'index.html')) + `#${k}-fr`);
    await page.waitForFunction(() => document.body.classList.contains('key') && document.getElementById('busy').hidden);
    // Every weight the map uses, or a busy computer mixes in the fallback font
    await page.evaluate(() => Promise.race([Promise.allSettled([600, 700].map(w => document.fonts.load(`${w} 14px Barlow`, 'Aé'))), new Promise(r => setTimeout(r, 8000))]));
    await page.waitForTimeout(1200);
    await page.screenshot({ path: path.join(OUT, `${k}.jpg`), type: 'jpeg', quality: 78 });
    await page.close();
  } };
  await Promise.all([1, 2, 3].map(work)); // three areas at a time
  await browser.close();
})();
