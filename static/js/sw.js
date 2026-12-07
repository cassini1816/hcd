/*
 * Service worker do MVP: guarda as telas e arquivos para uso sem internet.
 * Servido em /sw.js (ver config/views.py) para valer no site inteiro.
 *
 * Estratégias:
 *  - arquivos estáticos ......... cache primeiro, atualizando em segundo plano
 *  - páginas (navegação) ........ rede primeiro; sem rede, última cópia guardada
 *  - imagens do mapa (OSM) ...... cache primeiro, com limite de quantidade
 *  - POST, admin, login, HTMX ... sempre pela rede (nunca guardados)
 *
 * Ao mudar arquivos estáticos, aumente VERSAO para renovar o cache.
 */
const VERSAO = "v1";
const CACHE_ESTATICO = `cohapar-estatico-${VERSAO}`;
const CACHE_PAGINAS = "cohapar-paginas"; // apagado ao sair do sistema (offline.js)
const CACHE_MAPA = "cohapar-mapa";
const LIMITE_IMAGENS_MAPA = 1500;

const ESTATICOS = [
  "/static/css/app.css",
  "/static/js/offline.js",
  "/static/js/mapa.js",
  "/static/img/icone.svg",
  "/static/vendor/htmx.min.js",
  "/static/vendor/leaflet/leaflet.js",
  "/static/vendor/leaflet/leaflet.css",
  "/static/vendor/leaflet/images/marker-icon.png",
  "/static/vendor/leaflet/images/marker-icon-2x.png",
  "/static/vendor/leaflet/images/marker-shadow.png",
  "/static/vendor/leaflet/images/layers.png",
  "/static/vendor/leaflet/images/layers-2x.png",
  "/manifest.webmanifest",
];

// Telas que devem funcionar offline mesmo sem terem sido abertas antes.
const PAGINAS = [
  "/",
  "/assentamentos/",
  "/assentamentos/novo/",
  "/assentamentos/mapa.json",
  "/familias/",
  "/familias/nova/",
  "/pendencias/",
  "/offline/",
];

const NUNCA_GUARDAR = ["/admin/", "/entrar/", "/sair/", "/sincronizar/", "/sw.js"];

async function guardarPaginas() {
  const cache = await caches.open(CACHE_PAGINAS);
  await Promise.all(PAGINAS.map(async (url) => {
    try {
      const resp = await fetch(url, { credentials: "same-origin", cache: "no-store" });
      // Redirecionamento = sessão não autenticada (tela de login): não guardar.
      if (resp.ok && !resp.redirected) await cache.put(url, resp);
    } catch { /* sem rede: tenta de novo na próxima vez */ }
  }));
}

self.addEventListener("install", (ev) => {
  ev.waitUntil((async () => {
    const cache = await caches.open(CACHE_ESTATICO);
    await cache.addAll(ESTATICOS);
    await guardarPaginas();
    await self.skipWaiting();
  })());
});

self.addEventListener("activate", (ev) => {
  ev.waitUntil((async () => {
    const nomes = await caches.keys();
    await Promise.all(nomes
      .filter((n) => n.startsWith("cohapar-estatico-") && n !== CACHE_ESTATICO)
      .map((n) => caches.delete(n)));
    await self.clients.claim();
  })());
});

self.addEventListener("message", (ev) => {
  if (ev.data === "atualizar") ev.waitUntil(guardarPaginas());
});

async function limitarCache(nome, maximo) {
  const cache = await caches.open(nome);
  const chaves = await cache.keys();
  for (let i = 0; i < chaves.length - maximo; i++) await cache.delete(chaves[i]);
}

async function imagemDoMapa(req) {
  const cache = await caches.open(CACHE_MAPA);
  const guardada = await cache.match(req);
  if (guardada) return guardada;
  const resp = await fetch(req);
  if (resp.ok) {
    await cache.put(req, resp.clone());
    limitarCache(CACHE_MAPA, LIMITE_IMAGENS_MAPA);
  }
  return resp;
}

async function estatico(req) {
  const cache = await caches.open(CACHE_ESTATICO);
  const guardado = await cache.match(req, { ignoreSearch: true });
  const daRede = fetch(req).then((resp) => {
    if (resp.ok) cache.put(req, resp.clone());
    return resp;
  }).catch(() => guardado);
  return guardado || daRede;
}

async function pagina(req) {
  const cache = await caches.open(CACHE_PAGINAS);
  try {
    const resp = await fetch(req);
    if (resp.ok && !resp.redirected) await cache.put(req, resp.clone());
    return resp;
  } catch {
    return (await cache.match(req))
      || (await cache.match(req, { ignoreSearch: true }))
      || (req.mode === "navigate" ? await cache.match("/offline/") : undefined)
      || new Response("Sem conexão", { status: 503, headers: { "Content-Type": "text/plain; charset=utf-8" } });
  }
}

self.addEventListener("fetch", (ev) => {
  const req = ev.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);

  if (url.hostname === "tile.openstreetmap.org") {
    ev.respondWith(imagemDoMapa(req));
    return;
  }
  if (url.origin !== self.location.origin) return;
  if (NUNCA_GUARDAR.some((p) => url.pathname.startsWith(p))) return;
  // Respostas parciais do HTMX têm a mesma URL da página inteira: não podem ir para o cache.
  if (req.headers.get("HX-Request")) return;

  if (url.pathname.startsWith("/static/") || url.pathname === "/manifest.webmanifest") {
    ev.respondWith(estatico(req));
    return;
  }
  ev.respondWith(pagina(req));
});
