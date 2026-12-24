import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
const css = readFileSync(new URL("../app/globals.css", import.meta.url), "utf8");
const alt = readFileSync(new URL("../app/components/Alternativas.tsx", import.meta.url), "utf8");
const bloco = css.slice(css.indexOf("S-166 organizacao mobile"));
// John 15:09: campos grandes demais -> proporcional, alvo ~48-52px
assert.ok(bloco.includes(".questao-cartao-ref{padding:12px"), "cartao padding 12");
assert.ok(bloco.includes(".alternativas-ref{display:flex;flex-direction:column;gap:8px"), "gap alternativas 8");
assert.ok(/alternativas-ref>div>div\[role="button"\]\{min-height:50px/.test(bloco), "alternativa min 50");
assert.ok(!bloco.includes("min-height:56px"), "sem alternativa 56");
assert.ok(bloco.includes(".confirmar-ref>button{width:100%;min-height:50px"), "confirmar 50");
assert.ok(/\.questao-proxima-ref\{[^}]*min-height:50px/.test(bloco), "proxima 50");
assert.ok(bloco.includes(".questao-nav-ref button{min-height:48px"), "nav 48");
// nada removido / regras
for (const t of ["tesoura-alternativa","Confirmar resposta","Grifo não responde","alternativas-ref","confirmar-ref"])
  assert.ok(alt.includes(t), `sumiu ${t}`);
console.log("s168 ok");
