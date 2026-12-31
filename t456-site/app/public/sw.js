/* Troop 456 public-site service worker. Bump VERSION on every change so old caches are dropped. */
const VERSION = 't456-v14';
const BASE = new URL(self.registration.scope).pathname.replace(/\/?$/, '/');
const STATIC = ['logo.png', 'troop-badge.png', 'favicon.png', 'manifest.webmanifest',
  'icons/icon-192.png', 'icons/icon-512.png', 'icons/icon-maskable-512.png',
  'icons/apple-touch-icon-180.png'].map(p => BASE + p);
const PRECACHE = [BASE].concat(STATIC);
// Never intercepted or cached: leader portal, auth, members area, APIs, exports, feeds, Scribe uploads (fresh downloads).
const PRIVATE = ['leaders', 'login', 'logout', 'members', 'private', 'notes', 'api', 'app', 'ics', 'export', 'admin', 'auth', 'scribe/files']
  .map(p => BASE + p);
const isPrivate = u => PRIVATE.some(p => u.pathname === p || u.pathname.startsWith(p + '/') || u.pathname.startsWith(p + '.')) ||
  /(^|&)(fmt|format|export|download|token)=/i.test(u.search.slice(1)) || /\.(csv|pdf|ics|json|zip)$/i.test(u.pathname);
const cacheable = res => {
  if (!res || !res.ok || res.type !== 'basic' || res.redirected) return false;
  const cc = (res.headers.get('Cache-Control') || '').toLowerCase();
  return !/no-store|private/.test(cc);
};

self.addEventListener('install', e => {
  e.waitUntil(caches.open(VERSION).then(c =>
    Promise.allSettled(PRECACHE.map(u => c.add(new Request(u, {cache: 'reload', credentials: 'omit'})))))
    .then(() => self.skipWaiting()));
});
self.addEventListener('activate', e => {
  e.waitUntil(caches.keys().then(keys =>
    Promise.all(keys.filter(k => k.startsWith('t456-') && k !== VERSION).map(k => caches.delete(k))))
    .then(() => self.clients.claim()));
});

const OFFLINE = () => new Response(
  '<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">' +
  '<meta name="theme-color" content="#c8102e"><title>Offline – Troop 456</title><style>' +
  'html,body{margin:0;background:#c8102e;font-family:Georgia,serif;color:#222}.frame{border:18px solid #ffd200;border-bottom:0;min-height:100vh;padding:18px 24px;box-sizing:border-box}' +
  'header{display:flex;align-items:center;justify-content:space-between;gap:12px}header img{height:90px}h1{margin:0;color:#c8102e;-webkit-text-stroke:1.5px #ffd200;paint-order:stroke fill;' +
  'text-shadow:2px 2px 0 #ffd200,-2px -2px 0 #ffd200,2px -2px 0 #ffd200,-2px 2px 0 #ffd200;font-size:clamp(28px,6vw,52px);text-align:right}' +
  'main{background:#fffbe8;border:4px solid #ffd200;border-radius:10px;padding:20px 28px;font-size:17px;line-height:1.5;margin-top:16px}' +
  'a.b{display:inline-block;background:#ffd200;color:#7a0000;padding:10px 14px;border-radius:8px;font-weight:bold;text-decoration:none}</style></head>' +
  '<body><div class="frame"><header><img src="' + BASE + 'troop-badge.png" alt="Troop 456 badge"><h1>Troop 456, Example Community</h1><img src="' + BASE + 'logo.png" alt="Scouts BSA emblem"></header>' +
  '<main><h2>You are offline</h2><p>This page isn\'t saved on this device yet. Check your connection and try again.</p>' +
  '<p><a class="b" href="' + BASE + '">Home</a> <a class="b" href="javascript:location.reload()">Try again</a></p></main></div></body></html>',
  {status: 503, headers: {'Content-Type': 'text/html; charset=utf-8', 'Cache-Control': 'no-store'}});

self.addEventListener('fetch', e => {
  const req = e.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;
  if (!url.pathname.startsWith(BASE) && url.pathname + '/' !== BASE) return;
  if (isPrivate(url)) return;                        // network only, browser default handling

  const accept = req.headers.get('accept') || '';
  if (req.mode === 'navigate' || accept.includes('text/html')) {   // network-first HTML
    e.respondWith(fetch(req).then(res => {
      if (cacheable(res)) { const copy = res.clone(); caches.open(VERSION).then(c => c.put(req, copy)); }
      return res;
    }).catch(() => caches.match(req).then(r => r || OFFLINE())));
    return;
  }
  if (/\.(png|jpe?g|gif|webp|svg|ico|css|js|woff2?|ttf|otf|webmanifest)$/i.test(url.pathname)) {  // cache-first static
    e.respondWith(caches.open(VERSION).then(c => c.match(req).then(hit => hit || fetch(req).then(res => {
      if (cacheable(res)) c.put(req, res.clone());
      return res;
    }))));
  }
});
