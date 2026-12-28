import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
const page = readFileSync(new URL("../app/page.tsx", import.meta.url), "utf8");
const alt = readFileSync(new URL("../app/components/Alternativas.tsx", import.meta.url), "utf8");
// ciclo 35: enunciado antes da fileira leitura/selo/comentarios (funcoes ficam)
const iEnunciado = page.indexOf('className="enunciado-questao');
const iSelos = page.indexOf("questao-selos-ref");
const iAlt = page.indexOf("<AlternativasQuestao", iSelos);
assert.ok(iEnunciado > 0 && iSelos > iEnunciado && iAlt > iSelos,
  "ordem enunciado -> selos/leitura -> alternativas");
for (const t of ["LeituraQuestao", "SeloOrigem", "BarraComentarios", "BotaoConfirmar"])
  assert.ok(page.includes(t), `sumiu ${t}`);
// topo mobile compacto, alvos 44 mantidos
assert.ok(page.includes("px-3 py-1.5 sm:px-4"), "header mobile compacto");
assert.ok(page.includes('"pt-2 sm:pt-5 lg:pt-6"'), "conteudo sem vao morto no mobile");
assert.ok(page.includes("mb-1.5 py-0.5 sm:mb-2.5 sm:py-1.5"), "barra-topo compacta no mobile");
// setup da sessao: filtros em 2 colunas no celular (Iniciar sem rolar)
assert.ok(page.includes("mt-3 grid grid-cols-2 gap-2 sm:mt-4 sm:gap-3"), "arquivo/disciplina 2 colunas");
assert.ok(page.includes("mt-2 grid grid-cols-2 gap-2 sm:mt-3 sm:grid-cols-3"), "filtros 2 colunas");
assert.ok(page.includes("min-h-[48px]"), "primario Iniciar mantido");
assert.ok(alt.includes("alternativas-ref mt-3"), "alternativas sem vao exagerado");
assert.ok(alt.includes("tesoura-alternativa"), "tesoura fica");
console.log("ciclo35 ok");
