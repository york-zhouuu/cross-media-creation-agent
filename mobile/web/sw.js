const version='tonggan-static-__BUILD__';
const shell=['/','/app.js','/app.css','/icon.svg','/manifest.webmanifest'];
self.addEventListener('install',event=>event.waitUntil(
  caches.open(version).then(cache=>cache.addAll(shell))
));
self.addEventListener('activate',event=>event.waitUntil((async()=>{
  for(const name of await caches.keys()){
    if(name.startsWith('tonggan-static-')&&name!==version)await caches.delete(name);
  }
  await self.clients.claim();
})()));
self.addEventListener('fetch',event=>{
  const url=new URL(event.request.url);
  if(url.origin!==location.origin||event.request.method!=='GET'||!shell.includes(url.pathname))return;
  event.respondWith(caches.open(version).then(async cache=>(await cache.match(url.pathname))||fetch(event.request)));
});
