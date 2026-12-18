/* BibleCards: offline-first app shell + verified public data. No analytics or remote tracking. */
const CACHE = 'biblecards-1.0.0-alpha-acceptance1';
const ROOT_ASSETS = [
  '/', '/manifest.webmanifest', '/icons/icon.svg', '/icons/maskable.svg',
  '/data/bible-cards.json', '/data/daily.json', '/data/topic-library.json'
];
self.addEventListener('install', event => {
  event.waitUntil((async () => {
    const cache = await caches.open(CACHE);
    const response = await fetch('/', {cache:'reload'});
    if(!response.ok) throw new Error('Unable to precache application shell');
    const html = await response.clone().text();
    await cache.put('/', response);
    const assets = Array.from(html.matchAll(/(?:src|href)="([^"\s]*\/_next\/static\/[^"\s]+)"/g), m => m[1]);
    const list = [...new Set([...ROOT_ASSETS.slice(1), ...assets])];
    await Promise.all(list.map(async url => {
      const r=await fetch(url,{cache:'reload'});
      if(!r.ok)throw new Error('Unable to precache '+url);
      if(url.startsWith('/data/')&&!r.headers.get('content-type')?.includes('json'))throw new Error('Expected JSON: '+url);
      await cache.put(url,r)
    }));
    await self.skipWaiting();
  })());
});
self.addEventListener('activate', event => {
  event.waitUntil((async () => {
    for(const key of await caches.keys()) if(key!==CACHE&&key.startsWith('biblecards-'))await caches.delete(key);
    await self.clients.claim();
  })());
});
self.addEventListener('fetch', event => {
  const req=event.request;
  if(req.method!=='GET'||new URL(req.url).origin!==self.location.origin)return;
  event.respondWith((async () => {
    const cache=await caches.open(CACHE);
    const url=new URL(req.url);
    const key=req.mode==='navigate'?'/' : req;
    if(url.pathname.startsWith('/data/')||url.pathname.startsWith('/_next/static/')||req.mode==='navigate'){
      const cached=await cache.match(key);
      if(cached)return cached;
      try{const response=await fetch(req);if(response.ok)await cache.put(key,response.clone());return response}
      catch{return req.mode==='navigate'?(await cache.match('/') || Response.error()):Response.error()}
    }
    try{const response=await fetch(req);if(response.ok)await cache.put(req,response.clone());return response}
    catch{return await cache.match(req) || Response.error()}
  })());
});