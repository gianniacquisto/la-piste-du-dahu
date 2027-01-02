// Times the built page in a real browser, or saves what it shows so two builds can be compared.
//   node bench/bench.js docs/index.html out.json          every action, 3 resorts, desktop and phone
//   node bench/bench.js docs/index.html --shots dir       screenshots, and the text of every answer
// Needs Playwright with Chromium. Input goes through the browser as real mouse, wheel and touch events.
const { chromium } = require('playwright'), fs = require('fs'), path = require('path'), { pathToFileURL } = require('url');
const [page0, out, dir] = process.argv.slice(2), ONLY = process.env.ONLY, RESORTS = (process.env.RESORTS || 'troisvallees,portesdusoleil,piau').split(',');
// The phone runs its page code four times slower, a common stand-in for a mid-range handset.
const DEVICES = {
  desktop: { viewport: { width: 1440, height: 900 }, deviceScaleFactor: 2, cpu: 1 },
  phone: { viewport: { width: 390, height: 844 }, deviceScaleFactor: 3, hasTouch: true, isMobile: true, cpu: 4 },
};
const FRAMES = 30, CLICKS = 5;
const median = v => [...v].sort((a, b) => a - b)[v.length >> 1], p95 = v => [...v].sort((a, b) => a - b)[Math.ceil(v.length * .95) - 1];

async function open(browser, name, key) {
  const { cpu, ...opts } = DEVICES[name], ctx = await browser.newContext({ ...opts, locale: 'en-GB', timezoneId: 'Europe/Paris' }), page = await ctx.newPage(); await page.clock.setFixedTime(new Date('2027-01-15T11:00:00Z')); // always by day, as the app turns dark at night
  await page.route(/^https?:/, r => r.abort()); // same fallback font every time, no network
  page.on('pageerror', e => { console.error('PAGE ERROR', e.message); process.exitCode = 1 });
  await page.goto(pathToFileURL(path.resolve(page0)) + '#' + (key || 'map') + '-en');
  await page.waitForTimeout(1200);
  const cdp = await ctx.newCDPSession(page);
  await cdp.send('Performance.enable');
  if (cpu > 1) await cdp.send('Emulation.setCPUThrottlingRate', { rate: cpu });
  const box = await page.locator('#top').boundingBox();
  const o = { ctx, page, cdp, box, touch: !!opts.hasTouch, cx: box.x + box.width / 2, cy: box.y + box.height / 2 };
  if (o.touch) { o.cy = box.y + box.height * .45; await fingers(o, 'touchStart', [o.cx, o.cy]); for (const d of [8, 16, 0]) await fingers(o, 'touchMove', [o.cx + d, o.cy]); await fingers(o, 'touchEnd'); await page.waitForTimeout(300) } // phones show the map buttons once the map is touched
  return o;
}
const busy = async cdp => (await cdp.send('Performance.getMetrics')).metrics.find(m => m.name === 'TaskDuration').value * 1000;

const record = o => o.page.evaluate(() => { self.F = []; const f = t => { F.push(t); self.R = requestAnimationFrame(f) }; self.R = requestAnimationFrame(f) });
// Continuous gestures: the gap between frames while input keeps arriving, and main-thread work per frame.
async function gesture(o, move) {
  await record(o);
  const b0 = await busy(o.cdp);
  for (let i = 1; i <= FRAMES; i++) await move(i);
  const b1 = await busy(o.cdp), F = await o.page.evaluate(() => { cancelAnimationFrame(R); return F });
  const gaps = F.slice(1).map((t, i) => t - F[i]);
  // ms: average time per input step. Every step waits for the page, so this is what the hand feels. 16.7 is the best a 60 Hz screen can show.
  await record(o);
  await o.page.waitForTimeout(700); // the full redraw that may follow once the map stops
  const after = await o.page.evaluate(() => { cancelAnimationFrame(R); return Math.max(0, ...F.slice(1).map((t, i) => t - F[i])) });
  return { ms: (F.at(-1) - F[0]) / FRAMES, worst: p95(gaps), work: (b1 - b0) / FRAMES, after };
}
// Single actions: from the input event to the first moment after the next frame has been produced.
async function once(o, act, type = 'click') {
  await o.page.evaluate(type => { self.A = new Promise(r => addEventListener(type, () => { const t = performance.now(); requestAnimationFrame(() => { const c = new MessageChannel; c.port1.onmessage = () => r(performance.now() - t); c.port2.postMessage(0) }) }, { capture: true, once: true })) }, type);
  await act(); const ms = await o.page.evaluate(() => A); await o.page.waitForTimeout(400); return ms;
}
const summary = v => ({ ms: median(v), p95: Math.max(...v) });
async function action(o, act, type) { const v = []; for (let i = 0; i < CLICKS; i++) v.push(await once(o, () => act(i), type)); return summary(v) }
const mouse = (o, type, x, y, extra) => o.cdp.send('Input.dispatchMouseEvent', { type, x, y, ...extra });
const fingers = (o, type, ...p) => o.cdp.send('Input.dispatchTouchEvent', { type, touchPoints: p.map(([x, y], id) => ({ x, y, id })) });
const press = (o, sel) => o.touch ? o.page.tap(sel) : o.page.click(sel);
const reset = async o => { await press(o, '#reset'); await o.page.waitForTimeout(400) };

const ACTIONS = {
  async pan(o) {
    const at = i => [o.cx + 90 * Math.sin(i / 5), o.cy + 50 * Math.sin(i / 7)];
    if (o.touch) { await fingers(o, 'touchStart', at(0)); const r = await gesture(o, i => fingers(o, 'touchMove', at(i))); await fingers(o, 'touchEnd'); return r }
    const held = { button: 'left', buttons: 1, clickCount: 1 };
    await mouse(o, 'mousePressed', ...at(0), held); const r = await gesture(o, i => mouse(o, 'mouseMoved', ...at(i), held)); await mouse(o, 'mouseReleased', ...at(FRAMES), held); return r;
  },
  async zoom(o) {
    if (!o.touch) return gesture(o, i => mouse(o, 'mouseWheel', o.cx, o.cy, { deltaX: 0, deltaY: i <= FRAMES / 2 ? -60 : 60 }));
    const at = i => { const d = 50 + 40 * Math.sin(i / 6); return [[o.cx - d, o.cy], [o.cx + d, o.cy]] };
    await fingers(o, 'touchStart', ...at(0)); const r = await gesture(o, i => fingers(o, 'touchMove', ...at(i))); await fingers(o, 'touchEnd'); return r;
  },
  async turn(o) {
    if (!o.touch) return action(o, i => press(o, i % 2 ? '#cw' : '#ccw'), 'click');
    const at = i => { const a = i / 12, x = 70 * Math.cos(a), y = 70 * Math.sin(a); return [[o.cx - x, o.cy - y], [o.cx + x, o.cy + y]] };
    await fingers(o, 'touchStart', ...at(0)); const r = await gesture(o, i => fingers(o, 'touchMove', ...at(i))); await fingers(o, 'touchEnd'); return r;
  },
  async hover(o) { return o.touch ? null : gesture(o, i => mouse(o, 'mouseMoved', o.cx + 200 * Math.sin(i / 5), o.cy + 120 * Math.sin(i / 7))) },
  async colour(o) { return action(o, () => press(o, '#lv2'), 'click') },
  async level(o) { // open "What can I ski at my level?" from another question
    const v = [];
    for (let i = 0; i < CLICKS; i++) { await press(o, '#q-day'); await o.page.waitForTimeout(400); v.push(await once(o, () => press(o, '#up'))) }
    return summary(v);
  },
  async hours(o) {
    await press(o, '#q-day'); await o.page.waitForTimeout(300);
    const r = await action(o, i => o.page.locator('#hours').evaluate((e, v) => { e.value = v; e.dispatchEvent(new Event('input', { bubbles: true })) }, [8, 5, 7, 3, 6][i]), 'input');
    await press(o, '#g0'); return r;
  },
};
async function shots(browser) {
  fs.mkdirSync(dir, { recursive: true }); const answers = {};
  for (const name in DEVICES) for (const key of ['', ...RESORTS]) {
    DEVICES[name].cpu = 1; const o = await open(browser, name, key), snap = async s => { await o.page.waitForTimeout(500); await o.page.screenshot({ path: path.join(dir, `${name}-${key || 'region'}-${s}.png`) }) };
    await snap('start');
    await press(o, '#ccw'); await snap('turned');
    if (o.touch) { await fingers(o, 'touchStart', [o.cx - 30, o.cy], [o.cx + 30, o.cy]); await fingers(o, 'touchMove', [o.cx - 60, o.cy], [o.cx + 60, o.cy]); await fingers(o, 'touchEnd') } else for (let i = 0; i < 3; i++) await press(o, '#zin');
    await snap('zoomed');
    if (key) {
      await reset(o); await press(o, '#g0'); await press(o, '#lv4'); await snap('level');
      await press(o, '#lv2'); await snap('colour'); await press(o, '#lv2'); await press(o, '#lv4');
      if (name === 'desktop') for (const lang of ['en', 'fr']) {
        await o.page.click('#theme'); await o.page.click('#language' + (lang === 'fr' ? 1 : 0)); await o.page.click('#lookoff');
        await o.page.click('#g0'); for (const q of await o.page.locator('[data-ask]').evaluateAll(b => b.map(x => x.id))) {
          await o.page.click('#g0'); await o.page.evaluate(() => { const d = document.querySelector('.rest'); if (d) d.open = true }); await o.page.click('#' + q); await o.page.keyboard.press('Escape'); const text = async () => { await o.page.evaluate(() => new Promise(r => requestAnimationFrame(() => setTimeout(r)))); return o.page.locator('.a').innerText() }, id = `${key} ${lang} ${q}`;
          answers[id] = await text(); if (lang === 'en') await snap(q);
          if (q === 'q-day') for (const h of [1, 2.5, 6, 8]) { await o.page.locator('#hours').evaluate((e, v) => { e.value = v; e.dispatchEvent(new Event('input', { bubbles: true })) }, h); answers[`${id} ${h}h`] = await text() }
          if (['q-route', 'q-stuck', 'q-day'].includes(q)) for (const lv of [4, 2, 1]) { await o.page.click('#lv' + lv); answers[`${id} without ${lv}`] = await text(); await o.page.click('#lv' + lv) }
        }
        await o.page.click('#g0');
      }
    }
    await o.ctx.close();
  }
  fs.writeFileSync(path.join(dir, 'answers.json'), JSON.stringify(answers, null, 1));
}

(async () => {
  const browser = await chromium.launch();
  if (out === '--shots') await shots(browser);
  else {
    const res = {};
    for (const name in DEVICES) for (const key of RESORTS) {
      const o = await open(browser, name, key);
      for (const a in ACTIONS) { if (ONLY && !ONLY.split(',').includes(a)) continue;
        const r = await ACTIONS[a](o); if (!r) continue;
        res[`${name} ${key} ${a}`] = r; console.log(name.padEnd(8), key.padEnd(15), a.padEnd(7), Object.entries(r).map(([k, v]) => `${k} ${v.toFixed(1)}`).join('  '));
        if (['pan', 'zoom', 'turn'].includes(a)) await reset(o);
      }
      await o.ctx.close();
    }
    if (out) fs.writeFileSync(out, JSON.stringify(res, null, 1));
  }
  await browser.close();
})();
