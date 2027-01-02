// Takes the picture of each ski area that its own pages and link previews show, from the built map: docs/img/<area>.jpg
//   node bench/pictures.js [area ...]      run it after skigraph.export when an area is new or its map has changed
// The resorts that have a page of their own inside an area (skigraph/parts.py) get a closer picture each: docs/img/<area>-<resort>.jpg
// Needs Playwright with Chromium. No text is added, so one picture serves both languages.
const { chromium } = require('playwright'), fs = require('fs'), path = require('path'), { pathToFileURL } = require('url');
const DOCS = path.resolve(__dirname, '../docs'), OUT = path.join(DOCS, 'img');
const PARTS = JSON.parse(require('child_process').execFileSync(process.env.PYTHON || 'python', ['-m', 'skigraph.parts'], { cwd: path.dirname(DOCS), maxBuffer: 1e8 }));
const keys = process.argv.length > 2 ? process.argv.slice(2) : fs.readdirSync(path.join(DOCS, 'winter')).map(f => f.replace('.js', ''));
const HTML = fs.readFileSync(path.join(DOCS, 'index.html'), 'utf8').replace(/\}\n<\/script><\/body>/, 'self.closer = p => { Object.assign(view, { see: p, wide: 1, trim: .03 }); fit(0) };\n$&');
(async () => {
  fs.mkdirSync(OUT, { recursive: true });
  const browser = await chromium.launch();
  const todo = [...keys.map(k => [k, k]), ...Object.entries(PARTS).filter(([, [k]]) => keys.includes(k)).map(([name, [k, points]]) => [k, name, points])];
  const work = async () => { for (let job; job = todo.shift();) {
    const [k, name, points] = job;
    const page = await browser.newPage({ viewport: { width: 1200, height: 630 }, locale: 'fr-FR', timezoneId: 'Europe/Paris', reducedMotion: 'reduce' }); // or the map would start to turn
    await page.clock.setFixedTime(new Date('2027-01-15T11:00:00Z')); // a winter's day: after dark the app turns dark, and in summer it opens on the paths
    page.on('pageerror', e => { console.error(name, e.message); process.exitCode = 1 });
    // The map alone fills the window: the panel, header and buttons are for the app
    await page.addInitScript(() => addEventListener('DOMContentLoaded', () => { const s = document.createElement('style'); s.textContent = 'body{display:block!important}main{position:fixed!important;inset:0!important;width:auto!important;height:auto!important}header,nav,aside,#side,#fade,.tools,#info,#cred,#hail,#tip{display:none!important}'; document.head.append(s) }));
    // The page keeps its camera to itself, so this hands over the one thing needed here
    await page.route('**/index.html', r => r.fulfill({ contentType: 'text/html', body: HTML }));
    // No network: what is closed today would be drawn as closed for good
    await page.route(/^https?:/, r => r.abort());
    await page.goto(pathToFileURL(path.join(DOCS, 'index.html')) + `#${k}-fr`);
    await page.waitForFunction(() => document.body.classList.contains('key') && document.getElementById('busy').hidden);
    // Every weight the map uses, or a busy computer mixes in the fallback font
    await page.evaluate(() => Promise.race([Promise.allSettled([600, 700].map(w => document.fonts.load(`${w} 14px Barlow`, 'Aé'))), new Promise(r => setTimeout(r, 8000))]));
    // A few far ends of its runs may fall outside, so that one long way home does not make the rest small
    if (points) await page.evaluate(p => closer(p), points);
    await page.waitForTimeout(1200);
    await page.screenshot({ path: path.join(OUT, `${name}.jpg`), type: 'jpeg', quality: 78 });
    await page.close();
  } };
  await Promise.all([1, 2, 3].map(work)); // three areas at a time
  await browser.close();
})();
