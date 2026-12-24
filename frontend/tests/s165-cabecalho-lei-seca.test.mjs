import { readFileSync } from "node:fs";
import assert from "node:assert";
const src = readFileSync(new URL("../app/components/LeiSeca.tsx", import.meta.url), "utf8");
// nenhuma função some
for (const rotulo of ["Voltar", "PDF", "desmarcar", "Inéditas", "Gerar IA", "Gerar Spider", "PainelDestaques", "BarraComentarios", "Ver lei toda"])
  assert(src.includes(rotulo), `função sumiu: ${rotulo}`);
// grade proporcional no celular p/ a linha de ações (não 5 botões espremidos numa linha)
assert(src.includes("grid w-full grid-cols-2"), "linha de ações sem grade 2 colunas no celular");
assert(!src.includes("order-3 flex w-full flex-wrap"), "linha antiga flex-wrap espremida ainda presente");
// botões de gerar cabem na célula: padding menor no celular, sem estourar
assert(src.includes("px-2 text-[13px]") || src.includes("px-2 sm:px-4"), "botões gerar sem padding proporcional");
console.log("s165 ok");
