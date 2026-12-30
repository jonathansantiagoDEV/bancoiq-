import { readFileSync } from "node:fs";
import assert from "node:assert";
const p = readFileSync(new URL("../app/page.tsx", import.meta.url), "utf8");
const g = readFileSync(new URL("../app/globals.css", import.meta.url), "utf8");
const sw = readFileSync(new URL("../public/sw.js", import.meta.url), "utf8");
// cabecalho unico: saudacao, data, dias prova, meta so se definida
assert.match(p, /cabecalho-hoje rounded-2xl/);
assert.match(p, /dataCompleta\(isoLocal\(\)\)/);
assert.match(p, /dias para a prova prevista/);
assert.match(p, /concurso\?\.horasDia && concurso\.horasDia>0/);
// atalhos reais com contagem real, sem dado inventado
for (const v of ["revisoes","flashcards","resolver","offline","planejamento"])
  assert.match(p, new RegExp(`setView\\("${v}"\\)`));
assert.match(p, /revisoesVencidas!==null && revisoesVencidas>0/);
assert.match(p, /flashcardsVencidos>0/);
assert.match(p, /pendentesOffline\+recusadasOffline>0/);
assert.match(p, /aria-label="Atalhos do dia"/);
assert.match(p, /min-h-\[44px\]/);
// conta zerada nao ganha atalhos
assert.match(p, /\{!contaSemEdital && <nav aria-label="Atalhos do dia"/);
// textos alinhados e blocos em grade de alturas iguais
assert.match(p, /auto-rows-fr grid-cols-2/);
assert.match(p, /max-w-3xl pb-1\.5 text-\[13px\] leading-6/);
// barra sem vazio central
assert.match(g, /\.barra-hoje \[data-tour="busca-topo"\]\{margin-inline:0!important/);
assert.match(sw, /bancoiq-app-v105/);
console.log("ciclo50 ok");
