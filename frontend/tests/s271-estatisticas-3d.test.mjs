// S-271: desempenhos em 3D nas Estatisticas (pedido direto do Jon).
import { readFileSync } from "node:fs";
import assert from "node:assert";
const g = readFileSync(new URL("../app/components/Grafico3D.tsx", import.meta.url), "utf8");
const pie = readFileSync(new URL("../app/components/Pie.tsx", import.meta.url), "utf8");
const rev = readFileSync(new URL("../app/components/Revisao.tsx", import.meta.url), "utf8");
const page = readFileSync(new URL("../app/page.tsx", import.meta.url), "utf8");
const sw = readFileSync(new URL("../public/sw.js", import.meta.url), "utf8");

// colunas com frente/topo/lateral e piso
assert.match(g, /export function Colunas3D/);
assert.match(g, /lateral direita/);
assert.match(g, /topo \(mais claro\)/);
assert.match(g, /piso 3D/);
assert.match(g, /overflow-x-auto/); // rola dentro do cartao no celular
// zero honesto: sem altura falsa
assert.match(g, /h === 0/);
assert.match(g, /Valor 0 = só o trilho/);
// barra de assunto 3D
assert.match(g, /export function Barra3D/);
assert.match(g, /ponta lateral/);
assert.match(rev, /<Barra3D valor=\{a\.accuracy\}/);
// pizza com extrusao
assert.match(pie, /extrusão profunda/); // S-272 aprofundou
assert.match(pie, /PROF = 36/);
// disciplina usa colunas 3D mantendo detalhe textual
assert.match(page, /<Colunas3D/);
assert.match(page, /amostra pequena/);
assert.match(sw, /bancoiq-app-v(77|[8-9]\d|\d{3,})/);
console.log("s271 ok");
