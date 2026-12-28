import { readFileSync } from "node:fs";
import assert from "node:assert";
const src = readFileSync(new URL("../app/components/LeiSeca.tsx", import.meta.url), "utf8");
// nenhuma função some
for (const rotulo of ["Voltar", "PDF", "desmarcar", "Inéditas", "Gerar IA", "Gerar Spider", "PainelDestaques", "BarraComentarios", "Ver lei toda"])
  assert(src.includes(rotulo), `função sumiu: ${rotulo}`);
// S-349 (pedido direto Jon): acoes fluem na mesma faixa compacta (contents)
assert(src.includes("contents text-xs"), "linha de acoes sem faixa compacta S-349");
assert(!src.includes("order-3 flex w-full flex-wrap"), "linha antiga flex-wrap espremida ainda presente");
// botões de gerar cabem na célula: padding menor no celular, sem estourar
assert(src.includes("px-1.5 text-[11px]"), "botoes gerar sem padding proporcional S-349");
console.log("s165 ok");
