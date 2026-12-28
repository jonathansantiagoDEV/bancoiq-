import { readFileSync } from "node:fs";
import assert from "node:assert";
const src = readFileSync(new URL("../app/components/LeiSeca.tsx", import.meta.url), "utf8");
const ini = src.indexOf("if (law || err) return");
const fim = src.indexOf("{dicaLei &&", ini);
assert(ini > 0 && fim > ini, "cabecalho da Lei seca nao encontrado");
const head = src.slice(ini, fim);
// funcoes preservadas
for (const rotulo of ["Voltar", "PDF", "Inéditas", "Gerar IA", "Gerar Spider", "Ver lei toda", "PainelDestaques", "BarraComentarios"])
  assert(head.includes(rotulo), `funcao sumiu do cabecalho: ${rotulo}`);
// tema: nada de bloco escuro fixo no claro (print John 2026-12-28 tema claro)
for (const fixo of ["from-[#1c1132]", "via-[#261847]", "bg-[#261847]", "bg-white/10", "text-violet-50", "ring-white/"])
  assert(!head.includes(fixo), `cabecalho ainda tem cor escura fixa: ${fixo}`);
// usa utilitarias que o .dark remapeia (claro no claro, escuro no escuro)
assert(head.includes("bg-violet-50"), "botoes sem fundo claro remapeavel no escuro");
assert(head.includes("text-violet-900"), "botoes sem texto claro remapeavel no escuro");
// compacto de verdade no mobile: sem grade 2 colunas largura total, sem h-9+
assert(!head.includes("grid-cols-2"), "acoes ainda em grade 2 colunas largura total");
assert(!head.includes("h-9"), "cabecalho ainda tem botao h-9 (36px)");
assert(!head.includes("h-11"), "cabecalho ainda tem botao h-11");
assert(head.includes("h-8"), "botoes do cabecalho nao estao compactos (h-8)");
assert(head.includes("flex-wrap"), "acoes nao fluem em chips enxutos");
console.log("s349 ok");
// icone de comentarios da faixa (Destaque.tsx) tambem compacto e no tema
const dest = readFileSync(new URL("../app/components/Destaque.tsx", import.meta.url), "utf8");
assert(!dest.includes('emFaixa ? "bg-white/10'), "icone comentarios emFaixa ainda escuro fixo");
assert(dest.includes('emFaixa ? "h-8 w-8'), "icone comentarios emFaixa nao esta compacto");
console.log("s349 destaque ok");
