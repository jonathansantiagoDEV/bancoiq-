import assert from "node:assert";
import fs from "node:fs";
const ler = p => fs.readFileSync(new URL(p, import.meta.url), "utf8");
const sw = ler("../public/sw.js");
const rosca = ler("../app/components/Rosca3D.tsx");
const pie = ler("../app/components/Pie.tsx");
const page = ler("../app/page.tsx");
const offline = ler("../app/lib/offline.ts");
const lei = ler("../app/components/LeiSeca.tsx");

// SW: cache de assets (chunks com hash, incl. Three) sobrevive a deploy
assert.match(sw, /CACHE_ASSETS/, "cache de assets separado");
assert.doesNotMatch(sw, /filter\(\(n\) => n !== CACHE_APP\)/, "activate nao apaga assets");
assert.match(sw, /precache|_next\/static/, "precache dos assets da home");
// Rosca: import pendurado/contexto perdido viram fallback, nunca vazio
assert.match(rosca, /Promise\.race|setTimeout/, "timeout no import do three");
assert.match(rosca, /webglcontextlost/, "context lost -> fallback");
// Pie: SVG aparece enquanto 3D carrega (nunca tela vazia)
assert.match(pie, /pronto3d|carregando3d/, "fallback visivel durante carga");
// Dados: cache persistente no aparelho p/ questoes/stats/historico/fontes
assert.match(offline, /salvarCacheDados|lerCacheDados/, "cache de dados no IndexedDB");
assert.match(page, /lerCacheDados/, "page hidrata do cache offline");
assert.match(page, /salvarCacheDados/, "page grava cache ao carregar online");
// Lei seca: catalogo guardado p/ abrir lista offline
assert.match(lei, /bancoiq_lei_catalogo|CACHE_CATALOGO/, "catalogo de leis em cache");
console.log("s359 ok");
