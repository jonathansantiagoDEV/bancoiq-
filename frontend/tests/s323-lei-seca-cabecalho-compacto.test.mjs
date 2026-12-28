import { readFileSync } from "node:fs";
import assert from "node:assert";
const src = readFileSync(new URL("../app/components/LeiSeca.tsx", import.meta.url), "utf8");
const ini = src.indexOf('if (law || err) return');
const fim = src.indexOf('{dicaLei &&', ini);
assert(ini > 0 && fim > ini, "cabecalho da Lei seca nao encontrado");
const head = src.slice(ini, fim);
// funcoes preservadas
for (const rotulo of ["Voltar", "PDF", "Inéditas", "Gerar IA", "Gerar Spider", "Ver lei toda", "PainelDestaques", "BarraComentarios"])
  assert(head.includes(rotulo), `funcao sumiu do cabecalho: ${rotulo}`);
// compacto/proporcional: sem botao gigante h-11 no cabecalho, altura enxuta
assert(!head.includes("h-11"), "cabecalho ainda tem botao h-11 (44px) desproporcional ao texto 13px");
assert(!head.includes("min-h-[44px]"), "cabecalho ainda tem min-h 44px");
assert(head.includes("h-8"), "botoes do cabecalho nao estao compactos (h-8, S-349 pedido direto Jon)");
assert(head.includes("gap-1"), "espacamento do cabecalho nao esta enxuto (gap-1, S-349)");
console.log("s323 ok");
