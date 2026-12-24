// S-158: selecionar a matéria no cronômetro precisa (1) ser visível nos
// dois temas (text-fill acompanha a cor), (2) dar feedback visível ao
// escolher e (3) registrar os minutos creditados na matéria escolhida.
import { readFileSync } from "node:fs";
import assert from "node:assert";

const src = readFileSync(new URL("../app/components/CronometroEstudos.tsx", import.meta.url), "utf8");

// 1) tema escuro: texto branco também no -webkit-text-fill-color
const dark = src.match(/html\.dark \.cronometro-barra-select \{[^}]+\}/)?.[0] || "";
assert.match(dark, /-webkit-text-fill-color:\s*#ffffff\s*!important/, "dark sem text-fill branco");
const light = src.match(/html:not\(\.dark\) \.cronometro-barra-select \{[^}]+\}/)?.[0] || "";
assert.match(light, /-webkit-text-fill-color:\s*#0f172a\s*!important/, "claro sem text-fill escuro");

// 2) escolher matéria avisa na tela (os dois selects usam o mesmo handler)
assert.match(src, /const escolherDisciplina = /, "sem handler único de escolha");
assert.equal((src.match(/onChange=\{e => escolherDisciplina\(e\.target\.value\)\}/g) || []).length, 2,
  "os dois selects devem usar escolherDisciplina");
assert.match(src, /setAviso\(`Matéria da sessão: /, "sem feedback visível ao escolher");

// 3) crédito de tempo grava minutos por matéria/dia
assert.match(src, /bancoiq_sessoes_log_disciplina_\$\{dono\}/, "sem log por matéria");
assert.match(src, /const materiaCredito = \(e\.disciplina \|\| ""\)\.trim\(\)/, "crédito sem matéria da sessão");

console.log("s158 ok");
