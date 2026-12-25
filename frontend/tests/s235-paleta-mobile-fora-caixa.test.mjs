// S-235 (Jon 10:33 celular): paleta menor, fora da caixa do painel.
import { readFileSync } from "node:fs";
import assert from "node:assert";
const s = readFileSync(new URL("../app/components/Destaque.tsx", import.meta.url), "utf8");
const pop = s.slice(s.indexOf("data-painel-cor"), s.indexOf("data-lista-marcacoes"));
assert.ok(pop.includes("fixed z-[70] w-[168px]"), "popover nao flutuante compacto");
assert.ok(pop.includes("tamanho={88}"), "roda nao pequena");
assert.ok(pop.includes("flex-nowrap") && pop.includes("overflow-x-auto"), "cores rapidas nao em fileira");
assert.ok(!pop.includes("Cor em hexadecimal") && !pop.includes("palhetaFiltro"), "hexa/filtro empilhados na paleta");
// filtro continua acessivel pelo icone na lista; hexa segue na barra de selecao
assert.ok(s.includes("data-icone-paleta-filtro") && s.includes("data-palheta-filtro"), "filtro sumiu");
assert.ok(s.includes("Código hex da cor"), "hexa sumiu da barra de selecao");
// ancorado no icone, clampado na viewport (320-430)
assert.ok(s.includes("getBoundingClientRect") && s.includes("window.innerWidth - larg - 8"), "sem ancora/clamp");
// sem regressao
for (const t of ["data-borracha-na-lei","data-desfazer-cabecalho","data-icone-marcacoes",
  "data-icone-legenda","data-botao-anotacoes-arrastavel","faixaApagadaNoMark","ComDica","data-botao-cor"])
  assert.ok(s.includes(t), `sumiu: ${t}`);
console.log("s235 ok");
