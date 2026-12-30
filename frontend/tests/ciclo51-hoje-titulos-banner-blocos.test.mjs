import { readFileSync } from "node:fs";
import assert from "node:assert";
const p = readFileSync(new URL("../app/page.tsx", import.meta.url), "utf8");
const g = readFileSync(new URL("../app/globals.css", import.meta.url), "utf8");
const sw = readFileSync(new URL("../public/sw.js", import.meta.url), "utf8");
// titulo Hoje visivel esquerda, escala unica proporcional
assert.match(p, /className="titulo-topo shrink-0"/);
assert.doesNotMatch(p, /titulo-topo hidden/);
assert.match(g, /\.barra-topo \.titulo-topo\{flex:0 1 auto;text-align:left;/);
assert.match(g, /font-size:22px/);
assert.match(g, /@media\(min-width:1024px\)\{\s*\.barra-topo \.titulo-topo,\.barra-hoje \.titulo-topo\{font-size:26px\}/);
assert.match(g, /\.conteudo-interno h2\{font-size:18px/);
assert.match(g, /\.conteudo-interno h3\{font-size:15px/);
// barra Hoje estatica mobile, sem sobrepor saudacao
assert.match(g, /\.barra-topo\.barra-hoje\{position:static!important;width:100%;/);
// banner discreto, sem afirmar sem internet
assert.match(p, /banner-rede flex items-center/);
assert.doesNotMatch(p, /Você está sem internet/);
assert.doesNotMatch(p, /Sem internet agora:/);
assert.match(p, /Servidor não respondeu agora:/);
// blocos dark AA
assert.match(g, /html\.dark \.bg-slate-50\\\/60\{background-color:#241d3a\}/);
assert.match(g, /html\.dark \.banner-rede/);
assert.match(sw, /bancoiq-app-v105/);
console.log("ciclo51 ok");
