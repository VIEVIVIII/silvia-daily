const cacheName='silvia-daily-v1'
const files=['./','index.html','paper.css','app.js','app.webmanifest','news.json','180.png','192.png','512.png']
self.oninstall=e=>e.waitUntil(caches.open(cacheName).then(c=>c.addAll(files)).then(()=>self.skipWaiting()))
self.onactivate=e=>e.waitUntil(self.clients.claim())
self.onfetch=e=>{
  if(!files.some(f=>new URL(f,self.registration.scope).href===e.request.url))return
  e.respondWith((async()=>{
    const c=await caches.open(cacheName)
    const news=e.request.url.endsWith('/news.json')
    try{
      const r=await fetch(e.request,{cache:'no-store',signal:AbortSignal.timeout(8000)})
      if(!r.ok)throw Error()
      if(news&&!Array.isArray((await r.clone().json()).issues))throw Error()
      await c.put(e.request,r.clone())
      return r
    }catch{
      const r=await c.match(e.request)
      if(!r)return Response.error()
      return news?new Response(await r.text(),{headers:{'Content-Type':'application/json','X-Offline':'1'}}):r
    }
  })())
}
