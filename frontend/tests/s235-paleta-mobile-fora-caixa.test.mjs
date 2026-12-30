// S-235 (Jon 10:33 celular): paleta menor, fora da caixa do painel.
import { readFileSync } from "node:fs";
import assert from "node:assert";
const s = readFileSync(new URL("../app/components/Destaque.tsx", import.meta.url), "utf8");
const pop = s.slice(s.lastIndexOf("data-painel-cor"));
assert.ok(pop.includes("w-[190px]"), "popover nao compacto");
assert.ok(pop.includes("tamanho={100}"), "roda nao pequena");
assert.ok(!pop.includes("Cor em hexadecimal") && !pop.includes("palhetaFiltro"), "hexa/filtro empilhados na paleta");
// filtro continua acessivel pelo icone na lista; hexa segue na barra de selecao
assert.ok(s.includes("data-icone-paleta-filtro") && s.includes("data-palheta-filtro"), "filtro sumiu");
assert.ok(s.includes("Código hex da cor"), "hexa sumiu da barra de selecao");
// ciclo 48: popover FIXO acima da pill (absolute dentro do overflow
// da barra ficava cortado e o + parecia morto — Jon 10:29)
assert.ok(s.includes("fixed bottom-[84px]") && s.includes("data-botao-cor"), "sem popover fixo do +");
// sem regressao
for (const t of ["data-borracha-na-lei","data-dock-anotacoes","data-drawer-anotacoes",
  "data-barra-caneta","faixaApagadaNoMark","data-botao-cor"])
  assert.ok(s.includes(t), `sumiu: ${t}`);
console.log("s235 ok");
