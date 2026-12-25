// S-225 (Jon 10:03 print v17.26q): popover paleta compacto, sem caixa gigante.
import { readFileSync } from "node:fs";
import assert from "node:assert";
const s = readFileSync(new URL("../app/components/Destaque.tsx", import.meta.url), "utf8");
assert.ok(!s.includes("w-[min(228px"), "popover gigante voltou");
const pop = s.slice(s.indexOf("data-painel-cor"), s.indexOf("data-lista-marcacoes"));
assert.ok(pop.includes("w-[188px]") && pop.includes("mx-auto"), "popover nao compacto/centrado");
assert.ok(!pop.includes("absolute"), "popover absoluto cobrindo a tela");
assert.ok(pop.includes("tamanho={112}"), "roda fora do tamanho do popover");
assert.ok(pop.includes("palhetaFiltro") && pop.includes("Cor em hexadecimal"), "filtro/hexa sumiram");
// sem regressao S-221/S-223
for (const t of ["data-borracha-na-lei","data-desfazer-cabecalho","data-icone-marcacoes",
  "data-icone-legenda","data-botao-anotacoes-arrastavel","faixaApagadaNoMark","ComDica"])
  assert.ok(s.includes(t), `sumiu: ${t}`);
console.log("s225 ok");
