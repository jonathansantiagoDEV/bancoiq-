// Service worker do Editalize (modo offline / instalável).
//
// Estratégia para NUNCA servir versão velha para sempre:
// - Navegação (HTML): rede primeiro; só usa o cache se estiver offline.
//   Online, o aluno sempre recebe a página nova do deploy.
// - Assets com hash (/_next/static/): cache primeiro (imutáveis).
// - API (outra origem, Render): nunca intercepta — dados sempre frescos
//   online e a fila offline cuida do resto.
const CACHE_APP = "bancoiq-app-v56";
const ESSENCIAIS = ["/", "/manifest.webmanifest", "/icon.svg?v=logo20261224"];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_APP)
      .then((cache) => cache.addAll(ESSENCIAIS).catch(() => {}))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys()
      .then((nomes) => Promise.all(
        nomes.filter((n) => n !== CACHE_APP)
          .map((n) => caches.delete(n))))
      .then(() => self.clients.claim())
  );
});

async function guardarNavegacao(resposta) {
  try {
    // A página vem com Cache-Control: no-store (para o Chrome não servir
    // HTML velho); para o uso OFFLINE guardamos uma cópia limpa dela.
    const corpo = await resposta.clone().blob();
    const limpa = new Response(corpo, {
      status: 200,
      headers: { "Content-Type": "text/html; charset=utf-8" },
    });
    const cache = await caches.open(CACHE_APP);
    await cache.put("/", limpa);
  } catch (e) { /* offline continua com a cópia anterior */ }
}

self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return; // API: direto na rede

  if (req.mode === "navigate") {
    event.respondWith(
      // no-store: navegação online nunca vem do cache HTTP do navegador
      // (visitante com dados antigos caía em landing de versão anterior).
      fetch(req, { cache: "no-store" })
        .then((resposta) => {
          /* Só a HOME ok vira cópia offline: guardar qualquer
             navegação fazia /privacidade, /termos ou página de erro
             serem servidas como se fossem o app (F-G09). */
          if (url.pathname === "/" && resposta.ok) guardarNavegacao(resposta);
          return resposta;
        })
        .catch(async () => {
          const cache = await caches.open(CACHE_APP);
          const copia = url.pathname === "/"
            ? await cache.match("/") : await cache.match(req);
          return copia ||
            new Response("Sem internet e sem cópia do app neste aparelho. Conecte uma vez para baixar.", {
              status: 503, headers: { "Content-Type": "text/plain; charset=utf-8" },
            });
        })
    );
    return;
  }

  const imutavel = url.pathname.startsWith("/_next/static/");
  if (imutavel) {
    event.respondWith(
      caches.match(req).then((emCache) => emCache || fetch(req).then((resposta) => {
        if (resposta.ok) {
          const copia = resposta.clone();
          caches.open(CACHE_APP)
            .then((cache) => cache.put(req, copia)).catch(() => {});
        }
        return resposta;
      }))
    );
    return;
  }

  // Demais arquivos do próprio site: rede primeiro, cache de reserva.
  event.respondWith(
    fetch(req)
      .then((resposta) => {
        if (resposta.ok) {
          const copia = resposta.clone();
          caches.open(CACHE_APP).then((cache) => cache.put(req, copia)).catch(() => {});
        }
        return resposta;
      })
      .catch(() => caches.match(req))
  );
});
