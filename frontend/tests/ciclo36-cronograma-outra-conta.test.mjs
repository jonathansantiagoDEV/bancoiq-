// Ciclo 36: cronograma pessoal nao vaza entre contas (Jon 28/12).
import { readFileSync } from "node:fs";
import assert from "node:assert";
const page = readFileSync(new URL("../app/page.tsx", import.meta.url), "utf8");
const cron = readFileSync(new URL("../app/lib/cronograma.ts", import.meta.url), "utf8");
const cock = readFileSync(new URL("../app/components/Cockpit.tsx", import.meta.url), "utf8");
// preset sozinho nao libera cronograma pessoal: exige registro proprio
assert.ok(page.includes('concurso?.preset==="dpe-pb" && temCronogramaProprio(dono)'));
assert.ok(cron.includes("export function temCronogramaProprio"));
// sem uniao visitante aluno -> qualquer user logado
assert.ok(!cron.includes("cronograma_feitos_aluno:"));
assert.ok(!cron.includes("cronograma_parciais_aluno:"));
// Cockpit: dono exato, sem fallback aluno/e-mail pro logado
assert.ok(!cock.includes("u?.email || alunoLocal()"));
assert.ok(cock.includes('authToken ? idContaLocal() : alunoLocal()'));
assert.ok(!cock.includes("`aluno:${alunoLocal()}`])"));
console.log("ciclo36 ok");
