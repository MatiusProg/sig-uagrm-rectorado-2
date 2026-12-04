// Service worker mínimo: permite instalar la app y abrirla sin conexión con lo último que se vio.
// - Páginas: primero la red, si no hay, la copia guardada.
// - Archivos de la app (/assets, íconos) y fotos: primero la copia guardada.
// - Supabase y mosaicos del mapa: siempre por la red (no se guardan).
const CACHE = 'sig-rect2-v1'

self.addEventListener('install', (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(['/', '/manifest.webmanifest', '/icono-192.png'])))
  self.skipWaiting()
})

self.addEventListener('activate', (e) => {
  e.waitUntil(caches.keys().then((ks) => Promise.all(ks.filter((k) => k !== CACHE).map((k) => caches.delete(k)))))
  self.clients.claim()
})

self.addEventListener('fetch', (e) => {
  const url = new URL(e.request.url)
  if (e.request.method !== 'GET' || url.origin !== self.location.origin) return
  if (e.request.mode === 'navigate') {
    e.respondWith(
      fetch(e.request)
        .then((r) => { const copia = r.clone(); caches.open(CACHE).then((c) => c.put('/', copia)); return r })
        .catch(() => caches.match('/')),
    )
    return
  }
  e.respondWith(
    caches.match(e.request).then((guardado) => guardado ?? fetch(e.request).then((r) => {
      if (r.ok) { const copia = r.clone(); caches.open(CACHE).then((c) => c.put(e.request, copia)) }
      return r
    })),
  )
})
