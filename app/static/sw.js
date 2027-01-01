/* Opens saved areas without a connection. The page registers this when the first area is saved and removes it with the last one,
   and the page alone fills the cache (see Offline in app/template.html). Anything not saved goes to the network as if this were not here. */
const CACHE = 'dahu-offline', ROOT = new URL('./', self.location).href, PATIENCE = 4000;

self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', e => e.waitUntil(self.clients.claim()));

const kept = async (url, more) => (await caches.open(CACHE)).match(url, { ignoreVary: true, ...more });
/* The network's answer, or the copy when that fails or takes too long, as it does with one bar of signal on a mountain */
const prefer = (net, copy) => Promise.race([net, new Promise(r => setTimeout(r, PATIENCE))]).then(r => r && (r.ok || r.type === 'opaqueredirect' || r.type === 'opaque') ? r : copy, () => copy);

/* The app itself: the current one when there is a connection, so an update is never held back. The body is awaited too, as it can stall half way. */
async function app(request) {
  const copy = await kept(ROOT);
  if (!copy) return fetch(request);
  return prefer(fetch(request).then(async r => r.ok ? new Response(await r.blob(), { headers: r.headers }) : r), copy);
}

/* Data files carry a hash of their contents, so a saved one is never out of date. An older one is better than none, but only for the map, never to be saved again. */
async function data(request) {
  const exact = await kept(request.url);
  if (exact) return exact;
  const older = request.destination === 'script' && await kept(request.url, { ignoreSearch: true });
  return older ? prefer(fetch(request), older) : fetch(request);
}

const font = async request => await kept(request.url) || fetch(request);
/* Pages saved before the fonts moved here ask Google for them: the saved copy or nothing, never the network */
const oldFont = async request => await kept(request.url) || Response.error();

self.addEventListener('fetch', e => {
  const { request } = e, { origin, pathname, href } = new URL(request.url), at = origin + pathname;
  if (request.method !== 'GET') return;
  if (request.mode === 'navigate') {
    if (at === ROOT || at === ROOT + 'index.html') e.respondWith(app(request));
    else e.respondWith(fetch(request).catch(async () => await kept(ROOT) ? Response.redirect(ROOT) : Response.error())); // the plain pages are not saved: back to the app, as an installed app has no back button
  } else if (at.startsWith(ROOT + 'winter/') || at.startsWith(ROOT + 'summer/') || at.startsWith(ROOT + 'lang/')) e.respondWith(data(request));
  else if (at.startsWith(ROOT + 'fonts/')) e.respondWith(font(request));
  else if (href.startsWith('https://fonts.googleapis.com/') || href.startsWith('https://fonts.gstatic.com/')) e.respondWith(oldFont(request));
});
