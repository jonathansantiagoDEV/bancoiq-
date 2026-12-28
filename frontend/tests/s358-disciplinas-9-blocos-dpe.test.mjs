import { readFileSync } from "node:fs";
import assert from "node:assert";
const cock = readFileSync(new URL("../app/components/Cockpit.tsx", import.meta.url), "utf8");
const conc = readFileSync(new URL("../app/lib/concurso.ts", import.meta.url), "utf8");
// Fonte unica dos 9 blocos: MATERIAS_DPE na ordem do edital (3 Gerais + 6 Especificos)
const m = conc.match(/export const MATERIAS_DPE = \[([\s\S]*?)\];/);
assert(m, "MATERIAS_DPE nao encontrado");
const nomes = [...m[1].matchAll(/"([^"]+)"/g)].map((x) => x[1]);
assert.equal(nomes.length + 1, 9, `MATERIAS_DPE deveria ter 9 blocos, tem ${nomes.length + 1}`);
assert.equal(nomes[2], "Conhecimentos Jurídicos e Institucionais",
  "CJI deveria ser o 3o bloco (ordem do edital/cronograma)");
// TelaTopicos usa a fonte unica so no preset dpe-pb (outro concurso nao herda)
assert(cock.includes('from "../lib/concurso"'), "Cockpit nao importa a fonte unica do edital");
assert(cock.includes("MATERIAS_DPE"), "TelaTopicos nao usa MATERIAS_DPE");
assert(cock.includes('preset === "dpe-pb"'), "agregacao 9 blocos sem trava de preset dpe-pb");
assert(cock.includes("disciplinaEditalDpe"), "subtemas vulneraveis nao agregam no bloco unico");
// Filtro e grupos pela disciplina do edital, nao pelo nome fatiado do acervo
assert(!cock.includes("Grupos vulneráveis (bloco do edital)"),
  "opcao especial antiga ainda existe (bloco deveria ser entrada real do filtro)");
console.log("s358 ok");
