// S-225 (Jon 10:03 print v17.26q): popover paleta compacto, sem caixa gigante.
import { readFileSync } from "node:fs";
import assert from "node:assert";
const s = readFileSync(new URL("../app/components/Destaque.tsx", import.meta.url), "utf8");
assert.ok(!s.includes("w-[min(228px"), "popover gigante voltou");
const pop = s.slice(s.lastIndexOf("data-painel-cor"));
// S-235 substituiu: flutuante menor fora da caixa, sem hexa/filtro empilhados
assert.ok(pop.includes("w-[190px]"), "popover nao compacto");
assert.ok(pop.includes("tamanho={100}"), "roda fora do tamanho do popover");
assert.ok(s.includes("data-palheta-filtro"), "filtro sumiu");
// sem regressao S-221/S-223
for (const t of ["data-borracha-na-lei","data-dock-anotacoes","data-drawer-anotacoes",
  "data-barra-caneta","faixaApagadaNoMark"])
  assert.ok(s.includes(t), `sumiu: ${t}`);
console.log("s225 ok");
