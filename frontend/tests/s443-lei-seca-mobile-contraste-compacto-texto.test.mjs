import { readFileSync } from "node:fs";
import assert from "node:assert";
const src = readFileSync(new URL("../app/components/LeiSeca.tsx", import.meta.url), "utf8");

// funcoes preservadas (nada removido)
for (const rotulo of ["Voltar", "PDF", "Inéditas", "Gerar IA", "Gerar Spider", "Ver lei toda",
  "PainelDestaques", "BarraComentarios", "Site oficial", "Atualizar lei",
  "Buscar artigo ou trecho", "Baixado em", "Conferência automática a cada 7 dias"])
  assert(src.includes(rotulo), `funcao/texto sumiu: ${rotulo}`);

// VERDE (print John 2026-12-28 23:47, tema claro): Ineditas fundo claro
// violet-50 com texto branco herdado = nome some. Texto por tipo:
// banco escuro no claro (violet-900, .dark remapeia p/ claro), ia/spider branco.
assert(src.includes('"bg-violet-50 ring-1 ring-violet-200 text-violet-900"'),
  "Ineditas sem texto escuro sobre fundo claro");
assert(src.includes('"bg-violet-600 text-white"'), "Gerar IA sem texto branco");
assert(src.includes('"bg-violet-800 ring-1 ring-violet-300/40 text-white"'),
  "Gerar Spider sem texto branco");
const cab = src.slice(src.indexOf("if (law || err) return"), src.indexOf("{dicaLei &&"));
assert(!cab.includes("font-bold text-white shadow-sm"),
  "texto branco compartilhado voltou no cabecalho (some no Ineditas claro)");

// AMARELO: titulo/meta/busca resumidos no mobile
const ini = src.indexOf("const card =");
const fim = src.indexOf("{gerando &&", ini);
assert(ini > 0 && fim > ini, "bloco titulo/meta/busca nao encontrado");
const meta = src.slice(ini, fim);
assert(meta.includes("mt-2 flex min-w-0 items-center gap-2 text-[15px]"),
  "titulo da lei nao compactou no mobile");
assert(!meta.includes("mt-4 flex min-w-0 items-center gap-2 text-[17px]"),
  "titulo ainda grande com mt-4");
assert(meta.includes("mt-1 flex flex-wrap items-center gap-x-2 text-[11px]"),
  "linha meta (baixado/site/atualizar) nao compactou");
assert(!meta.includes("min-h-[44px] items-center gap-1 font-semibold"),
  "meta ainda com alvo de 44px ocupando 2-3 linhas no mobile");
assert(meta.includes("hidden min-h-[44px] items-center text-slate-500 sm:flex"),
  "conferencia 7 dias deveria sair do mobile e ficar no desktop");
assert(meta.includes("mt-1.5 flex flex-nowrap items-center gap-2"),
  "busca nao compactou");
assert(meta.includes("flex h-10 min-w-0 flex-1"), "campo de busca nao baixou p/ h-10 mobile");

// AZUL: texto principal maior (fonte base e area)
assert(src.includes("fontSize: `${(15.5 * zoom) / 100}px`"),
  "fonte base do texto nao aumentou (14 -> 15.5)");
assert(src.includes("max-h-[max(480px,calc(100dvh-215px))]"),
  "area do texto nao cresceu no mobile");
assert(src.includes("px-3.5 py-3 sm:px-6"), "padding do texto nao enxugou no mobile");
console.log("s443 ok");
